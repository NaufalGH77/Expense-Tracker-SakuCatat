from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from expenses.i18n import get_translations

INPUT_CLS = (
    'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-base sm:text-sm text-slate-900 '
    'placeholder:text-slate-400 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition'
)


class StyledLoginForm(AuthenticationForm):
    """Login form with Tailwind styling and bilingual labels."""

    def __init__(self, *args, lang='id', **kwargs):
        super().__init__(*args, **kwargs)
        t = get_translations(lang)
        self.fields['username'].label = t['auth_username']
        self.fields['username'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'username'})
        self.fields['password'].label = t['auth_password']
        self.fields['password'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'current-password'})


class StyledRegisterForm(UserCreationForm):
    """Registration form with email, Tailwind styling, and bilingual labels."""

    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email')

    def __init__(self, *args, lang='id', **kwargs):
        super().__init__(*args, **kwargs)
        t = get_translations(lang)
        self.fields['username'].label = t['auth_username']
        self.fields['username'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'username'})
        self.fields['email'].label = t['auth_email']
        self.fields['email'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'email'})
        self.fields['password1'].label = t['auth_password']
        self.fields['password1'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'new-password'})
        self.fields['password2'].label = t['auth_password_confirm']
        self.fields['password2'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'new-password'})


ALLOWED_AVATAR_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')
MAX_AVATAR_SIZE_BYTES = 2 * 1024 * 1024


class ProfileUpdateForm(forms.Form):
    """Form for updating user username, full name, email, and profile picture."""

    username = forms.CharField(max_length=150)
    first_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=True)
    avatar = forms.FileField(required=False)

    def __init__(self, *args, user=None, lang='id', **kwargs):
        self.user = user
        self.lang = lang
        super().__init__(*args, **kwargs)
        t = get_translations(lang)

        self.fields['username'].label = t['auth_username']
        self.fields['username'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'username'})

        self.fields['first_name'].label = t['profile_full_name']
        self.fields['first_name'].widget.attrs.update({
            'class': INPUT_CLS,
            'placeholder': 'Nama Anda' if lang == 'id' else 'Your name',
        })

        self.fields['email'].label = t['auth_email']
        self.fields['email'].widget.attrs.update({'class': INPUT_CLS, 'autocomplete': 'email'})

        self.fields['avatar'].label = t['profile_avatar']
        self.fields['avatar'].widget.attrs.update({
            'accept': 'image/png,image/jpeg,image/webp',
            'class': 'hidden',
            'id': 'avatarFileInput',
        })

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        qs = User.objects.filter(username__iexact=username)
        if self.user is not None:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            msg = 'Username sudah digunakan akun lain.' if self.lang == 'id' else 'This username is already taken.'
            raise forms.ValidationError(msg)
        return username

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if not avatar:
            return None
        name_lower = avatar.name.lower()
        if not name_lower.endswith(ALLOWED_AVATAR_EXTENSIONS):
            msg = 'Format gambar harus PNG, JPG, atau WEBP.' if self.lang == 'id' else 'Image must be PNG, JPG, or WEBP.'
            raise forms.ValidationError(msg)
        if avatar.size > MAX_AVATAR_SIZE_BYTES:
            msg = 'Ukuran gambar maksimal 2 MB.' if self.lang == 'id' else 'Image size must be 2 MB or less.'
            raise forms.ValidationError(msg)
        return avatar
