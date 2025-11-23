import datetime

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    """Extended user profile with forum-specific settings and roles."""

    class Role(models.TextChoices):
        USER = 'user', 'User'
        MODERATOR = 'moderator', 'Moderator'
        ADMIN = 'admin', 'Admin'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    display_name = models.CharField(max_length=100, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    theme_preference = models.CharField(max_length=20, default='light')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_banned = models.BooleanField(default=False)
    ban_reason = models.TextField(blank=True)
    banned_until = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.username}'s profile"

    def is_moderator(self):
        return self.role in [self.Role.MODERATOR, self.Role.ADMIN]

    def is_admin(self):
        return self.role == self.Role.ADMIN

    def get_display_name(self):
        return self.display_name or self.user.username


class Channel(models.Model):
    """A forum channel/board for organizing discussions."""

    channel_name = models.CharField(max_length=20, unique=True, db_index=True)
    channel_desc = models.CharField(max_length=250, default="No description")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_channels'
    )
    is_locked = models.BooleanField(default=False)

    def __str__(self):
        return self.channel_name

    def thread_count(self):
        return self.threads.filter(is_deleted=False).count()


class Thread(models.Model):
    """A discussion thread within a channel."""

    channel = models.ForeignKey(Channel, on_delete=models.CASCADE, related_name='threads')
    author = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='threads'
    )
    author_name = models.CharField(max_length=100, default='Anonymous')
    title = models.CharField(max_length=200)
    content = models.TextField()
    file = models.FileField(upload_to='thread_files/', blank=True, null=True)
    date = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)
    is_locked = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)

    class Meta:
        ordering = ['-is_pinned', '-date']

    def __str__(self):
        return self.title

    def reply_count(self):
        return self.posts.filter(is_deleted=False).count()

    def get_author_display(self):
        if self.author and hasattr(self.author, 'profile'):
            return self.author.profile.get_display_name()
        return self.author_name or 'Anonymous'


class Post(models.Model):
    """A reply/post within a thread."""

    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name='posts')
    author = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='posts'
    )
    author_name = models.CharField(max_length=100, default='Anonymous')
    title = models.CharField(max_length=200, blank=True)
    content = models.TextField()
    file = models.FileField(upload_to='post_files/', blank=True, null=True)
    date = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_deleted = models.BooleanField(default=False)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f"Post {self.id} in {self.thread.title}"

    def get_author_display(self):
        if self.author and hasattr(self.author, 'profile'):
            return self.author.profile.get_display_name()
        return self.author_name or 'Anonymous'

    @property
    def channel(self):
        """Convenience property to access channel via thread."""
        return self.thread.channel


class ModerationAction(models.Model):
    """Audit log for moderation actions."""

    class ActionType(models.TextChoices):
        DELETE_POST = 'delete_post', 'Delete Post'
        DELETE_THREAD = 'delete_thread', 'Delete Thread'
        LOCK_THREAD = 'lock_thread', 'Lock Thread'
        UNLOCK_THREAD = 'unlock_thread', 'Unlock Thread'
        PIN_THREAD = 'pin_thread', 'Pin Thread'
        UNPIN_THREAD = 'unpin_thread', 'Unpin Thread'
        BAN_USER = 'ban_user', 'Ban User'
        UNBAN_USER = 'unban_user', 'Unban User'
        LOCK_CHANNEL = 'lock_channel', 'Lock Channel'
        UNLOCK_CHANNEL = 'unlock_channel', 'Unlock Channel'

    moderator = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='mod_actions'
    )
    action_type = models.CharField(max_length=30, choices=ActionType.choices)
    target_user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='mod_actions_received'
    )
    target_thread = models.ForeignKey(
        Thread, on_delete=models.SET_NULL, null=True, blank=True
    )
    target_post = models.ForeignKey(
        Post, on_delete=models.SET_NULL, null=True, blank=True
    )
    target_channel = models.ForeignKey(
        Channel, on_delete=models.SET_NULL, null=True, blank=True
    )
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.moderator} - {self.action_type} at {self.created_at}"
