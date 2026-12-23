from rest_framework import serializers

from apps.core.fields import MoneyIn
from apps.transactions.models import Payment, PaymentMethod, Transaction


class ClientPaymentInput(serializers.Serializer):
    amount = MoneyIn(min_value=1)
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    paid_on = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=300, default="")


class PayoutInput(ClientPaymentInput):
    completed = serializers.BooleanField(default=True)


class PaymentSerializer(serializers.ModelSerializer):
    service_title = serializers.CharField(source="service.title")
    recipient_name = serializers.CharField(source="share.recipient.full_name", default=None)
    created_by_name = serializers.CharField(source="created_by.full_name")

    class Meta:
        model = Payment
        fields = [
            "id",
            "kind",
            "status",
            "service",
            "service_title",
            "share",
            "recipient_name",
            "amount",
            "method",
            "paid_on",
            "note",
            "status_reason",
            "created_by_name",
            "created_at",
        ]


class TransactionSerializer(serializers.ModelSerializer):
    service_title = serializers.CharField(source="service.title")
    artist_name = serializers.CharField(source="service.artist.user.full_name")
    recipient_name = serializers.CharField(source="payment.share.recipient.full_name", default=None)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "type",
            "bucket",
            "amount",
            "service",
            "service_title",
            "artist_name",
            "recipient_name",
            "reversal_of",
            "occurred_on",
            "note",
            "created_at",
        ]
