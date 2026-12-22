from decimal import Decimal
import tempfile
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .i18n import format_idr
from .models import Category, Expense, RecurringTransaction
from .services import ensure_default_categories


class ExpenseTrackerStage1Tests(TestCase):
    def setUp(self):
        ensure_default_categories()
        self.food = Category.objects.get(slug='food-dining')
        self.user = User.objects.create_user(
            username='naufal',
            email='naufal@example.com',
            password='StrongPassword123!',
        )
        self.other_user = User.objects.create_user(
            username='budi',
            email='budi@example.com',
            password='StrongPassword123!',
        )
        self.client.force_login(self.user)

    def test_format_idr(self):
        self.assertEqual(format_idr(0), 'Rp 0')
        self.assertEqual(format_idr(35000), 'Rp 35.000')
        self.assertEqual(format_idr(1250000), 'Rp 1.250.000')
        self.assertEqual(format_idr(45000, signed=True), '-Rp 45.000')

    def test_default_categories_seeded_idempotently(self):
        initial_count = Category.objects.count()
        self.assertGreaterEqual(initial_count, 8)
        ensure_default_categories()
        self.assertEqual(Category.objects.count(), initial_count)

    def test_dashboard_renders_and_shows_summary(self):
        Expense.objects.create(
            user=self.user,
            title='Nasi Goreng Spesial',
            amount=Decimal('28000'),
            category=self.food,
            expense_date=timezone.localdate(),
            payment_method=Expense.PAYMENT_QRIS,
        )
        response = self.client.get(reverse('expenses:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Nasi Goreng Spesial')
        self.assertContains(response, 'Rp 28.000')

    def test_create_edit_delete_expense_flow(self):
        today = timezone.localdate()
        # Create
        create_resp = self.client.post(
            reverse('expenses:expense_create'),
            {
                'transaction_type': Expense.TYPE_EXPENSE,
                'title': 'Kopi Susu Gula Aren',
                'amount': '80000',
                'category': self.food.pk,
                'expense_date': today.isoformat(),
                'payment_method': Expense.PAYMENT_EWALLET,
                'notes': 'Pagi hari',
            },
        )
        self.assertEqual(create_resp.status_code, 302)
        expense = Expense.objects.get(title='Kopi Susu Gula Aren')
        self.assertEqual(expense.amount, Decimal('80000'))

        # Edit
        edit_resp = self.client.post(
            reverse('expenses:expense_edit', args=[expense.pk]),
            {
                'transaction_type': Expense.TYPE_EXPENSE,
                'title': 'Kopi Susu Oat',
                'amount': '32000',
                'category': self.food.pk,
                'expense_date': today.isoformat(),
                'payment_method': Expense.PAYMENT_QRIS,
                'notes': 'Updated',
            },
        )
        self.assertEqual(edit_resp.status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(expense.title, 'Kopi Susu Oat')
        self.assertEqual(expense.amount, Decimal('32000'))

        # Delete
        del_resp = self.client.post(reverse('expenses:expense_delete', args=[expense.pk]))
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=expense.pk).exists())

    def test_rejects_non_positive_amount(self):
        response = self.client.post(
            reverse('expenses:expense_create'),
            {
                'title': 'Invalid Item',
                'amount': '0',
                'category': self.food.pk,
                'expense_date': timezone.localdate().isoformat(),
                'payment_method': Expense.PAYMENT_CASH,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.filter(title='Invalid Item').exists())

    def test_language_switch_id_and_en(self):
        # Switch to English
        resp_en = self.client.post(
            reverse('expenses:set_language', args=['en']),
            {'next': '/settings/'},
            follow=True,
        )
        self.assertEqual(resp_en.status_code, 200)
        self.assertContains(resp_en, 'App Settings')
        self.assertContains(resp_en, 'Interface Language')

        # Switch back to Indonesian
        resp_id = self.client.post(
            reverse('expenses:set_language', args=['id']),
            {'next': '/settings/'},
            follow=True,
        )
        self.assertEqual(resp_id.status_code, 200)
        self.assertContains(resp_id, 'Pengaturan Aplikasi')

    def test_unauthenticated_user_redirected_to_login(self):
        self.client.logout()
        resp = self.client.get(reverse('expenses:dashboard'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('/accounts/login/', resp.url)

    def test_register_and_logout_flow(self):
        self.client.logout()
        reg_resp = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'siti',
                'email': 'siti@example.com',
                'password1': 'StrongPassword123!',
                'password2': 'StrongPassword123!',
            },
            follow=True,
        )
        self.assertEqual(reg_resp.status_code, 200)
        self.assertTrue(User.objects.filter(username='siti').exists())

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertEqual(logout_resp.status_code, 302)

    def test_multi_user_data_isolation(self):
        budi_expense = Expense.objects.create(
            user=self.other_user,
            title='Rahasia Budi',
            amount=Decimal('50000'),
            category=self.food,
            expense_date=timezone.localdate(),
            payment_method=Expense.PAYMENT_CASH,
        )
        # Naufal should not see Budi's expense on dashboard
        dash_resp = self.client.get(reverse('expenses:dashboard'))
        self.assertNotContains(dash_resp, 'Rahasia Budi')

        # Naufal cannot edit or delete Budi's expense
        edit_resp = self.client.get(reverse('expenses:expense_edit', args=[budi_expense.pk]))
        self.assertEqual(edit_resp.status_code, 404)
        del_resp = self.client.post(reverse('expenses:expense_delete', args=[budi_expense.pk]))
        self.assertEqual(del_resp.status_code, 404)
        self.assertTrue(Expense.objects.filter(pk=budi_expense.pk).exists())

    def test_report_page_and_csv_export(self):
        today = timezone.localdate()
        Expense.objects.create(
            user=self.user,
            title='Makan Siang',
            amount=Decimal('45000'),
            category=self.food,
            expense_date=today,
            payment_method=Expense.PAYMENT_QRIS,
        )
        report_resp = self.client.get(reverse('expenses:report'))
        self.assertEqual(report_resp.status_code, 200)
        self.assertContains(report_resp, 'Rp 45.000')
        self.assertContains(report_resp, 'Makanan &amp; Minuman')

        csv_resp = self.client.get(reverse('expenses:export_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        csv_text = csv_resp.content.decode('utf-8')
        self.assertIn('Makan Siang', csv_text)
        self.assertIn('45000', csv_text)

    def test_budget_plan_create_and_delete(self):
        today = timezone.localdate()
        Expense.objects.create(
            user=self.user,
            title='Belanja Mingguan',
            amount=Decimal('400000'),
            category=self.food,
            expense_date=today,
            payment_method=Expense.PAYMENT_DEBIT,
        )
        # Set category budget = 500.000 (80% spent -> warning)
        plan_resp = self.client.post(
            reverse('expenses:plan'),
            {'category': self.food.pk, 'monthly_limit': '500000'},
            follow=True,
        )
        self.assertEqual(plan_resp.status_code, 200)
        self.assertContains(plan_resp, '80%')

        budget = self.user.budgets.first()
        self.assertIsNotNone(budget)
        del_resp = self.client.post(reverse('expenses:budget_delete', args=[budget.pk]), follow=True)
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(self.user.budgets.filter(pk=budget.pk).exists())

    def test_income_and_net_balance_calculation(self):
        today = timezone.localdate()
        salary_cat = Category.objects.get(slug='salary')

        self.client.post(
            reverse('expenses:expense_create'),
            {
                'transaction_type': Expense.TYPE_INCOME,
                'title': 'Gaji Bulan Ini',
                'amount': '5000000',
                'category': salary_cat.pk,
                'expense_date': today.isoformat(),
                'payment_method': Expense.PAYMENT_TRANSFER,
                'notes': '',
            },
        )
        Expense.objects.create(
            user=self.user,
            transaction_type=Expense.TYPE_EXPENSE,
            title='Bayar Kos',
            amount=Decimal('1500000'),
            category=self.food,
            expense_date=today,
            payment_method=Expense.PAYMENT_TRANSFER,
        )

        dash_resp = self.client.get(reverse('expenses:dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['monthly_income'], Decimal('5000000'))
        self.assertEqual(dash_resp.context['monthly_total'], Decimal('1500000'))
        self.assertEqual(dash_resp.context['net_balance'], Decimal('3500000'))
        self.assertContains(dash_resp, 'Rp 3.500.000')

        income_report = self.client.get(reverse('expenses:report') + '?type=income')
        self.assertEqual(income_report.status_code, 200)
        self.assertContains(income_report, 'Rp 5.000.000')

    def test_amount_widget_step_is_one(self):
        resp = self.client.get(reverse('expenses:expense_create'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'step="1"')

    def test_live_search_partial_and_modal_edit_metadata(self):
        today = timezone.localdate()
        exp = Expense.objects.create(
            user=self.user,
            transaction_type=Expense.TYPE_EXPENSE,
            title='Bakso Urat Spesial',
            amount=Decimal('25000'),
            category=self.food,
            expense_date=today,
            payment_method=Expense.PAYMENT_CASH,
        )
        # Dashboard renders category metadata JSON & edit button with preserved YYYY-MM-DD date
        dash_resp = self.client.get(reverse('expenses:dashboard'))
        self.assertContains(dash_resp, 'id="categories-meta-data"')
        self.assertContains(dash_resp, f'data-date="{today.isoformat()}"')

        # Partial endpoint returns matching filtered transactions
        partial_resp = self.client.get(reverse('expenses:dashboard') + '?q=Bakso&partial=1')
        self.assertEqual(partial_resp.status_code, 200)
        self.assertContains(partial_resp, 'Bakso Urat Spesial')
        self.assertNotContains(partial_resp, '<aside')

    def test_settings_profile_update_avatar_and_sign_out_button(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                settings_page = self.client.get(reverse('expenses:settings'))
                self.assertEqual(settings_page.status_code, 200)
                self.assertContains(settings_page, reverse('accounts:logout'))

                # Reject duplicate username owned by other_user
                dup_resp = self.client.post(
                    reverse('expenses:settings'),
                    {
                        'action': 'update_profile',
                        'username': 'budi',
                        'first_name': 'Naufal A',
                        'email': 'naufal_new@example.com',
                    },
                )
                self.assertEqual(dup_resp.status_code, 200)
                self.user.refresh_from_db()
                self.assertEqual(self.user.username, 'naufal')

                # Reject non-image avatar extension
                bad_file = SimpleUploadedFile('notes.txt', b'not an image', content_type='text/plain')
                bad_resp = self.client.post(
                    reverse('expenses:settings'),
                    {
                        'action': 'update_profile',
                        'username': 'naufal_dev',
                        'first_name': 'Naufal Abdullah',
                        'email': 'naufal_new@example.com',
                        'avatar': bad_file,
                    },
                )
                self.assertEqual(bad_resp.status_code, 200)
                self.user.refresh_from_db()
                self.assertEqual(self.user.username, 'naufal')

                # Valid profile update + PNG upload
                png_bytes = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
                good_file = SimpleUploadedFile('avatar.png', png_bytes, content_type='image/png')
                ok_resp = self.client.post(
                    reverse('expenses:settings'),
                    {
                        'action': 'update_profile',
                        'username': 'naufal_dev',
                        'first_name': 'Naufal Abdullah',
                        'email': 'naufal_new@example.com',
                        'avatar': good_file,
                    },
                    follow=True,
                )
                self.assertEqual(ok_resp.status_code, 200)
                self.user.refresh_from_db()
                self.assertEqual(self.user.username, 'naufal_dev')
                self.assertEqual(self.user.first_name, 'Naufal Abdullah')
                self.assertEqual(self.user.email, 'naufal_new@example.com')
                self.assertTrue(bool(self.user.profile.avatar))

                # Remove avatar
                rm_resp = self.client.post(
                    reverse('expenses:settings'),
                    {'action': 'remove_avatar'},
                    follow=True,
                )
                self.assertEqual(rm_resp.status_code, 200)
                self.user.profile.refresh_from_db()
                self.assertFalse(bool(self.user.profile.avatar))

    def test_recurring_transaction_auto_process_toggle_and_delete(self):
        today = timezone.localdate()
        # Create a recurring rule due today -> should auto-create 1 Expense and advance next_run_date
        resp = self.client.post(
            reverse('expenses:recurring_create'),
            {
                'transaction_type': Expense.TYPE_EXPENSE,
                'title': 'Langganan Internet',
                'amount': '350000',
                'category': self.food.pk,
                'payment_method': Expense.PAYMENT_TRANSFER,
                'frequency': RecurringTransaction.FREQ_MONTHLY,
                'next_run_date': today.isoformat(),
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        rule = RecurringTransaction.objects.get(user=self.user, title='Langganan Internet')
        self.assertGreater(rule.next_run_date, today)
        self.assertTrue(Expense.objects.filter(user=self.user, title='Langganan Internet').exists())

        # Toggle pause
        self.client.post(reverse('expenses:recurring_toggle', args=[rule.pk]))
        rule.refresh_from_db()
        self.assertFalse(rule.is_active)

        # Delete
        self.client.post(reverse('expenses:recurring_delete', args=[rule.pk]))
        self.assertFalse(RecurringTransaction.objects.filter(pk=rule.pk).exists())
