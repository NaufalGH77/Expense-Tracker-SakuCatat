from django.core.management.base import BaseCommand
from expenses.services import ensure_default_categories, seed_sample_expenses


class Command(BaseCommand):
    help = 'Seed default expense categories and optional sample IDR transactions.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--with-sample',
            action='store_true',
            help='Also insert realistic sample IDR expense transactions.',
        )

    def handle(self, *args, **options):
        cat_count = ensure_default_categories()
        self.stdout.write(self.style.SUCCESS(f'Default categories ready ({cat_count} newly created).'))

        if options['with_sample']:
            tx_count = seed_sample_expenses()
            self.stdout.write(self.style.SUCCESS(f'Sample transactions seeded ({tx_count} newly created).'))
