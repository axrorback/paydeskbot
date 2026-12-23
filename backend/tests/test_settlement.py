from decimal import Decimal

import pytest
from django.db import DatabaseError, IntegrityError, transaction

from apps.audit.models import AuditLog
from apps.core.exceptions import AccessDenied, Conflict, InvalidInput, InvalidState
from apps.finance.service import AgreementService, FinanceSettingsService
from apps.services.models import Service
from apps.services.service import ServiceWorkflow
from apps.settlements.models import Settlement
from apps.settlements.service import SettlementService
from apps.transactions.models import Transaction
from apps.transactions.service import PaymentService, TransactionService
from tests.conftest import new_key

pytestmark = pytest.mark.django_db
D = Decimal


def shares(settlement) -> dict[str, Decimal]:
    return dict(settlement.shares.values_list("recipient_type", "amount"))


def adjust(admin, settlement, gross="0", expense="0", key=None):
    return SettlementService.adjust(
        admin,
        settlement,
        idempotency_key=key or new_key(),
        gross_delta=D(gross),
        expense_delta=D(expense),
        reason="Kech kelgan tushum",
    )


def test_full_flow_matches_specification(settled, service):
    service.refresh_from_db()
    assert service.status == "SETTLED"
    assert (settled.net_profit, settled.admin_commission) == (D("8000000"), D("800000"))
    assert shares(settled) == {"ARTIST": D("4320000"), "PRODUCER": D("2880000")}
    commission = Transaction.objects.get(type="ADMIN_COMMISSION")
    assert commission.amount == D("800000")


def test_only_approved_expenses_count(service, add_income, add_expense):
    add_income(service, "10000000")
    add_expense(service, "2000000")
    add_expense(service, "9000000", approve=False)
    preview = SettlementService.preview(service)
    assert preview.result.approved_expenses == D("2000000")
    assert preview.pending_expenses == 1


def test_pending_expense_blocks_settlement(admin, service, add_income, add_expense):
    add_income(service, "10000000")
    add_expense(service, "1000", approve=False)
    ServiceWorkflow.transition(admin, service, "complete")
    with pytest.raises(InvalidState):
        ServiceWorkflow.transition(admin, service, "submit_settlement")


def test_loss_is_closed_without_shares(service, add_income, add_expense, settle):
    add_income(service, "1000000")
    add_expense(service, "3000000")
    settlement = settle(service)
    assert settlement.net_profit == D("-2000000")
    assert shares(settlement) == {}
    assert not Transaction.objects.filter(bucket="COMMISSION").exists()


def test_approval_requires_the_numbers_admin_saw(admin, service, add_income):
    add_income(service, "10000000")
    stale = SettlementService.preview(service).fingerprint
    add_income(service, "500000")
    ServiceWorkflow.transition(admin, service, "complete")
    ServiceWorkflow.transition(admin, service, "submit_settlement")
    with pytest.raises(Conflict):
        SettlementService.approve(admin, service, stale)


def test_settlement_cannot_be_approved_twice(admin, settled, service):
    with pytest.raises(InvalidState):
        SettlementService.approve(admin, service, "0" * 64)
    assert Settlement.objects.count() == 1


def test_settled_service_is_frozen(admin, settled, service, add_income, add_expense):
    with pytest.raises(InvalidState):
        ServiceWorkflow.update(admin, service, agreed_amount=D("1"))
    with pytest.raises(InvalidState):
        add_income(service, "1000")
    with pytest.raises(InvalidState):
        add_expense(service, "1000")
    with pytest.raises(InvalidState):
        PaymentService.cancel(admin, service.payments.get(kind="INCOME"), "Xato kiritilgan")


def test_later_percentage_change_does_not_touch_existing_service(admin, service):
    FinanceSettingsService.update(admin, admin_percentage=D("25"), artist_percentage=D("50"))
    service.refresh_from_db()
    assert (service.admin_percentage, service.artist_percentage) == (D("10"), D("60"))


def test_adjustment_recalculates_with_original_terms(admin, settled, service):
    adjustment = adjust(admin, settled, gross="1000000")
    assert shares(settled) == {"ARTIST": D("4860000"), "PRODUCER": D("3240000")}
    assert (adjustment.commission_delta, adjustment.artist_delta) == (D("100000"), D("540000"))
    settled.refresh_from_db()
    assert settled.net_profit == D("8000000")  # Snapshot o'zgarmaydi.
    totals = TransactionService.service_totals(service)
    assert (totals.income, totals.commission) == (D("11000000"), D("900000"))


def test_adjustment_is_idempotent(admin, settled):
    key = new_key()
    first = adjust(admin, settled, expense="500000", key=key)
    assert adjust(admin, settled, expense="500000", key=key).pk == first.pk
    with pytest.raises(Conflict):
        adjust(admin, settled, expense="600000", key=key)


