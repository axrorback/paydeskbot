import hashlib
import hmac
import itertools
import json
import time
import uuid
from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

import pytest
from django.conf import settings as django_settings
from rest_framework.test import APIClient

from apps.accounts.models import AuthSession, User
from apps.accounts.service import AuthService, UserService
from apps.artists.service import ArtistService
from apps.expenses.service import ExpenseService
from apps.producers.service import ProducerService
from apps.services.models import Service
from apps.services.service import ServiceWorkflow
from apps.settlements.service import SettlementService
from apps.transactions.service import PaymentService

_telegram_ids = itertools.count(1000)


def new_key() -> str:
    return uuid.uuid4().hex


@pytest.fixture(autouse=True)
def _isolated(settings, monkeypatch, tmp_path):
    """Testlar tashqi Redis, broker va media papkasiga tegmaydi."""
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": new_key()}
    }
    settings.MEDIA_ROOT = tmp_path
    settings.WEBAPP_URL = "https://app.example.uz"
    settings.TELEGRAM_BOT_TOKEN = "123456:TEST-TOKEN"
    # Test tranzaksiyasi ochiq turgan ulanishni bot yopib qo'ymasin.
    monkeypatch.setattr("bot.middlewares.close_old_connections", lambda: None)
    monkeypatch.setattr("apps.notifications.tasks.deliver_notification.delay", lambda pk: None)


@pytest.fixture
def admin(db) -> User:
    return UserService.create_admin(None, full_name="Admin Bosh", telegram_id=next(_telegram_ids))


@pytest.fixture
def make_producer(admin):
    def make(name: str = "Produser Bir", **extra):
        return ProducerService.create(admin, full_name=name, telegram_id=next(_telegram_ids), **extra)

    return make


@pytest.fixture
def make_artist(admin):
    def make(name: str = "San'atkor Bir", **extra):
        return ArtistService.create(admin, full_name=name, telegram_id=next(_telegram_ids), **extra)

    return make


@pytest.fixture
def producer(make_producer):
    return make_producer()


@pytest.fixture
def artist(make_artist, producer):
    return make_artist(producer=producer)


@pytest.fixture
def make_service(admin, artist, producer):
    def make(**extra) -> Service:
        data = {
            "title": "Karimovlar to'yi",
            "service_type": "WEDDING",
            "artist": artist,
            "producer": producer,
            "client_name": "Karimov Anvar",
            "event_date": date(2026, 12, 25),
            "agreed_amount": Decimal("10000000"),
            "confirm": True,
        }
        return ServiceWorkflow.create(admin, idempotency_key=new_key(), **(data | extra))

    return make


@pytest.fixture
def service(make_service) -> Service:
    return make_service()


@pytest.fixture
def add_income(admin):
    def add(service: Service, amount: str, **extra):
        data = {"idempotency_key": new_key(), "method": "CASH", "paid_on": date(2026, 1, 15)} | extra
        return PaymentService.record_income(admin, service, amount=Decimal(amount), **data)

    return add


@pytest.fixture
def add_expense(admin):
    def add(service: Service, amount: str, *, actor: User | None = None, approve: bool = True, **extra):
        data = {
            "idempotency_key": new_key(),
            "title": "Transport",
            "category": "TRANSPORT",
            "spent_on": date(2026, 1, 15),
        } | extra
        return ExpenseService.submit(actor or admin, service, amount=Decimal(amount), approve=approve, **data)

    return add


@pytest.fixture
def settle(admin):
    def run(service: Service):
        ServiceWorkflow.transition(admin, service, "complete")
        ServiceWorkflow.transition(admin, service, "submit_settlement")
        service.refresh_from_db()
        return SettlementService.approve(admin, service, SettlementService.preview(service).fingerprint)

    return run


@pytest.fixture
def settled(service, add_income, add_expense, settle):
    """Texnik topshiriqdagi misol: 10 mln tushum, 2 mln xarajat."""
    add_income(service, "10000000")
    for category, amount in [
        ("TRANSPORT", "500000"),
        ("FOOD", "200000"),
        ("MUSICIANS", "800000"),
        ("OTHER", "500000"),
    ]:
        add_expense(service, amount, category=category)
    return settle(service)


@pytest.fixture
def pay(admin):
    def run(share, amount: str, **extra):
        data = {"idempotency_key": new_key(), "method": "CARD", "paid_on": date(2026, 2, 1)} | extra
        return PaymentService.create_payout(admin, share, amount=Decimal(amount), **data)

    return run


@pytest.fixture
def client_for():
    """To'liq tasdiqlangan sessiyaga ega API klienti."""

    def make(user: User) -> APIClient:
        issued = AuthService._issue(user)
        AuthSession.objects.filter(pk=issued.session.pk).update(is_verified=True)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {issued.token}")
        return client

    return make


@pytest.fixture
def init_data():
    def make(telegram_id: int, *, token: str | None = None, age: int = 0, **extra) -> str:
        fields = {
            "auth_date": str(int(time.time()) - age),
            "query_id": "AAE",
            "user": json.dumps({"id": telegram_id, "username": "tester"}),
        } | extra
        check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
        bot_token = token or django_settings.TELEGRAM_BOT_TOKEN
        secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
        return urlencode(fields | {"hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()})

    return make
