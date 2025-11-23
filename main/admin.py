from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import Channel, Thread, Post, UserProfile, ModerationAction


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'


class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'get_role')

    def get_role(self, obj):
        try:
            return obj.profile.get_role_display()
        except UserProfile.DoesNotExist:
            return 'No profile'
    get_role.short_description = 'Role'


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'display_name', 'role', 'is_banned', 'created_at')
    list_filter = ('role', 'is_banned')
    search_fields = ('user__username', 'display_name')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Channel)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ('channel_name', 'channel_desc', 'is_locked', 'created_at', 'thread_count')
    list_filter = ('is_locked',)
    search_fields = ('channel_name', 'channel_desc')
    readonly_fields = ('created_at',)


@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    list_display = ('title', 'channel', 'get_author', 'date', 'is_pinned', 'is_locked', 'is_deleted')
    list_filter = ('channel', 'is_pinned', 'is_locked', 'is_deleted')
    search_fields = ('title', 'content', 'author_name')
    readonly_fields = ('date', 'updated_at')
    raw_id_fields = ('author', 'channel')

    def get_author(self, obj):
        return obj.get_author_display()
    get_author.short_description = 'Author'


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('id', 'thread', 'get_author', 'date', 'is_deleted')
    list_filter = ('is_deleted', 'thread__channel')
    search_fields = ('content', 'author_name')
    readonly_fields = ('date', 'updated_at')
    raw_id_fields = ('author', 'thread')

    def get_author(self, obj):
        return obj.get_author_display()
    get_author.short_description = 'Author'


@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'moderator', 'action_type', 'get_target', 'reason_preview')
    list_filter = ('action_type', 'created_at')
    search_fields = ('reason', 'moderator__username')
    readonly_fields = ('created_at',)
    raw_id_fields = ('moderator', 'target_user', 'target_thread', 'target_post', 'target_channel')

    def get_target(self, obj):
        if obj.target_user:
            return f'User: {obj.target_user.username}'
        if obj.target_thread:
            return f'Thread: {obj.target_thread.title[:30]}'
        if obj.target_post:
            return f'Post #{obj.target_post.id}'
        if obj.target_channel:
            return f'Channel: {obj.target_channel.channel_name}'
        return '-'
    get_target.short_description = 'Target'

    def reason_preview(self, obj):
        return obj.reason[:50] + '...' if len(obj.reason) > 50 else obj.reason
    reason_preview.short_description = 'Reason'


# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)
