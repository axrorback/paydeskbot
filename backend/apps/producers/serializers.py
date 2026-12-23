from rest_framework import serializers

from apps.accounts.serializers import ContactSerializer
from apps.core.fields import MoneyOut, PercentIn
from apps.producers.models import Producer


class ProducerSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    telegram_id = serializers.IntegerField(source="user.telegram_id", read_only=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    artist_count = serializers.IntegerField(read_only=True)
    gross_income = MoneyOut()
    approved_expenses = MoneyOut()
    net_profit = MoneyOut()
    earned = MoneyOut()
    paid = MoneyOut()
    outstanding = MoneyOut()

    class Meta:
        model = Producer
        fields = [
            "id",
            "user_id",
            "full_name",
            "phone",
            "telegram_id",
            "is_active",
            "default_percentage",
            "artist_count",
            "gross_income",
            "approved_expenses",
            "net_profit",
            "earned",
            "paid",
            "outstanding",
        ]


class ProducerWriteSerializer(ContactSerializer):
    default_percentage = PercentIn(required=False, allow_null=True)

    class Meta(ContactSerializer.Meta):
        fields = [*ContactSerializer.Meta.fields, "default_percentage"]
