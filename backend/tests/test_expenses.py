import io
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core.exceptions import AccessDenied, InvalidInput, InvalidState
from apps.expenses.models import Expense
from apps.expenses.service import ExpenseService
from apps.transactions.service import TransactionService
from tests.conftest import new_key

pytestmark = pytest.mark.django_db
D = Decimal


def total(service) -> Decimal:
    return TransactionService.service_totals(service).expenses


def test_producer_submits_and_admin_approves(admin, producer, service, add_expense):
    expense = add_expense(service, "500000", actor=producer.user, approve=False)
    assert (expense.status, total(service)) == ("PENDING", 0)
    ExpenseService.approve(admin, expense)
    assert total(service) == D("500000")
    with pytest.raises(InvalidState):
        ExpenseService.approve(admin, expense)


def test_producer_cannot_approve(producer, service, add_expense):
    expense = add_expense(service, "500000", actor=producer.user, approve=False)
    with pytest.raises(AccessDenied):
        ExpenseService.approve(producer.user, expense)
    with pytest.raises(AccessDenied):
        add_expense(service, "500000", actor=producer.user, approve=True)


def test_foreign_producer_and_artist_cannot_submit(make_producer, artist, service, add_expense):
    for user in (make_producer("Begona").user, artist.user):
        with pytest.raises(AccessDenied):
            add_expense(service, "1000", actor=user, approve=False)


def test_reject_needs_reason_and_is_not_counted(admin, service, add_expense):
    expense = add_expense(service, "500000", approve=False)
    with pytest.raises(InvalidInput):
        ExpenseService.reject(admin, expense, " ")
    ExpenseService.reject(admin, expense, "Chek yo'q")
    assert total(service) == 0


def test_cancel_rules(admin, producer, service, add_expense):
    own = add_expense(service, "1000", actor=producer.user, approve=False)
    assert ExpenseService.cancel(producer.user, own, "Adashib kiritdim").status == "CANCELLED"

    approved = add_expense(service, "2000", actor=producer.user, approve=False)
    ExpenseService.approve(admin, approved)
    with pytest.raises(AccessDenied):
        ExpenseService.cancel(producer.user, approved, "Kerak emas")
    ExpenseService.cancel(admin, approved, "Kerak emas")
    assert total(service) == 0


def test_repeated_submission_creates_one_expense(service, add_expense):
    key = new_key()
    first = add_expense(service, "1000", idempotency_key=key)
    assert add_expense(service, "1000", idempotency_key=key).pk == first.pk
    assert total(service) == D("1000")


def test_receipt_is_validated_and_reencoded(service, add_expense):
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x010E] = "yashirin izoh"
    Image.new("RGB", (20, 20), "red").save(buffer, "JPEG", exif=exif)
    receipt = SimpleUploadedFile("../../chek.php", buffer.getvalue())
    expense = add_expense(service, "1000", receipt=receipt)
    assert expense.receipt.name.endswith(".jpg")
    assert b"yashirin" not in expense.receipt.read()

    for content in (b"<svg onload=alert(1)>", b"<?php echo 1;", b"\x89PNG\r\n\x1a\nbroken"):
        with pytest.raises(InvalidInput):
            add_expense(service, "1000", receipt=SimpleUploadedFile("a.png", content))
    assert Expense.objects.count() == 1
