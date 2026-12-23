from rest_framework import serializers

from apps.accounts.capabilities import Capability
from apps.accounts.models import User


class TelegramLoginSerializer(serializers.Serializer):
    init_data = serializers.CharField(max_length=8192)


class WebLoginSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=128)


class CodeSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "6 xonali kodni kiriting"})


class MeSerializer(serializers.ModelSerializer):
    capabilities = serializers.SerializerMethodField()
    two_factor_enabled = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "role",
            "phone",
            "telegram_id",
            "telegram_username",
            "telegram_notifications",
            "capabilities",
            "two_factor_enabled",
        ]
        read_only_fields = ["id", "role", "telegram_id", "telegram_username", "full_name"]

    def get_capabilities(self, user: User) -> list[str]:
        return sorted(user.capabilities)

    def get_two_factor_enabled(self, user: User) -> bool:
        return user.totp_confirmed_at is not None


class UserSerializer(serializers.ModelSerializer):
    capabilities = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "full_name",
            "role",
            "phone",
            "telegram_id",
            "telegram_username",
            "is_active",
            "capabilities",
            "created_at",
        ]

    def get_capabilities(self, user: User) -> list[str]:
        return sorted(user.capabilities)


class ContactSerializer(serializers.ModelSerializer):
    """San'atkor, produser va administrator uchun umumiy kiritish maydonlari."""

    class Meta:
        model = User
        fields = ["full_name", "phone", "telegram_id", "is_active"]
        extra_kwargs = {"telegram_id": {"validators": [], "min_value": 1}}

    def validate_full_name(self, value: str) -> str:
        return " ".join(value.split())


class UserWriteSerializer(ContactSerializer):
    capabilities = serializers.ListField(child=serializers.ChoiceField(choices=Capability.choices), required=False)

    class Meta(ContactSerializer.Meta):
        fields = [*ContactSerializer.Meta.fields, "capabilities"]
