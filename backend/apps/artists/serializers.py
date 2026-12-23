from rest_framework import serializers

from apps.accounts.capabilities import Role
from apps.accounts.serializers import ContactSerializer
from apps.artists.models import Artist
from apps.core.fields import MoneyOut, PercentIn
from apps.producers.models import Producer


class ArtistSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    telegram_id = serializers.IntegerField(source="user.telegram_id", read_only=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    producer_name = serializers.CharField(source="producer.user.full_name", default=None, read_only=True)
    has_photo = serializers.SerializerMethodField()
    gross_income = MoneyOut()
    approved_expenses = MoneyOut()
    net_profit = MoneyOut()
    earned = MoneyOut()
    paid = MoneyOut()
    outstanding = MoneyOut()

    # San'atkorning shaxsiy hisobi va Telegram ID si produserga ko'rsatilmaydi.
    HIDDEN_FROM_PRODUCER = ("telegram_id", "user_id", "earned", "paid", "outstanding")

    class Meta:
        model = Artist
        fields = [
            "id",
            "user_id",
            "full_name",
            "phone",
            "telegram_id",
            "is_active",
            "has_photo",
            "producer",
            "producer_name",
            "default_percentage",
            "gross_income",
            "approved_expenses",
            "net_profit",
            "earned",
            "paid",
            "outstanding",
        ]

    def get_has_photo(self, artist: Artist) -> bool:
        return bool(artist.photo)

    def to_representation(self, artist: Artist) -> dict:
        data = super().to_representation(artist)
        if self.context["request"].user.role == Role.PRODUCER:
            for name in self.HIDDEN_FROM_PRODUCER:
                data.pop(name)
        return data


class ArtistWriteSerializer(ContactSerializer):
    producer = serializers.PrimaryKeyRelatedField(
        queryset=Producer.objects.select_related("user"), required=False, allow_null=True
    )
    default_percentage = PercentIn(required=False, allow_null=True)

    class Meta(ContactSerializer.Meta):
        fields = [*ContactSerializer.Meta.fields, "producer", "default_percentage"]
