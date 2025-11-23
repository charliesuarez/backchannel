"""
URL configuration for backchan project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path

from . import views

urlpatterns = [
    # Main pages
    path('', views.index, name="index"),

    # Authentication
    path('log-in/', views.log_in, name="log-in"),
    path('log-out/', views.log_out, name="log-out"),
    path('create-account/', views.create_account, name="create-account"),

    # User pages
    path('user/<int:user_id>/settings/', views.user_settings, name="user-settings"),
    path('user/<int:user_id>/mod-panel/', views.mod_panel, name="mod-panel"),

    # Moderation actions
    path('mod/thread/<int:thread_id>/delete/', views.mod_delete_thread, name="mod-delete-thread"),
    path('mod/thread/<int:thread_id>/lock/', views.mod_lock_thread, name="mod-lock-thread"),
    path('mod/thread/<int:thread_id>/pin/', views.mod_pin_thread, name="mod-pin-thread"),
    path('mod/post/<int:post_id>/delete/', views.mod_delete_post, name="mod-delete-post"),
    path('mod/user/<int:target_user_id>/ban/', views.mod_ban_user, name="mod-ban-user"),
    path('mod/user/<int:target_user_id>/unban/', views.mod_unban_user, name="mod-unban-user"),

    # Channel pages (keep at end to avoid conflicts)
    path('<str:channel_name>/', views.channel, name="channel"),
    path('<str:channel_name>/create-thread', views.create_thread, name="create-thread"),
    path('<str:channel_name>/thread/<int:thread_id>/', views.thread, name="thread"),
    path('<str:channel_name>/thread/<int:thread_id>/create-post', views.create_post, name="create-post"),
]
