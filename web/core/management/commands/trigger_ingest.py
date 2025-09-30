from django.core.management.base import BaseCommand
from core.tasks import ingest_excel_data
class Command(BaseCommand):
    help = 'Trigger ingestion task'
    def handle(self, *args, **options):
        res = ingest_excel_data.delay()
        self.stdout.write('Triggered ingestion task: ' + str(res))
