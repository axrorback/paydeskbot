import threading
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.utils import timezone

from apps.core.exceptions import Conflict, InvalidInput, InvalidState
from apps.settlements.models import SettlementShare
from apps.transactions.models import Payment, Transaction
from apps.transactions.service import PaymentService, TransactionService
from tests.conftest import new_key

D = Decimal


@pytest.fixture
def share(settled) -> SettlementShare:
    return settled.shares.get(recipient_type="ARTIST")


@pytest.mark.django_db
def test_partial_payment_leaves_remaining_debt(share, pay):
    pay(share, "2000000")
    share.refresh_from_db()
    assert (share.status, share.remaining) == ("PARTIAL", D("2320000"))
    pay(share, "2320000")
    share.refresh_from_db()
    assert (share.status, share.remaining) == ("PAID", D("0"))
    assert Transaction.objects.filter(type="ARTIST_PAYOUT").count() == 2


@pytest.mark.django_db
def test_overpayment_is_rejected(share, pay):
    with pytest.raises(InvalidInput):
        pay(share, "4320001")
    assert not Payment.objects.filter(kind="PAYOUT").exists()


@pytest.mark.django_db
def test_repeated_request_pays_once(share, pay):
    key = new_key()
    assert pay(share, "1000000", idempotency_key=key).pk == pay(share, "1000000", idempotency_key=key).pk
    share.refresh_from_db()
    assert share.paid_amount == D("1000000")
    with pytest.raises(Conflict):
        pay(share, "2000000", idempotency_key=key)


@pytest.mark.django_db
def test_pending_payout_reserves_then_confirms_or_fails(admin, share, pay):
    payment = pay(share, "4000000", completed=False)
    share.refresh_from_db()
    assert (payment.status, share.status, share.available) == ("PENDING", "PENDING", D("320000"))
    assert not payment.transactions.exists()
    with pytest.raises(InvalidInput):
        pay(share, "400000")

    PaymentService.confirm_payout(admin, payment)
    share.refresh_from_db()
    assert (share.paid_amount, share.reserved_amount) == (D("4000000"), D("0"))

    failing = pay(share, "320000", completed=False)
    failing = PaymentService.fail_payout(admin, failing, "Bank rad etdi")
    share.refresh_from_db()
    assert (failing.status, share.available) == ("FAILED", D("320000"))
    with pytest.raises(InvalidState):
        PaymentService.confirm_payout(admin, failing)


@pytest.mark.django_db
def test_cancelled_payout_adds_reversing_entry(admin, share, pay):
    payment = pay(share, "2000000")
    PaymentService.cancel(admin, payment, "Boshqa odamga yuborilgan")
    share.refresh_from_db()
    assert (share.status, share.paid_amount) == ("PENDING", D("0"))
    assert [t.amount for t in payment.transactions.order_by("id")] == [D("2000000"), D("-2000000")]
    with pytest.raises(InvalidState):
        PaymentService.cancel(admin, payment, "Yana bir marta")


@pytest.mark.django_db
def test_income_refund_and_cancel(admin, service, add_income):
    income = add_income(service, "5000000")
    data = {"method": "CASH", "paid_on": date(2026, 1, 16)}
    with pytest.raises(InvalidInput):
        PaymentService.record_refund(admin, service, idempotency_key=new_key(), amount=D("5000001"), **data)
    refund = PaymentService.record_refund(admin, service, idempotency_key=new_key(), amount=D("1000000"), **data)
    with pytest.raises(InvalidState):
        PaymentService.cancel(admin, income, "Xato kiritilgan")
    PaymentService.cancel(admin, refund, "Xato kiritilgan")
    PaymentService.cancel(admin, income, "Xato kiritilgan")
    assert TransactionService.service_totals(service).income == 0


@pytest.mark.django_db
@pytest.mark.parametrize("amount", ["0", "-5", "10.5", "NaN"])
def test_bad_amounts_are_rejected(service, add_income, amount):
    with pytest.raises(InvalidInput):
        add_income(service, amount)


@pytest.mark.django_db
def test_future_payment_date_is_rejected(service, add_income):
    with pytest.raises(InvalidInput):
        add_income(service, "1000", paid_on=timezone.localdate() + timedelta(days=1))


def _race(count: int, work) -> list[Exception | None]:
    """Bir amalni haqiqiy parallel ulanishlarda bajaradi."""
    barrier, results = threading.Barrier(count), []

    def run() -> None:
        try:
            barrier.wait()
            work()
            results.append(None)
        except Exception as exc:
            results.append(exc)
        finally:
            connection.close()

    threads = [threading.Thread(target=run) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


@pytest.mark.django_db(transaction=True)
def test_parallel_payouts_cannot_exceed_share(share, pay):
    results = _race(5, lambda: pay(share, "2000000"))
    assert results.count(None) == 2
    assert sum(isinstance(r, InvalidInput) for r in results) == 3
    share.refresh_from_db()
    assert share.paid_amount == D("4000000")


@pytest.mark.django_db(transaction=True)
def test_parallel_duplicate_requests_create_one_payment(share, pay):
    key = new_key()
    assert _race(5, lambda: pay(share, "2000000", idempotency_key=key)) == [None] * 5
    assert Payment.objects.filter(kind="PAYOUT").count() == 1


@pytest.mark.django_db(transaction=True)
def test_parallel_duplicate_service_creation(make_service):
    from apps.services.models import Service
    from apps.services.service import ServiceWorkflow

    template = make_service()
    key = new_key()

    def create() -> None:
        ServiceWorkflow.create(
            template.created_by,
            idempotency_key=key,
            title="Konsert",
            service_type="CONCERT",
            artist=template.artist,
            producer=template.producer,
            client_name="X",
            event_date=template.event_date,
            agreed_amount=D("5000000"),
        )

    assert _race(4, create) == [None] * 4
    assert Service.objects.filter(title="Konsert").count() == 1
