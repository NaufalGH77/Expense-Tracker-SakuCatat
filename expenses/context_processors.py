from accounts.models import UserProfile
from .forms import ExpenseForm
from .i18n import get_active_language, get_translations
from .models import Category


def app_context(request):
    """Provide active UI language, translations, nav metadata, and modal form data."""
    lang = get_active_language(request)
    url_name = ''
    if getattr(request, 'resolver_match', None):
        url_name = request.resolver_match.url_name or ''

    theme = request.session.get('ui_theme', 'light')
    if theme not in ('light', 'dark'):
        theme = 'light'

    context = {
        'lang': lang,
        'theme': theme,
        't': get_translations(lang),
        'active_url': url_name,
        'currency_code': 'IDR',
    }

    if getattr(request, 'user', None) and request.user.is_authenticated:
        categories = Category.objects.all()
        context['user_profile'] = UserProfile.for_user(request.user)
        context['quick_form'] = ExpenseForm(lang=lang)
        context['categories_meta'] = [
            {
                'id': cat.pk,
                'kind': cat.kind,
                'name': cat.display_name(lang),
            }
            for cat in categories
        ]

    return context
