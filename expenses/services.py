from collections import OrderedDict
from datetime import timedelta
from decimal import Decimal
from django.db.models import Sum
from django.utils import timezone

from .i18n import PAYMENT_LABELS, format_date_long, format_idr, get_translations
from .models import Budget, Category, Expense, RecurringTransaction

DEFAULT_CATEGORIES = [
    # Expense categories
    {
        'slug': 'food-dining',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Makanan & Minuman',
        'name_en': 'Food & Dining',
        'color': '#F97316',
        'icon': 'utensils',
    },
    {
        'slug': 'transportation',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Transportasi',
        'name_en': 'Transportation',
        'color': '#0EA5E9',
        'icon': 'car',
    },
    {
        'slug': 'shopping',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Belanja & Kebutuhan',
        'name_en': 'Shopping & Groceries',
        'color': '#7C5CFC',
        'icon': 'bag',
    },
    {
        'slug': 'bills-utilities',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Tagihan & Utilitas',
        'name_en': 'Bills & Utilities',
        'color': '#F43F5E',
        'icon': 'receipt',
    },
    {
        'slug': 'entertainment',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Hiburan',
        'name_en': 'Entertainment',
        'color': '#10B981',
        'icon': 'sparkles',
    },
    {
        'slug': 'health',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Kesehatan',
        'name_en': 'Health & Medical',
        'color': '#EC4899',
        'icon': 'heart',
    },
    {
        'slug': 'education',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Pendidikan',
        'name_en': 'Education',
        'color': '#6366F1',
        'icon': 'book',
    },
    {
        'slug': 'other',
        'kind': Category.KIND_EXPENSE,
        'name_id': 'Lainnya',
        'name_en': 'Other',
        'color': '#64748B',
        'icon': 'grid',
    },
    # Income categories
    {
        'slug': 'salary',
        'kind': Category.KIND_INCOME,
        'name_id': 'Gaji & Upah',
        'name_en': 'Salary & Wages',
        'color': '#10B981',
        'icon': 'bag',
    },
    {
        'slug': 'freelance',
        'kind': Category.KIND_INCOME,
        'name_id': 'Freelance & Proyek',
        'name_en': 'Freelance & Projects',
        'color': '#0EA5E9',
        'icon': 'sparkles',
    },
    {
        'slug': 'bonus-gift',
        'kind': Category.KIND_INCOME,
        'name_id': 'Bonus & Hadiah',
        'name_en': 'Bonus & Gifts',
        'color': '#7C5CFC',
        'icon': 'heart',
    },
    {
        'slug': 'other-income',
        'kind': Category.KIND_INCOME,
        'name_id': 'Pemasukan Lainnya',
        'name_en': 'Other Income',
        'color': '#64748B',
        'icon': 'grid',
    },
]


def ensure_default_categories():
    """Create default expense and income categories idempotently."""
    created_count = 0
    for item in DEFAULT_CATEGORIES:
        obj, created = Category.objects.get_or_create(
            slug=item['slug'],
            user=None,
            defaults={
                'kind': item['kind'],
                'name_id': item['name_id'],
                'name_en': item['name_en'],
                'color': item['color'],
                'icon': item['icon'],
                'is_default': True,
            },
        )
        if not created and obj.kind != item['kind']:
            obj.kind = item['kind']
            obj.save(update_fields=['kind'])
        if created:
            created_count += 1
    return created_count


