from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from expenses.i18n import get_active_language, get_translations
from .forms import StyledLoginForm, StyledRegisterForm


def login_view(request):
    """Authenticate existing user and redirect to dashboard."""
    if request.user.is_authenticated:
        return redirect('expenses:dashboard')

    lang = get_active_language(request)
    if request.method == 'POST':
        form = StyledLoginForm(request, data=request.POST, lang=lang)
        if form.is_valid():
            login(request, form.get_user())
            next_url = request.GET.get('next') or 'expenses:dashboard'
            return redirect(next_url)
    else:
        form = StyledLoginForm(request, lang=lang)

    return render(request, 'accounts/login.html', {'form': form})


def register_view(request):
    """Register a new user account and sign them in immediately."""
    if request.user.is_authenticated:
        return redirect('expenses:dashboard')

    lang = get_active_language(request)
    t = get_translations(lang)

    if request.method == 'POST':
        form = StyledRegisterForm(request.POST, lang=lang)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, t['msg_registered'])
            return redirect('expenses:dashboard')
    else:
        form = StyledRegisterForm(lang=lang)

    return render(request, 'accounts/register.html', {'form': form})


@require_POST
def logout_view(request):
    """Sign out current user via POST request."""
    lang = get_active_language(request)
    t = get_translations(lang)
    logout(request)
    messages.info(request, t['msg_logged_out'])
    return redirect('accounts:login')
