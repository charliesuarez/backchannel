from django.http import HttpResponse, HttpResponseRedirect, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from datetime import timedelta

from .models import Channel, Thread, Post, UserProfile, ModerationAction
from .forms import (
    RegistrationForm, LoginForm, UserSettingsForm,
    ThreadForm, PostForm, BanUserForm, ModerateThreadForm, ModeratePostForm
)


def get_user_context(request):
    """Get common context for templates."""
    context = {
        'is_authenticated': request.user.is_authenticated,
        'user': request.user,
    }
    if request.user.is_authenticated:
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        context['profile'] = profile
        context['is_moderator'] = profile.is_moderator()
        context['is_admin'] = profile.is_admin()
    return context


def check_user_banned(user):
    """Check if user is banned and return ban info."""
    if not user.is_authenticated:
        return False, None
    try:
        profile = user.profile
        if profile.is_banned:
            if profile.banned_until and profile.banned_until < timezone.now():
                profile.is_banned = False
                profile.ban_reason = ''
                profile.banned_until = None
                profile.save()
                return False, None
            return True, profile.ban_reason
    except UserProfile.DoesNotExist:
        pass
    return False, None


def index(request):
    """Display all channels."""
    channels = Channel.objects.all()
    context = get_user_context(request)
    context['channels'] = channels
    return render(request, "main/index.html", context)


def log_in(request):
    """Handle user login."""
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            is_banned, ban_reason = check_user_banned(user)
            if is_banned:
                messages.error(request, f'Your account is banned. Reason: {ban_reason}')
                return render(request, "main/log-in.html", {'form': form})
            login(request, user)
            messages.success(request, 'Successfully logged in!')
            next_url = request.GET.get('next', 'index')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = LoginForm()

    context = get_user_context(request)
    context['form'] = form
    return render(request, "main/log-in.html", context)


def log_out(request):
    """Handle user logout."""
    logout(request)
    messages.success(request, 'Successfully logged out!')
    return redirect('index')


def create_account(request):
    """Handle user registration."""
    if request.user.is_authenticated:
        return redirect('index')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Account created successfully!')
            return redirect('index')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = RegistrationForm()

    context = get_user_context(request)
    context['form'] = form
    return render(request, "main/create-account.html", context)


def channel(request, channel_name):
    """Display a channel with its threads."""
    channel = Channel.objects.filter(channel_name=channel_name).first()
    if not channel:
        return HttpResponse("Channel not found", status=404)

    threads = Thread.objects.filter(channel=channel, is_deleted=False)
    context = get_user_context(request)
    context.update({
        'channel': channel,
        'name': channel_name,
        'desc': channel.channel_desc,
        'threads': threads,
        'is_locked': channel.is_locked,
    })
    return render(request, "main/channel.html", context)


def create_thread(request, channel_name):
    """Handle thread creation."""
    channel = Channel.objects.filter(channel_name=channel_name).first()
    if not channel:
        return HttpResponse("Channel not found", status=404)

    if channel.is_locked:
        messages.error(request, 'This channel is locked.')
        return redirect('channel', channel_name=channel_name)

    is_banned, ban_reason = check_user_banned(request.user)
    if is_banned:
        messages.error(request, f'You are banned. Reason: {ban_reason}')
        return redirect('channel', channel_name=channel_name)

    if request.method == 'POST':
        form = ThreadForm(request.POST, request.FILES)
        if form.is_valid():
            thread = form.save(commit=False)
            thread.channel = channel
            if request.user.is_authenticated:
                thread.author = request.user
            thread.author_name = form.cleaned_data.get('author_name') or 'Anonymous'
            thread.save()
            messages.success(request, 'Thread created successfully!')
            return redirect('thread', channel_name=channel_name, thread_id=thread.id)
    else:
        # Handle legacy form submission format
        name = request.POST.get('name', 'Anonymous')
        title = request.POST.get('title', '')
        content = request.POST.get('content', '')

        thread = Thread(
            channel=channel,
            author=request.user if request.user.is_authenticated else None,
            author_name=name or 'Anonymous',
            title=title,
            content=content,
            date=timezone.now()
        )
        thread.save()
        return redirect('thread', channel_name=channel_name, thread_id=thread.id)

    return redirect('channel', channel_name=channel_name)