def seed_sample_expenses(user=None):
    """Seed realistic IDR sample expenses and income transactions for demoing."""
    ensure_default_categories()
    categories = {c.slug: c for c in Category.objects.filter(user=None)}
    today = timezone.localdate()

    samples = [
        (Expense.TYPE_INCOME, 'Gaji Bulanan', 'salary', 6500000, 10, 'transfer', 'Gaji pokok bulan ini'),
        (Expense.TYPE_INCOME, 'Proyek Landing Page', 'freelance', 1250000, 3, 'transfer', 'Pembayaran termin akhir'),
        (Expense.TYPE_EXPENSE, 'Kopi Susu & Sarapan', 'food-dining', 38000, 0, 'qris', 'Kopi pagi sebelum mulai kerja'),
        (Expense.TYPE_EXPENSE, 'Isi Saldo Transportasi', 'transportation', 50000, 0, 'ewallet', 'Top up kartu commuter'),
        (Expense.TYPE_EXPENSE, 'Makan Siang Warteg Bahari', 'food-dining', 28000, 1, 'cash', ''),
        (Expense.TYPE_EXPENSE, 'Belanja Kebutuhan Harian', 'shopping', 145000, 1, 'debit', 'Sabun, beras, dan buah'),
        (Expense.TYPE_EXPENSE, 'Paket Data Bulanan', 'bills-utilities', 105000, 2, 'transfer', 'Kuota internet 50GB'),
        (Expense.TYPE_EXPENSE, 'Tiket Bioskop Akhir Pekan', 'entertainment', 65000, 4, 'qris', ''),
        (Expense.TYPE_EXPENSE, 'Vitamin & Obat Flu', 'health', 72000, 6, 'qris', 'Apotek terdekat'),
        (Expense.TYPE_EXPENSE, 'Buku Referensi Python', 'education', 189000, 9, 'transfer', 'E-book arsitektur backend'),
    ]

    created = 0
    for tx_type, title, slug, amount, days_ago, method, notes in samples:
        target_date = today - timedelta(days=days_ago)
        if target_date.month != today.month:
            target_date = today.replace(day=1)
        category = categories.get(slug) or next(iter(categories.values()))
        _, was_created = Expense.objects.get_or_create(
            user=user,
            transaction_type=tx_type,
            title=title,
            expense_date=target_date,
            amount=Decimal(amount),
            defaults={
                'category': category,
                'payment_method': method,
                'notes': notes,
            },
        )
        if was_created:
            created += 1
    return created


