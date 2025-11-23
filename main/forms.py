from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.exceptions import ValidationError

from .models import UserProfile, Thread, Post


class RegistrationForm(UserCreationForm):
    """Form for user registration."""

    email = forms.EmailField(required=True)
    display_name = forms.CharField(max_length=100, required=False)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('A user with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            UserProfile.objects.create(
                user=user,
                display_name=self.cleaned_data.get('display_name', '')
            )
        return user


class LoginForm(AuthenticationForm):
    """Form for user login."""

    username = forms.CharField(
        widget=forms.TextInput(attrs={'placeholder': 'Username'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Password'})
    )


class UserSettingsForm(forms.ModelForm):
    """Form for updating user settings."""

    email = forms.EmailField(required=True)

    class Meta:
        model = UserProfile
        fields = ['display_name', 'bio', 'theme_preference']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
            'theme_preference': forms.Select(choices=[
                ('light', 'Light'),
                ('dark', 'Dark'),
            ]),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['email'].initial = self.user.email

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exclude(pk=self.user.pk).exists():
            raise ValidationError('A user with this email already exists.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        if commit:
            profile.save()
            if self.user:
                self.user.email = self.cleaned_data['email']
                self.user.save()
        return profile


class ThreadForm(forms.ModelForm):
    """Form for creating a new thread."""

    author_name = forms.CharField(max_length=100, required=False, initial='Anonymous')

    class Meta:
        model = Thread
        fields = ['title', 'content', 'file', 'author_name']
        widgets = {
            'content': forms.Textarea(attrs={'rows': 6}),
        }


class PostForm(forms.ModelForm):
    """Form for creating a reply post."""

    author_name = forms.CharField(max_length=100, required=False, initial='Anonymous')

    class Meta:
        model = Post
        fields = ['title', 'content', 'file', 'author_name']
        widgets = {
            'content': forms.Textarea(attrs={'rows': 4}),
        }


class BanUserForm(forms.Form):
    """Form for banning a user."""

    reason = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        required=True
    )
    duration_days = forms.IntegerField(
        min_value=1,
        max_value=365,
        required=False,
        help_text='Leave empty for permanent ban'
    )


class ModerateThreadForm(forms.Form):
    """Form for thread moderation actions."""

    ACTION_CHOICES = [
        ('delete', 'Delete Thread'),
        ('lock', 'Lock Thread'),
        ('unlock', 'Unlock Thread'),
        ('pin', 'Pin Thread'),
        ('unpin', 'Unpin Thread'),
    ]

    action = forms.ChoiceField(choices=ACTION_CHOICES)
    reason = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 2}),
        required=False
    )


class ModeratePostForm(forms.Form):
    """Form for post moderation actions."""

    reason = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 2}),
        required=False
    )
