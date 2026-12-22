from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    """Transaction category (expense or income) with bilingual labels and visual tokens."""

    KIND_EXPENSE = 'expense'
    KIND_INCOME = 'income'
    KIND_CHOICES = [
        (KIND_EXPENSE, 'Pengeluaran / Expense'),
        (KIND_INCOME, 'Pemasukan / Income'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='categories',
    )
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=KIND_EXPENSE)
    name_id = models.CharField(max_length=80)
    name_en = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80)
    color = models.CharField(max_length=7, default='#7C5CFC')
    icon = models.CharField(max_length=40, default='tag')
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name_id

    def display_name(self, lang='id'):
        """Return category name according to the active UI language."""
        return self.name_en if lang == 'en' else self.name_id


class Expense(models.Model):
    """Individual daily transaction entry (expense or income) denominated in IDR."""

    TYPE_EXPENSE = 'expense'
    TYPE_INCOME = 'income'
    TRANSACTION_TYPES = [
        (TYPE_EXPENSE, 'Pengeluaran / Expense'),
        (TYPE_INCOME, 'Pemasukan / Income'),
    ]

    PAYMENT_QRIS = 'qris'
    PAYMENT_CASH = 'cash'
    PAYMENT_EWALLET = 'ewallet'
    PAYMENT_DEBIT = 'debit'
    PAYMENT_TRANSFER = 'transfer'
    PAYMENT_CREDIT = 'credit'

    PAYMENT_METHODS = [
        (PAYMENT_QRIS, 'QRIS'),
        (PAYMENT_CASH, 'Tunai / Cash'),
        (PAYMENT_EWALLET, 'E-Wallet'),
        (PAYMENT_DEBIT, 'Kartu Debit / Debit Card'),
        (PAYMENT_TRANSFER, 'Transfer Bank / Bank Transfer'),
        (PAYMENT_CREDIT, 'Kartu Kredit / Credit Card'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='expenses',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='expenses',
    )
    transaction_type = models.CharField(
        max_length=10,
        choices=TRANSACTION_TYPES,
        default=TYPE_EXPENSE,
    )
    title = models.CharField(max_length=140)
    amount = models.DecimalField(
        max_digits=15,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('1'))],
    )
    expense_date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS,
        default=PAYMENT_QRIS,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f'{self.title} - Rp {int(self.amount):,}'


class Budget(models.Model):
    """Monthly spending limit (overall or per-category) in IDR."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='budgets',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='budgets',
    )
    monthly_limit = models.DecimalField(
        max_digits=15,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('1'))],
    )
    month = models.DateField(help_text='First day of the target budget month')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-month', 'id']

    def __str__(self):
        label = self.category.name_id if self.category else 'Total Bulanan'
        return f'{label} ({self.month:%Y-%m}) - Rp {int(self.monthly_limit):,}'


class RecurringTransaction(models.Model):
    """Scheduled recurring expense or income rule (weekly or monthly)."""

    FREQ_WEEKLY = 'weekly'
    FREQ_MONTHLY = 'monthly'
    FREQUENCIES = [
        (FREQ_WEEKLY, 'Mingguan / Weekly'),
        (FREQ_MONTHLY, 'Bulanan / Monthly'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recurring_transactions',
    )
    transaction_type = models.CharField(
        max_length=10,
        choices=Expense.TRANSACTION_TYPES,
        default=Expense.TYPE_EXPENSE,
    )
    title = models.CharField(max_length=140)
    amount = models.DecimalField(
        max_digits=15,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('1'))],
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='recurring_transactions',
    )
    payment_method = models.CharField(
        max_length=20,
        choices=Expense.PAYMENT_METHODS,
        default=Expense.PAYMENT_TRANSFER,
    )
    frequency = models.CharField(
        max_length=10,
        choices=FREQUENCIES,
        default=FREQ_MONTHLY,
    )
    next_run_date = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['next_run_date', 'id']

    def __str__(self):
        return f'{self.title} ({self.frequency}) - Rp {int(self.amount):,}'
