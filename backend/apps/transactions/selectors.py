from typing import TYPE_CHECKING

from django.db.models import Q, QuerySet

from apps.services.selectors import service_scope
from apps.transactions.models import Bucket, Payment, PaymentKind, Transaction

if TYPE_CHECKING:
    from apps.accounts.models import User


def visible_transactions(user: "User") -> QuerySet[Transaction]:
    """San'atkor va produser: o'z xizmatlari tushum/xarajati va faqat o'ziga to'langan ulushlar."""
    queryset = Transaction.objects.select_related("service__artist__user", "payment__share__recipient")
    if user.is_admin:
        return queryset
    shared = Q(bucket__in=[Bucket.INCOME, Bucket.EXPENSE])
    return queryset.filter(service_scope(user, "service__")).filter(shared | Q(payment__share__recipient=user))


def visible_payments(user: "User") -> QuerySet[Payment]:
    queryset = Payment.objects.select_related("service", "share__recipient", "created_by")
    if user.is_admin:
        return queryset
    client_side = Q(kind__in=[PaymentKind.INCOME, PaymentKind.REFUND])
    return queryset.filter(service_scope(user, "service__")).filter(client_side | Q(share__recipient=user))
