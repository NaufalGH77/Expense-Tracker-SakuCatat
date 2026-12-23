import csv
from datetime import date, timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.forms import ProfileUpdateForm
from accounts.models import UserProfile
from .forms import BudgetForm, ExpenseForm, RecurringTransactionForm
from .i18n import PAYMENT_LABELS, SUPPORTED_LANGUAGES, get_active_language, get_translations
from .models import Budget, Category, Expense, RecurringTransaction
from .services import (
    build_budget_plan,
    build_dashboard_summary,
    build_report_data,
    ensure_default_categories,
    process_due_recurring_transactions,
    seed_sample_expenses,
)


def _parse_month_param(month_str):
    """Parse YYYY-MM query param into the first day of that month."""
    today = timezone.localdate()
    if month_str:
        try:
            year_s, month_s = month_str.split('-')
            return date(int(year_s), int(month_s), 1)
        except (ValueError, TypeError):
            pass
    return today.replace(day=1)


def _shift_month(month_start, delta_months):
    """Return YYYY-MM string shifted by +1 or -1 month."""
    if delta_months > 0:
        next_m = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        return next_m.strftime('%Y-%m')
    prev_m = (month_start - timedelta(days=1)).replace(day=1)
    return prev_m.strftime('%Y-%m')


@login_required
def dashboard(request):
    """Main home view with summary cards, insight strip, and grouped daily transactions."""
    ensure_default_categories()
    lang = get_active_language(request)
    t = get_translations(lang)

    processed = process_due_recurring_transactions(request.user)
    if processed > 0:
        messages.info(request, t['msg_recurring_processed'].format(count=processed))

    month_start = _parse_month_param(request.GET.get('month'))
    selected_category = request.GET.get('category', '').strip()
    selected_type = request.GET.get('type', '').strip()
    search_query = request.GET.get('q', '').strip()

    base_qs = Expense.objects.filter(user=request.user).select_related('category')
    filtered_qs = base_qs

    if selected_type in (Expense.TYPE_EXPENSE, Expense.TYPE_INCOME):
        filtered_qs = filtered_qs.filter(transaction_type=selected_type)
    if selected_category:
        filtered_qs = filtered_qs.filter(category__slug=selected_category)
    if search_query:
        filtered_qs = filtered_qs.filter(
            Q(title__icontains=search_query) | Q(notes__icontains=search_query)
        )

    summary = build_dashboard_summary(base_qs, filtered_qs, month_start, lang=lang)

    context = {
        'month_start': month_start,
        'current_month_param': month_start.strftime('%Y-%m'),
        'prev_month_param': _shift_month(month_start, -1),
        'next_month_param': _shift_month(month_start, 1),
        'categories': Category.objects.all(),
        'selected_category': selected_category,
        'selected_type': selected_type,
        'search_query': search_query,
        **summary,
    }
    if request.GET.get('partial') == '1':
        return render(request, 'expenses/_transactions_list.html', context)
    return render(request, 'expenses/dashboard.html', context)


@login_required
def expense_create(request):
    """Create a new daily expense."""
    ensure_default_categories()
    lang = get_active_language(request)
    t = get_translations(lang)

    if request.method == 'POST':
        form = ExpenseForm(request.POST, lang=lang)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.user = request.user
            expense.save()
            messages.success(request, t['msg_created'])
            month_param = expense.expense_date.strftime('%Y-%m')
            return redirect(f'/?month={month_param}')
    else:
        form = ExpenseForm(lang=lang)

    return render(
        request,
        'expenses/expense_form.html',
        {'form': form, 'is_edit': False},
    )


@login_required
def expense_edit(request, pk):
    """Update an existing expense."""
    lang = get_active_language(request)
    t = get_translations(lang)
    expense = get_object_or_404(Expense, pk=pk, user=request.user)

    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense, lang=lang)
        if form.is_valid():
            updated = form.save()
            messages.success(request, t['msg_updated'])
            month_param = updated.expense_date.strftime('%Y-%m')
            return redirect(f'/?month={month_param}')
    else:
        form = ExpenseForm(instance=expense, lang=lang)

    return render(
        request,
        'expenses/expense_form.html',
        {'form': form, 'expense': expense, 'is_edit': True},
    )


