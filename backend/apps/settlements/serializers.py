from typing import TYPE_CHECKING, Any

from django.db.models import Sum
from rest_framework import serializers

from apps.core.fields import MoneyIn, MoneyOut
from apps.settlements.models import Settlement, SettlementShare
from apps.settlements.service import SettlementPreview
from apps.transactions.models import Bucket

if TYPE_CHECKING:
    from apps.accounts.models import User


class ApproveInput(serializers.Serializer):
    fingerprint = serializers.RegexField(r"^[0-9a-f]{64}$")


class AdjustmentInput(serializers.Serializer):
    gross_delta = MoneyIn(default=0)
    expense_delta = MoneyIn(default=0)
    reason = serializers.CharField(min_length=3, max_length=300)


class ShareSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source="recipient.full_name")
    service = serializers.IntegerField(source="settlement.service_id")
    service_title = serializers.CharField(source="settlement.service.title")
    event_date = serializers.DateField(source="settlement.service.event_date")
    remaining = MoneyOut()
    available = MoneyOut()

    class Meta:
        model = SettlementShare
        fields = [
            "id",
            "recipient_type",
            "recipient",
            "recipient_name",
            "service",
            "service_title",
            "event_date",
            "amount",
            "paid_amount",
            "reserved_amount",
            "remaining",
            "available",
            "status",
            "created_at",
        ]


def preview_payload(preview: SettlementPreview) -> dict[str, Any]:
    result, terms = preview.result, preview.terms
    return {
        "gross_income": result.gross_income,
        "approved_expenses": result.approved_expenses,
        "net_profit": result.net_profit,
        "admin_percentage": terms.admin_percentage,
        "artist_percentage": terms.artist_percentage,
        "producer_percentage": terms.producer_percentage,
        "admin_commission": result.admin_commission,
        "distributable_profit": result.distributable_profit,
        "artist_share": result.artist_share,
        "producer_share": result.producer_share,
        "is_distributable": result.is_distributable,
        "pending_expenses": preview.pending_expenses,
        "unpaid_by_client": preview.unpaid_by_client,
        "fingerprint": preview.fingerprint,
    }


def settlement_payload(settlement: Settlement, viewer: "User") -> dict[str, Any]:
    """Administrator to'liq hisobni, qolganlar umumiy natija va faqat o'z ulushini ko'radi."""
    shares = settlement.shares.select_related("recipient", "settlement__service").order_by("id")
    if not viewer.is_admin:
        shares = shares.filter(recipient=viewer)
    payload: dict[str, Any] = {
        "id": settlement.pk,
        "revision": settlement.revision,
        "status": settlement.status,
        "approved_at": settlement.approved_at,
        "gross_income": settlement.gross_income,
        "approved_expenses": settlement.approved_expenses,
        "net_profit": settlement.net_profit,
        "shares": ShareSerializer(shares, many=True).data,
    }
    if not viewer.is_admin:
        return payload
    commission = settlement.service.transactions.filter(settlement=settlement, bucket=Bucket.COMMISSION).aggregate(
        total=Sum("amount")
    )["total"]
    return payload | {
        "admin_percentage": settlement.admin_percentage,
        "artist_percentage": settlement.artist_percentage,
        "producer_percentage": settlement.producer_percentage,
        "admin_commission": settlement.admin_commission,
        "distributable_profit": settlement.distributable_profit,
        "artist_share": settlement.artist_share,
        "producer_share": settlement.producer_share,
        "current_commission": commission or 0,
        "approved_by": settlement.approved_by.full_name,
        "reversal_reason": settlement.reversal_reason,
        "adjustments": [
            {
                "id": item.pk,
                "gross_delta": item.gross_delta,
                "expense_delta": item.expense_delta,
                "commission_delta": item.commission_delta,
                "artist_delta": item.artist_delta,
                "producer_delta": item.producer_delta,
                "reason": item.reason,
                "created_at": item.created_at,
                "created_by": item.created_by.full_name,
            }
            for item in settlement.adjustments.select_related("created_by")
        ],
    }
