"""python manage.py setup_jobs   creates the background jobs. Safe to run more than once."""
from django.core.management.base import BaseCommand
from django_q.models import Schedule


class Command(BaseCommand):
    help = "Create the job that ends expired packages every minute."

    def handle(self, *args, **options):
        Schedule.objects.update_or_create(
            name="End expired packages",
            defaults={
                "func": "hotspot.expiry.expire_due_packages",
                "schedule_type": Schedule.MINUTES,
                "minutes": 1,
                "repeats": -1,  # forever
            },
        )
        self.stdout.write(self.style.SUCCESS("Job ready: end expired packages every minute."))
