from django import forms
from django.utils import timezone

from .i18n import PAYMENT_LABELS, get_translations
from .models import Budget, Category, Expense, RecurringTransaction


class ExpenseForm(forms.ModelForm):
    """Form for creating and editing daily IDR transactions (expense or income)."""

    class Meta:
        model = Expense
        fields = [
            'transaction_type',
            'title',
            'amount',
            'category',
            'expense_date',
            'payment_method',
            'notes',
        ]
        widgets = {
            'transaction_type': forms.Select(),
            'title': forms.TextInput(),
            'amount': forms.NumberInput(attrs={'min': '1', 'step': '1', 'inputmode': 'numeric'}),
            'expense_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, lang='id', **kwargs):
        super().__init__(*args, **kwargs)
        self.lang = lang
        t = get_translations(lang)
        payment_map = PAYMENT_LABELS.get(lang, PAYMENT_LABELS['id'])

        base_input_cls = (
            'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-base sm:text-sm text-slate-900 '
            'placeholder:text-slate-400 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition'
        )

        self.fields['transaction_type'].label = t['field_type']
        self.fields['transaction_type'].choices = [
            (Expense.TYPE_EXPENSE, t['expense_label']),
            (Expense.TYPE_INCOME, t['income_label']),
        ]
        self.fields['transaction_type'].widget.attrs.update({'class': base_input_cls})

        self.fields['title'].label = t['field_title']
        self.fields['title'].widget.attrs.update({
            'class': base_input_cls,
            'placeholder': t['field_title_placeholder'],
        })

        self.fields['amount'].label = t['field_amount']
        self.fields['amount'].widget.attrs.update({
            'class': f'{base_input_cls} tabular-nums font-medium',
            'placeholder': t['field_amount_placeholder'],
        })

        self.fields['category'].label = t['field_category']
        self.fields['category'].queryset = Category.objects.all()
        self.fields['category'].label_from_instance = (
            lambda obj: f"{obj.display_name(lang)} ({t['income_label'] if obj.kind == Category.KIND_INCOME else t['expense_label']})"
        )
        self.fields['category'].widget.attrs.update({'class': base_input_cls})

        self.fields['expense_date'].label = t['field_date']
        self.fields['expense_date'].widget.attrs.update({'class': base_input_cls})
        if not self.instance.pk and not self.initial.get('expense_date'):
            self.initial['expense_date'] = timezone.localdate()

        self.fields['payment_method'].label = t['field_payment']
        self.fields['payment_method'].choices = [
            (code, payment_map.get(code, label)) for code, label in Expense.PAYMENT_METHODS
        ]
        self.fields['payment_method'].widget.attrs.update({'class': base_input_cls})

        self.fields['notes'].label = t['field_notes']
        self.fields['notes'].widget.attrs.update({
            'class': base_input_cls,
            'placeholder': t['field_notes_placeholder'],
        })

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            msg = 'Nominal harus lebih besar dari 0.' if self.lang == 'id' else 'Amount must be greater than 0.'
            raise forms.ValidationError(msg)
        return amount


class BudgetForm(forms.ModelForm):
    """Form for creating or updating monthly spending limits in IDR."""

    class Meta:
        model = Budget
        fields = ['category', 'monthly_limit']
        widgets = {
            'monthly_limit': forms.NumberInput(attrs={'min': '1', 'step': '1', 'inputmode': 'numeric'}),
        }

    def __init__(self, *args, lang='id', **kwargs):
        super().__init__(*args, **kwargs)
        self.lang = lang
        t = get_translations(lang)
        base_input_cls = (
            'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-base sm:text-sm text-slate-900 '
            'placeholder:text-slate-400 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition'
        )
        self.fields['category'].label = t['plan_category_label']
        self.fields['category'].required = False
        self.fields['category'].empty_label = t['plan_overall_option']
        self.fields['category'].queryset = Category.objects.filter(kind=Category.KIND_EXPENSE)
        self.fields['category'].label_from_instance = lambda obj: obj.display_name(lang)
        self.fields['category'].widget.attrs.update({'class': base_input_cls})

        self.fields['monthly_limit'].label = t['plan_limit_label']
        self.fields['monthly_limit'].widget.attrs.update({
            'class': f'{base_input_cls} tabular-nums font-medium',
            'placeholder': 'Contoh: 2000000' if lang == 'id' else 'e.g. 2000000',
        })

    def clean_monthly_limit(self):
        limit = self.cleaned_data.get('monthly_limit')
        if limit is None or limit <= 0:
            msg = 'Batas anggaran harus lebih besar dari 0.' if self.lang == 'id' else 'Budget limit must be greater than 0.'
            raise forms.ValidationError(msg)
        return limit


class RecurringTransactionForm(forms.ModelForm):
    """Form for scheduling weekly or monthly recurring transactions."""

    class Meta:
        model = RecurringTransaction
        fields = [
            'transaction_type',
            'title',
            'amount',
            'category',
            'payment_method',
            'frequency',
            'next_run_date',
        ]
        widgets = {
            'amount': forms.NumberInput(attrs={'min': '1', 'step': '1', 'inputmode': 'numeric'}),
            'next_run_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        }

    def __init__(self, *args, lang='id', **kwargs):
        super().__init__(*args, **kwargs)
        self.lang = lang
        t = get_translations(lang)
        payment_map = PAYMENT_LABELS.get(lang, PAYMENT_LABELS['id'])

        base_input_cls = (
            'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-base sm:text-sm text-slate-900 '
            'placeholder:text-slate-400 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-500/20 transition'
        )

        self.fields['transaction_type'].label = t['field_type']
        self.fields['transaction_type'].choices = [
            (Expense.TYPE_EXPENSE, t['expense_label']),
            (Expense.TYPE_INCOME, t['income_label']),
        ]
        self.fields['transaction_type'].widget.attrs.update({'class': base_input_cls})

        self.fields['title'].label = t['field_title']
        self.fields['title'].widget.attrs.update({
            'class': base_input_cls,
            'placeholder': 'Contoh: Kos Bulanan, Internet' if lang == 'id' else 'e.g. Monthly Rent, Internet',
        })

        self.fields['amount'].label = t['field_amount']
        self.fields['amount'].widget.attrs.update({'class': f'{base_input_cls} tabular-nums font-medium'})

        self.fields['category'].label = t['field_category']
        self.fields['category'].queryset = Category.objects.all()
        self.fields['category'].label_from_instance = lambda obj: obj.display_name(lang)
        self.fields['category'].widget.attrs.update({'class': base_input_cls})

        self.fields['payment_method'].label = t['field_payment']
        self.fields['payment_method'].choices = [
            (code, payment_map.get(code, label)) for code, label in Expense.PAYMENT_METHODS
        ]
        self.fields['payment_method'].widget.attrs.update({'class': base_input_cls})

        self.fields['frequency'].label = t['recurring_frequency']
        self.fields['frequency'].choices = [
            (RecurringTransaction.FREQ_MONTHLY, t['recurring_monthly']),
            (RecurringTransaction.FREQ_WEEKLY, t['recurring_weekly']),
        ]
        self.fields['frequency'].widget.attrs.update({'class': base_input_cls})

        self.fields['next_run_date'].label = t['recurring_next_date']
        self.fields['next_run_date'].widget.attrs.update({'class': base_input_cls})
        if not self.initial.get('next_run_date'):
            self.initial['next_run_date'] = timezone.localdate()