def thread(request, channel_name, thread_id):
    """Display a thread with its posts."""
    channel = Channel.objects.filter(channel_name=channel_name).first()
    if not channel:
        return HttpResponse("Channel not found", status=404)

    thread = get_object_or_404(Thread, pk=thread_id, is_deleted=False)
    posts = Post.objects.filter(thread=thread, is_deleted=False)

    context = get_user_context(request)
    context.update({
        'channel': channel,
        'name': channel_name,
        'desc': channel.channel_desc,
        'thread': thread,
        'posts': posts,
        'is_locked': thread.is_locked or channel.is_locked,
    })
    return render(request, "main/thread.html", context)


def create_post(request, channel_name, thread_id):
    """Handle post/reply creation."""
    channel = Channel.objects.filter(channel_name=channel_name).first()
    if not channel:
        return HttpResponse("Channel not found", status=404)

    thread = get_object_or_404(Thread, pk=thread_id, is_deleted=False)

    if thread.is_locked or channel.is_locked:
        messages.error(request, 'This thread is locked.')
        return redirect('thread', channel_name=channel_name, thread_id=thread_id)

    is_banned, ban_reason = check_user_banned(request.user)
    if is_banned:
        messages.error(request, f'You are banned. Reason: {ban_reason}')
        return redirect('thread', channel_name=channel_name, thread_id=thread_id)

    if request.method == 'POST':
        # Handle legacy form submission
        name = request.POST.get('name', 'Anonymous')
        title = request.POST.get('title', '')
        content = request.POST.get('content', '')

        post = Post(
            thread=thread,
            author=request.user if request.user.is_authenticated else None,
            author_name=name or 'Anonymous',
            title=title,
            content=content,
            date=timezone.now()
        )
        post.save()
        messages.success(request, 'Reply posted successfully!')

    return redirect('thread', channel_name=channel_name, thread_id=thread_id)


@login_required
def user_settings(request, user_id):
    """Handle user settings page."""
    if request.user.id != user_id:
        profile = get_user_context(request).get('profile')
        if not profile or not profile.is_admin():
            return HttpResponseForbidden("You can only view your own settings.")

    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = UserSettingsForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Settings updated successfully!')
            return redirect('user-settings', user_id=user_id)
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserSettingsForm(instance=profile, user=request.user)

    context = get_user_context(request)
    context.update({
        'form': form,
        'user_id': user_id,
        'settings_user': request.user,
    })
    return render(request, "main/user-settings.html", context)


def require_moderator(view_func):
    """Decorator to require moderator privileges."""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('log-in')
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if not profile.is_moderator():
            return HttpResponseForbidden("Moderator access required.")
        return view_func(request, *args, **kwargs)
    return wrapper


@require_moderator
def mod_panel(request, user_id):
    """Display the moderation panel."""
    if request.user.id != user_id:
        profile = request.user.profile
        if not profile.is_admin():
            return HttpResponseForbidden("You can only access your own mod panel.")

    recent_actions = ModerationAction.objects.all()[:50]
    reported_threads = Thread.objects.filter(is_deleted=False)[:20]
    reported_posts = Post.objects.filter(is_deleted=False)[:20]

    context = get_user_context(request)
    context.update({
        'user_id': user_id,
        'recent_actions': recent_actions,
        'threads': reported_threads,
        'posts': reported_posts,
        'ban_form': BanUserForm(),
        'thread_form': ModerateThreadForm(),
        'post_form': ModeratePostForm(),
    })
    return render(request, "main/mod-panel.html", context)


@require_moderator
def mod_delete_thread(request, thread_id):
    """Delete a thread (soft delete)."""
    thread = get_object_or_404(Thread, pk=thread_id)
    reason = request.POST.get('reason', '')

    thread.is_deleted = True
    thread.save()

    ModerationAction.objects.create(
        moderator=request.user,
        action_type=ModerationAction.ActionType.DELETE_THREAD,
        target_thread=thread,
        reason=reason
    )

    messages.success(request, f'Thread "{thread.title}" has been deleted.')
    return redirect('mod-panel', user_id=request.user.id)


