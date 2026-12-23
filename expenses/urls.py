from django.urls import path
from . import views

app_name = 'expenses'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('expenses/add/', views.expense_create, name='expense_create'),
    path('expenses/<int:pk>/edit/', views.expense_edit, name='expense_edit'),
    path('expenses/<int:pk>/delete/', views.expense_delete, name='expense_delete'),
    path('report/', views.report_preview, name='report'),
    path('report/export/csv/', views.export_expenses_csv, name='export_csv'),
    path('plan/', views.plan_preview, name='plan'),
    path('plan/<int:pk>/delete/', views.budget_delete, name='budget_delete'),
    path('plan/recurring/add/', views.recurring_create, name='recurring_create'),
    path('plan/recurring/<int:pk>/toggle/', views.recurring_toggle, name='recurring_toggle'),
    path('plan/recurring/<int:pk>/delete/', views.recurring_delete, name='recurring_delete'),
    path('settings/', views.settings_view, name='settings'),
    path('set-language/<str:lang_code>/', views.set_language, name='set_language'),
    path('set-theme/<str:theme_mode>/', views.set_theme, name='set_theme'),
]