def test_adjustment_cannot_go_below_paid_amount(admin, settled, pay):
    pay(settled.shares.get(recipient_type="ARTIST"), "4000000")
    with pytest.raises(InvalidState):
        adjust(admin, settled, expense="7000000")
    assert shares(settled)["ARTIST"] == D("4320000")


def test_reversal_reopens_service_and_allows_new_revision(admin, settled, service, add_income, settle):
    SettlementService.reverse(admin, settled, "Foiz noto'g'ri kiritilgan")
    service.refresh_from_db()
    assert service.status == "COMPLETED"
    assert TransactionService.service_totals(service).commission == 0

    ServiceWorkflow.update(admin, service, artist_percentage=D("50"), producer_percentage=D("50"))
    ServiceWorkflow.transition(admin, service, "submit_settlement")
    service.refresh_from_db()
    again = SettlementService.approve(admin, service, SettlementService.preview(service).fingerprint)
    assert again.revision == 2
    assert shares(again) == {"ARTIST": D("3600000"), "PRODUCER": D("3600000")}


def test_reversal_after_adjustment_keeps_real_money(admin, settled, service):
    adjust(admin, settled, gross="1000000")
    SettlementService.reverse(admin, settled, "Qayta hisoblash")
    totals = TransactionService.service_totals(service)
    assert (totals.income, totals.commission) == (D("11000000"), D("0"))


def test_reversal_is_blocked_while_payouts_exist(admin, settled, pay):
    payment = pay(settled.shares.first(), "1000")
    with pytest.raises(InvalidState):
        SettlementService.reverse(admin, settled, "Sabab bor")
    PaymentService.cancel(admin, payment, "Xato to'lov")
    SettlementService.reverse(admin, settled, "Sabab bor")


def test_ledger_and_audit_are_append_only(settled):
    for model in (Transaction, AuditLog):
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.all().delete() if model is AuditLog else model.objects.update(amount=1)
        with pytest.raises(DatabaseError), transaction.atomic():
            model.objects.filter(pk=model.objects.first().pk).update(created_at="2020-01-01T00:00Z")


def test_database_rejects_split_that_is_not_100(service):
    with pytest.raises(IntegrityError), transaction.atomic():
        Service.objects.filter(pk=service.pk).update(artist_percentage=D("70"))


@pytest.mark.parametrize("percents", [("60", "30"), ("70", "40"), ("120", "-20")])
def test_service_rejects_wrong_split(make_service, percents):
    with pytest.raises(InvalidInput):
        make_service(artist_percentage=D(percents[0]), producer_percentage=D(percents[1]))


def test_agreement_precedence(make_artist, make_producer):
    plain_producer, dealing_producer = make_producer("A"), make_producer("B", default_percentage=D("25"))
    plain, dealing = make_artist("C"), make_artist("D", default_percentage=D("70"))

    def artist_percent(artist, producer, **extra):
        return AgreementService.resolve(artist, producer, **extra).artist_percentage

    assert artist_percent(plain, plain_producer) == D("60")
    assert artist_percent(plain, dealing_producer) == D("75")
    assert artist_percent(dealing, dealing_producer) == D("70")
    assert artist_percent(dealing, dealing_producer, artist_percentage=D("55")) == D("55")
    assert artist_percent(dealing, None) == D("100")


def test_service_without_producer_gives_everything_to_artist(make_service, add_income, settle):
    service = make_service(producer=None)
    add_income(service, "1000000")
    assert shares(settle(service)) == {"ARTIST": D("900000")}


def test_cancel_requires_refund_and_reason(admin, service, add_income):
    add_income(service, "3000000")
    with pytest.raises(InvalidInput):
        ServiceWorkflow.transition(admin, service, "cancel")
    with pytest.raises(InvalidState):
        ServiceWorkflow.transition(admin, service, "cancel", reason="Mijoz voz kechdi")
    from datetime import date

    PaymentService.record_refund(
        admin, service, idempotency_key=new_key(), amount=D("3000000"), method="CASH", paid_on=date(2026, 1, 20)
    )
    service = ServiceWorkflow.transition(admin, service, "cancel", reason="Mijoz voz kechdi")
    assert service.status == "CANCELLED"


def test_invalid_transition_is_rejected(admin, service):
    with pytest.raises(InvalidState):
        ServiceWorkflow.transition(admin, service, "submit_settlement")


def test_non_admin_cannot_run_financial_operations(settled, service, artist, producer):
    for user in (artist.user, producer.user):
        with pytest.raises(AccessDenied):
            SettlementService.reverse(user, settled, "Sabab bor")
        with pytest.raises(AccessDenied):
            ServiceWorkflow.transition(user, service, "complete")


def test_every_step_is_audited(admin, settled):
    actions = set(AuditLog.objects.values_list("action", flat=True))
    assert {
        "service.created",
        "payment.income",
        "expense.submitted",
        "expense.approved",
        "service.complete",
        "settlement.approved",
    } <= actions
    entry = AuditLog.objects.get(action="settlement.approved")
    assert entry.user == admin
    assert entry.new_values["artist_share"] == "4320000"