@require_moderator
def mod_delete_post(request, post_id):
    """Delete a post (soft delete)."""
    post = get_object_or_404(Post, pk=post_id)
    reason = request.POST.get('reason', '')

    post.is_deleted = True
    post.save()

    ModerationAction.objects.create(
        moderator=request.user,
        action_type=ModerationAction.ActionType.DELETE_POST,
        target_post=post,
        reason=reason
    )

    messages.success(request, 'Post has been deleted.')
    return redirect('mod-panel', user_id=request.user.id)


@require_moderator
def mod_lock_thread(request, thread_id):
    """Lock/unlock a thread."""
    thread = get_object_or_404(Thread, pk=thread_id)
    action = request.POST.get('action', 'lock')
    reason = request.POST.get('reason', '')

    if action == 'lock':
        thread.is_locked = True
        action_type = ModerationAction.ActionType.LOCK_THREAD
        msg = f'Thread "{thread.title}" has been locked.'
    else:
        thread.is_locked = False
        action_type = ModerationAction.ActionType.UNLOCK_THREAD
        msg = f'Thread "{thread.title}" has been unlocked.'

    thread.save()

    ModerationAction.objects.create(
        moderator=request.user,
        action_type=action_type,
        target_thread=thread,
        reason=reason
    )

    messages.success(request, msg)
    return redirect('mod-panel', user_id=request.user.id)


@require_moderator
def mod_pin_thread(request, thread_id):
    """Pin/unpin a thread."""
    thread = get_object_or_404(Thread, pk=thread_id)
    action = request.POST.get('action', 'pin')
    reason = request.POST.get('reason', '')

    if action == 'pin':
        thread.is_pinned = True
        action_type = ModerationAction.ActionType.PIN_THREAD
        msg = f'Thread "{thread.title}" has been pinned.'
    else:
        thread.is_pinned = False
        action_type = ModerationAction.ActionType.UNPIN_THREAD
        msg = f'Thread "{thread.title}" has been unpinned.'

    thread.save()

    ModerationAction.objects.create(
        moderator=request.user,
        action_type=action_type,
        target_thread=thread,
        reason=reason
    )

    messages.success(request, msg)
    return redirect('mod-panel', user_id=request.user.id)


@require_moderator
def mod_ban_user(request, target_user_id):
    """Ban a user."""
    from django.contrib.auth.models import User

    target_user = get_object_or_404(User, pk=target_user_id)
    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)

    # Admins can't be banned by non-admins
    moderator_profile = request.user.profile
    if target_profile.is_admin() and not moderator_profile.is_admin():
        messages.error(request, 'You cannot ban an admin.')
        return redirect('mod-panel', user_id=request.user.id)

    if request.method == 'POST':
        form = BanUserForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data['reason']
            duration_days = form.cleaned_data.get('duration_days')

            target_profile.is_banned = True
            target_profile.ban_reason = reason
            if duration_days:
                target_profile.banned_until = timezone.now() + timedelta(days=duration_days)
            else:
                target_profile.banned_until = None
            target_profile.save()

            ModerationAction.objects.create(
                moderator=request.user,
                action_type=ModerationAction.ActionType.BAN_USER,
                target_user=target_user,
                reason=reason
            )

            messages.success(request, f'User "{target_user.username}" has been banned.')

    return redirect('mod-panel', user_id=request.user.id)


@require_moderator
def mod_unban_user(request, target_user_id):
    """Unban a user."""
    from django.contrib.auth.models import User

    target_user = get_object_or_404(User, pk=target_user_id)
    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)

    target_profile.is_banned = False
    target_profile.ban_reason = ''
    target_profile.banned_until = None
    target_profile.save()

    ModerationAction.objects.create(
        moderator=request.user,
        action_type=ModerationAction.ActionType.UNBAN_USER,
        target_user=target_user,
        reason=request.POST.get('reason', '')
    )

    messages.success(request, f'User "{target_user.username}" has been unbanned.')
    return redirect('mod-panel', user_id=request.user.id)
