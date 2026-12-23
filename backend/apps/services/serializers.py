from rest_framework import serializers

from apps.accounts.capabilities import Role
from apps.artists.models import Artist
from apps.core.fields import MoneyIn, MoneyOut, PercentIn
from apps.producers.models import Producer
from apps.services.models import Service, ServiceAttachment, ServiceStatus
from apps.services.service import available_transitions


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceAttachment
        fields = ["id", "name", "created_at"]


class ServiceSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.user.full_name", read_only=True)
    producer_name = serializers.CharField(source="producer.user.full_name", default=None, read_only=True)
    received_amount = MoneyOut()
    expense_amount = MoneyOut()
    net_profit = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    # Har bir rol faqat o'z kelishuviga tegishli foizlarni ko'radi.
    HIDDEN = {
        Role.PRODUCER: ("admin_percentage",),
        Role.ARTIST: ("admin_percentage", "producer_percentage"),
    }

    class Meta:
        model = Service
        fields = [
            "id",
            "title",
            "service_type",
            "status",
            "artist",
            "artist_name",
            "producer",
            "producer_name",
            "client_name",
            "event_date",
            "location",
            "agreed_amount",
            "received_amount",
            "expense_amount",
            "net_profit",
            "payment_status",
            "admin_percentage",
            "artist_percentage",
            "producer_percentage",
            "created_at",
        ]

    def get_net_profit(self, service: Service) -> str:
        return str(service.received_amount - service.expense_amount)

    def get_payment_status(self, service: Service) -> str:
        """Buyurtmachi tomonidan to'lov holati."""
        if service.received_amount >= service.agreed_amount:
            return "PAID"
        if service.received_amount > 0:
            return "PARTIAL"
        return "CANCELLED" if service.status == ServiceStatus.CANCELLED else "PENDING"

    def to_representation(self, service: Service) -> dict:
        data = super().to_representation(service)
        for name in self.HIDDEN.get(self.context["request"].user.role, ()):
            data.pop(name)
        return data


class ServiceDetailSerializer(ServiceSerializer):
    attachments = AttachmentSerializer(many=True, read_only=True)
    transitions = serializers.SerializerMethodField()

    class Meta(ServiceSerializer.Meta):
        fields = [
            *ServiceSerializer.Meta.fields,
            "client_phone",
            "notes",
            "cancel_reason",
            "attachments",
            "transitions",
        ]

    def get_transitions(self, service: Service) -> list[str]:
        return available_transitions(service) if self.context["request"].user.is_admin else []


class ServiceWriteSerializer(serializers.ModelSerializer):
    artist = serializers.PrimaryKeyRelatedField(queryset=Artist.objects.select_related("user"))
    producer = serializers.PrimaryKeyRelatedField(
        queryset=Producer.objects.select_related("user"), required=False, allow_null=True
    )
    agreed_amount = MoneyIn(min_value=1)
    admin_percentage = PercentIn(required=False, allow_null=True)
    artist_percentage = PercentIn(required=False, allow_null=True)
    producer_percentage = PercentIn(required=False, allow_null=True)

    class Meta:
        model = Service
        fields = [
            "title",
            "service_type",
            "artist",
            "producer",
            "client_name",
            "client_phone",
            "location",
            "event_date",
            "agreed_amount",
            "notes",
            "admin_percentage",
            "artist_percentage",
            "producer_percentage",
        ]


class ServiceCreateSerializer(ServiceWriteSerializer):
    confirm = serializers.BooleanField(default=False)

    class Meta(ServiceWriteSerializer.Meta):
        fields = [*ServiceWriteSerializer.Meta.fields, "confirm"]


class TransitionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["confirm", "start", "complete", "submit_settlement", "reopen", "cancel"]
    )
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300, default="")
