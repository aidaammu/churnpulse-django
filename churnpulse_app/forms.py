"""Forms for registration, profile editing, avatar selection, and password updates."""

from django import forms
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.contrib.auth.models import User

from churnpulse_app.models import AVATAR_PRESETS, UserProfile


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=True)
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=UserProfile.ROLE_CHOICES, required=True)
    department = forms.CharField(max_length=100, required=False, initial="Customer Retention")
    avatar_preset = forms.ChoiceField(choices=AVATAR_PRESETS, required=False, initial="pulse-cyan")
    profile_pic = forms.ImageField(required=False)

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "password1", "password2")

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class EditProfileForm(forms.Form):
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=True)
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=UserProfile.ROLE_CHOICES, required=False)
    department = forms.CharField(max_length=100, required=False)
    phone = forms.CharField(max_length=30, required=False)
    bio = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False)
    avatar_preset = forms.ChoiceField(choices=AVATAR_PRESETS, required=False)
    profile_pic = forms.ImageField(required=False)
    clear_profile_pic = forms.BooleanField(required=False)


class StyledPasswordChangeForm(PasswordChangeForm):
    """PasswordChangeForm with clean CSS hooks."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-input")