def build_dashboard_summary(all_user_qs, filtered_qs, target_month_start, lang='id'):
    """Compute balance, income, expenses, weekly delta, and grouped transactions."""
    today = timezone.localdate()
    t = get_translations(lang)

    month_all_qs = all_user_qs.filter(
        expense_date__year=target_month_start.year,
        expense_date__month=target_month_start.month,
    )
    month_expenses_qs = month_all_qs.filter(transaction_type=Expense.TYPE_EXPENSE)
    month_income_qs = month_all_qs.filter(transaction_type=Expense.TYPE_INCOME)

    monthly_total = month_expenses_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    monthly_income = month_income_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    net_balance = monthly_income - monthly_total

    today_total = (
        all_user_qs.filter(expense_date=today, transaction_type=Expense.TYPE_EXPENSE)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )

    week_start = today - timedelta(days=6)
    prev_week_start = week_start - timedelta(days=7)
    prev_week_end = week_start - timedelta(days=1)

    this_week_total = (
        all_user_qs.filter(
            expense_date__range=(week_start, today),
            transaction_type=Expense.TYPE_EXPENSE,
        ).aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )
    prev_week_total = (
        all_user_qs.filter(
            expense_date__range=(prev_week_start, prev_week_end),
            transaction_type=Expense.TYPE_EXPENSE,
        ).aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )

    week_diff = this_week_total - prev_week_total
    if week_diff > 0:
        week_delta_text = t['vs_last_week_up'].format(amount=format_idr(week_diff))
        week_delta_state = 'up'
    elif week_diff < 0:
        week_delta_text = t['vs_last_week_down'].format(amount=format_idr(abs(week_diff)))
        week_delta_state = 'down'
    else:
        week_delta_text = t['vs_last_week_same']
        week_delta_state = 'same'

    if target_month_start.year == today.year and target_month_start.month == today.month:
        elapsed_days = max(today.day, 1)
    else:
        next_month = (target_month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        elapsed_days = (next_month - target_month_start).days
    daily_average = monthly_total / Decimal(elapsed_days)

    top_cat_row = (
        month_expenses_qs.values('category__name_id', 'category__name_en', 'category__color')
        .annotate(cat_total=Sum('amount'))
        .order_by('-cat_total')
        .first()
    )
    top_category_insight = None
    if top_cat_row and monthly_total > 0:
        cat_label = top_cat_row['category__name_en'] if lang == 'en' else top_cat_row['category__name_id']
        pct = round((float(top_cat_row['cat_total']) / float(monthly_total)) * 100)
        top_category_insight = {
            'name': cat_label,
            'amount': top_cat_row['cat_total'],
            'percent': pct,
            'color': top_cat_row['category__color'],
        }

    # Filtered transactions for the list
    month_filtered_qs = filtered_qs.filter(
        expense_date__year=target_month_start.year,
        expense_date__month=target_month_start.month,
    ).select_related('category')

    grouped = OrderedDict()
    for tx in month_filtered_qs:
        day = tx.expense_date
        if day not in grouped:
            grouped[day] = {
                'date': day,
                'expense_total': Decimal('0'),
                'income_total': Decimal('0'),
                'items': [],
            }
        grouped[day]['items'].append(tx)
        if tx.transaction_type == Expense.TYPE_INCOME:
            grouped[day]['income_total'] += tx.amount
        else:
            grouped[day]['expense_total'] += tx.amount

    return {
        'net_balance': net_balance,
        'monthly_income': monthly_income,
        'monthly_total': monthly_total,
        'today_total': today_total,
        'this_week_total': this_week_total,
        'daily_average': daily_average,
        'transactions_count': month_all_qs.count(),
        'week_delta_text': week_delta_text,
        'week_delta_state': week_delta_state,
        'top_category_insight': top_category_insight,
        'grouped_expenses': list(grouped.values()),
    }


def build_report_data(user, target_month_start, lang='id', tx_type=Expense.TYPE_EXPENSE):
    """Aggregate category breakdown and daily trend data for Chart.js reports."""
    if tx_type not in (Expense.TYPE_EXPENSE, Expense.TYPE_INCOME):
        tx_type = Expense.TYPE_EXPENSE

    month_qs = Expense.objects.filter(
        user=user,
        transaction_type=tx_type,
        expense_date__year=target_month_start.year,
        expense_date__month=target_month_start.month,
    ).select_related('category')

    total_expenses = month_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    cat_rows = (
        month_qs.values(
            'category__id',
            'category__name_id',
            'category__name_en',
            'category__color',
            'category__icon',
        )
        .annotate(amount=Sum('amount'))
        .order_by('-amount')
    )

    category_breakdown = []
    for row in cat_rows:
        name = row['category__name_en'] if lang == 'en' else row['category__name_id']
        amt = row['amount'] or Decimal('0')
        pct = round((float(amt) / float(total_expenses)) * 100, 1) if total_expenses > 0 else 0.0
        category_breakdown.append({
            'id': row['category__id'],
            'name': name,
            'color': row['category__color'],
            'icon': row['category__icon'],
            'amount': amt,
            'percent': pct,
        })

    payment_map = PAYMENT_LABELS.get(lang, PAYMENT_LABELS['id'])
    category_transactions_map = {}
    for tx in month_qs.order_by('-expense_date', '-created_at'):
        cid = str(tx.category_id)
        if cid not in category_transactions_map:
            category_transactions_map[cid] = []
        category_transactions_map[cid].append({
            'title': tx.title,
            'amount': format_idr(tx.amount, signed=True, sign_char='+' if tx.transaction_type == Expense.TYPE_INCOME else '-'),
            'date': format_date_long(tx.expense_date, lang),
            'payment': payment_map.get(tx.payment_method, tx.payment_method),
            'notes': tx.notes,
            'is_income': tx.transaction_type == Expense.TYPE_INCOME,
        })

    daily_rows = (
        month_qs.values('expense_date')
        .annotate(day_total=Sum('amount'))
        .order_by('expense_date')
    )
    daily_labels = [f"{r['expense_date'].day:02d}/{r['expense_date'].month:02d}" for r in daily_rows]
    daily_values = [int(r['day_total']) for r in daily_rows]

    return {
        'tx_type': tx_type,
        'total_expenses': total_expenses,
        'category_breakdown': category_breakdown,
        'category_transactions_map': category_transactions_map,
        'chart_labels': [c['name'] for c in category_breakdown],
        'chart_values': [int(c['amount']) for c in category_breakdown],
        'chart_colors': [c['color'] for c in category_breakdown],
        'daily_labels': daily_labels,
        'daily_values': daily_values,
        'has_data': total_expenses > 0,
    }


def _evaluate_budget_status(spent, limit, t):
    """Compute percentage, remaining amount, and status level for a budget."""
    pct = round((float(spent) / float(limit)) * 100) if limit > 0 else 0
    remaining = limit - spent
    if spent > limit:
        status = 'danger'
        message = t['plan_over_budget'].format(amount=format_idr(spent - limit))
    elif pct >= 80:
        status = 'warning'
        message = t['plan_near_limit'].format(percent=pct)
    else:
        status = 'safe'
        message = t['plan_on_track']

    return {
        'percent': pct,
        'bar_width': min(pct, 100),
        'remaining': max(remaining, Decimal('0')),
        'status': status,
        'message': message,
    }


def build_budget_plan(user, target_month_start, lang='id'):
    """Compute overall and per-category expense budget progress for the given month."""
    t = get_translations(lang)
    month_qs = Expense.objects.filter(
        user=user,
        transaction_type=Expense.TYPE_EXPENSE,
        expense_date__year=target_month_start.year,
        expense_date__month=target_month_start.month,
    )
    total_spent = month_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0')

    cat_spent_map = {
        row['category_id']: row['total']
        for row in month_qs.values('category_id').annotate(total=Sum('amount'))
    }

    budgets = Budget.objects.filter(user=user, month=target_month_start).select_related('category')
    overall_budget = None
    category_budgets = []

    for budget in budgets:
        if budget.category is None:
            overall_budget = {
                'obj': budget,
                'spent': total_spent,
                'limit': budget.monthly_limit,
                **_evaluate_budget_status(total_spent, budget.monthly_limit, t),
            }
        else:
            spent = cat_spent_map.get(budget.category_id, Decimal('0'))
            category_budgets.append({
                'obj': budget,
                'category': budget.category,
                'name': budget.category.display_name(lang),
                'spent': spent,
                'limit': budget.monthly_limit,
                **_evaluate_budget_status(spent, budget.monthly_limit, t),
            })

    return {
        'overall_budget': overall_budget,
        'category_budgets': category_budgets,
        'total_spent': total_spent,
    }


def _advance_recurring_date(current_date, frequency):
    """Advance a recurring schedule date by 1 week or 1 calendar month."""
    if frequency == RecurringTransaction.FREQ_WEEKLY:
        return current_date + timedelta(days=7)

    # Monthly: safely clamp day to the last day of the next month
    next_month = current_date.month + 1
    next_year = current_date.year
    if next_month > 12:
        next_month = 1
        next_year += 1
    first_of_next = current_date.replace(year=next_year, month=next_month, day=1)
    following_month = (first_of_next.replace(day=28) + timedelta(days=4)).replace(day=1)
    last_day = (following_month - timedelta(days=1)).day
    return first_of_next.replace(day=min(current_date.day, last_day))


def process_due_recurring_transactions(user):
    """Create Expense entries for active recurring rules due on or before today."""
    today = timezone.localdate()
    due_rules = RecurringTransaction.objects.filter(
        user=user,
        is_active=True,
        next_run_date__lte=today,
    ).select_related('category')

    created_count = 0
    for rule in due_rules:
        while rule.next_run_date <= today:
            Expense.objects.create(
                user=user,
                transaction_type=rule.transaction_type,
                title=rule.title,
                amount=rule.amount,
                category=rule.category,
                expense_date=rule.next_run_date,
                payment_method=rule.payment_method,
                notes='Otomatis (Transaksi Berulang)',
            )
            rule.next_run_date = _advance_recurring_date(rule.next_run_date, rule.frequency)
            created_count += 1
        rule.save(update_fields=['next_run_date'])

    return created_count
