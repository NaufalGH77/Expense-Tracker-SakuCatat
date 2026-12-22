from django.contrib import admin
from .models import Budget, Category, Expense


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name_id', 'name_en', 'slug', 'color', 'is_default')
    search_fields = ('name_id', 'name_en', 'slug')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'amount', 'payment_method', 'expense_date')
    list_filter = ('category', 'payment_method', 'expense_date')
    search_fields = ('title', 'notes')


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ('category', 'monthly_limit', 'month')
    list_filter = ('month',)
