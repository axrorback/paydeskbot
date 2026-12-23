from celery import shared_task
from django.utils import timezone

from apps.accounts.models import AuthSession, OneTimeToken


@shared_task
def purge_expired_credentials() -> None:
    now = timezone.now()
    AuthSession.objects.filter(expires_at__lt=now).delete()
    OneTimeToken.objects.filter(expires_at__lt=now).delete()