@login_required
def expense_delete(request, pk):
    """Confirm and delete an expense."""
    lang = get_active_language(request)
    t = get_translations(lang)
    expense = get_object_or_404(Expense, pk=pk, user=request.user)

    if request.method == 'POST':
        month_param = expense.expense_date.strftime('%Y-%m')
        expense.delete()
        messages.success(request, t['msg_deleted'])
        return redirect(f'/?month={month_param}')

    return render(
        request,
        'expenses/expense_confirm_delete.html',
        {'expense': expense},
    )


@login_required
def report_preview(request):
    """Interactive analytics report page with Chart.js donut & daily bar charts."""
    ensure_default_categories()
    lang = get_active_language(request)
    month_start = _parse_month_param(request.GET.get('month'))
    tx_type = request.GET.get('type', Expense.TYPE_EXPENSE)
    report_data = build_report_data(request.user, month_start, lang=lang, tx_type=tx_type)

    context = {
        'month_start': month_start,
        'current_month_param': month_start.strftime('%Y-%m'),
        'prev_month_param': _shift_month(month_start, -1),
        'next_month_param': _shift_month(month_start, 1),
        **report_data,
    }
    return render(request, 'expenses/report.html', context)


@login_required
def export_expenses_csv(request):
    """Export monthly transactions for the authenticated user as UTF-8 CSV."""
    lang = get_active_language(request)
    t = get_translations(lang)
    month_start = _parse_month_param(request.GET.get('month'))
    payment_map = PAYMENT_LABELS.get(lang, PAYMENT_LABELS['id'])

    qs = (
        Expense.objects.filter(
            user=request.user,
            expense_date__year=month_start.year,
            expense_date__month=month_start.month,
        )
        .select_related('category')
        .order_by('expense_date', 'created_at')
    )

    filename = f'transactions-{month_start:%Y-%m}.csv'
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response.write('\ufeff')  # UTF-8 BOM for clean Excel opening

    writer = csv.writer(response)
    if lang == 'en':
        writer.writerow(['Date', t['csv_col_type'], 'Title', 'Category', 'Payment Method', 'Amount (IDR)', 'Notes'])
    else:
        writer.writerow(['Tanggal', t['csv_col_type'], 'Judul', 'Kategori', 'Metode Pembayaran', 'Nominal (IDR)', 'Catatan'])

    for exp in qs:
        type_label = t['income_label'] if exp.transaction_type == Expense.TYPE_INCOME else t['expense_label']
        writer.writerow([
            exp.expense_date.isoformat(),
            type_label,
            exp.title,
            exp.category.display_name(lang),
            payment_map.get(exp.payment_method, exp.payment_method),
            int(exp.amount),
            exp.notes,
        ])

    return response


@login_required
def plan_preview(request):
    """Monthly budgeting page with overall and per-category progress bars."""
    ensure_default_categories()
    lang = get_active_language(request)
    t = get_translations(lang)
    month_start = _parse_month_param(request.GET.get('month'))

    if request.method == 'POST':
        form = BudgetForm(request.POST, lang=lang)
        if form.is_valid():
            category = form.cleaned_data['category']
            monthly_limit = form.cleaned_data['monthly_limit']
            Budget.objects.update_or_create(
                user=request.user,
                category=category,
                month=month_start,
                defaults={'monthly_limit': monthly_limit},
            )
            messages.success(request, t['msg_budget_saved'])
            return redirect(f"/plan/?month={month_start.strftime('%Y-%m')}")
    else:
        form = BudgetForm(lang=lang)

    plan_data = build_budget_plan(request.user, month_start, lang=lang)
    recurring_list = RecurringTransaction.objects.filter(user=request.user).select_related('category')
    context = {
        'month_start': month_start,
        'current_month_param': month_start.strftime('%Y-%m'),
        'prev_month_param': _shift_month(month_start, -1),
        'next_month_param': _shift_month(month_start, 1),
        'form': form,
        'recurring_form': RecurringTransactionForm(lang=lang),
        'recurring_list': recurring_list,
        **plan_data,
    }
    return render(request, 'expenses/plan.html', context)


@login_required
@require_POST
def recurring_create(request):
    """Create a new weekly/monthly recurring transaction rule."""
    lang = get_active_language(request)
    t = get_translations(lang)
    form = RecurringTransactionForm(request.POST, lang=lang)
    if form.is_valid():
        rule = form.save(commit=False)
        rule.user = request.user
        rule.save()
        process_due_recurring_transactions(request.user)
        messages.success(request, t['msg_recurring_saved'])
    return redirect('expenses:plan')


@login_required
@require_POST
def recurring_toggle(request, pk):
    """Pause or resume a recurring transaction rule."""
    lang = get_active_language(request)
    t = get_translations(lang)
    rule = get_object_or_404(RecurringTransaction, pk=pk, user=request.user)
    rule.is_active = not rule.is_active
    rule.save(update_fields=['is_active'])
    messages.info(request, t['msg_recurring_toggled'])
    return redirect('expenses:plan')


@login_required
@require_POST
def recurring_delete(request, pk):
    """Delete a recurring transaction rule owned by the current user."""
    lang = get_active_language(request)
    t = get_translations(lang)
    rule = get_object_or_404(RecurringTransaction, pk=pk, user=request.user)
    rule.delete()
    messages.success(request, t['msg_recurring_deleted'])
    return redirect('expenses:plan')


@login_required
@require_POST
def budget_delete(request, pk):
    """Delete a monthly budget owned by the current user."""
    lang = get_active_language(request)
    t = get_translations(lang)
    budget = get_object_or_404(Budget, pk=pk, user=request.user)
    month_param = budget.month.strftime('%Y-%m')
    budget.delete()
    messages.success(request, t['msg_budget_deleted'])
    return redirect(f'/plan/?month={month_param}')


@login_required
def settings_view(request):
    """App settings for profile editing, sign out, UI language, and sample data."""
    ensure_default_categories()
    lang = get_active_language(request)
    t = get_translations(lang)
    profile = UserProfile.for_user(request.user)

    initial_profile = {
        'username': request.user.username,
        'first_name': request.user.first_name,
        'email': request.user.email,
    }

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'seed_sample':
            seed_sample_expenses(user=request.user)
            messages.success(request, t['msg_seeded'])
            return redirect('expenses:dashboard')

        if action == 'remove_avatar':
            if profile.avatar:
                profile.avatar.delete(save=False)
                profile.avatar = None
                profile.save(update_fields=['avatar', 'updated_at'])
                messages.success(request, t['msg_avatar_removed'])
            return redirect('expenses:settings')

        if action == 'update_profile':
            profile_form = ProfileUpdateForm(
                request.POST,
                request.FILES,
                user=request.user,
                lang=lang,
            )
            if profile_form.is_valid():
                request.user.username = profile_form.cleaned_data['username']
                request.user.first_name = profile_form.cleaned_data['first_name']
                request.user.email = profile_form.cleaned_data['email']
                request.user.save(update_fields=['username', 'first_name', 'email'])

                new_avatar = profile_form.cleaned_data.get('avatar')
                if new_avatar:
                    if profile.avatar:
                        profile.avatar.delete(save=False)
                    profile.avatar = new_avatar
                    profile.save(update_fields=['avatar', 'updated_at'])

                messages.success(request, t['msg_profile_updated'])
                return redirect('expenses:settings')
        else:
            profile_form = ProfileUpdateForm(initial=initial_profile, user=request.user, lang=lang)
    else:
        profile_form = ProfileUpdateForm(initial=initial_profile, user=request.user, lang=lang)

    return render(
        request,
        'expenses/settings.html',
        {'profile_form': profile_form, 'profile': profile},
    )


@require_POST
def set_language(request, lang_code):
    """Persist active UI language ('id' or 'en') in session and redirect back."""
    if lang_code in SUPPORTED_LANGUAGES:
        request.session['ui_lang'] = lang_code
        t = get_translations(lang_code)
        messages.info(request, t['msg_lang_changed'])

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/'
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = '/'
    return redirect(next_url)


@require_POST
def set_theme(request, theme_mode):
    """Persist active UI theme ('light' or 'dark') in session and redirect back."""
    lang = get_active_language(request)
    t = get_translations(lang)
    if theme_mode in ('light', 'dark'):
        request.session['ui_theme'] = theme_mode
        request.session.modified = True
        messages.info(request, t['msg_theme_dark'] if theme_mode == 'dark' else t['msg_theme_light'])

    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/settings/'
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = '/settings/'
    return redirect(next_url)
