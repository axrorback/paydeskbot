from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.capabilities import Capability
from apps.artists.models import Artist
from apps.core.permissions import IsAdmin, requires
from apps.finance.models import FinanceSettings
from apps.finance.service import AgreementService, FinanceSettingsService
from apps.producers.models import Producer


class FinanceSettingsSerializer(serializers.ModelSerializer):
    producer_percentage = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)

    class Meta:
        model = FinanceSettings
        fields = ["admin_percentage", "artist_percentage", "producer_percentage", "updated_at"]
        read_only_fields = ["updated_at"]
        extra_kwargs = {"admin_percentage": {"required": True}, "artist_percentage": {"required": True}}


class FinanceSettingsView(APIView):
    def get_permissions(self):
        return [IsAdmin()] if self.request.method == "GET" else [requires(Capability.SETTINGS_MANAGE)()]

    def get(self, request: Request) -> Response:
        return Response(FinanceSettingsSerializer(FinanceSettingsService.get()).data)

    def put(self, request: Request) -> Response:
        data = FinanceSettingsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        config = FinanceSettingsService.update(
            request.user,
            admin_percentage=data.validated_data["admin_percentage"],
            artist_percentage=data.validated_data["artist_percentage"],
        )
        return Response(FinanceSettingsSerializer(config).data)


class AgreementView(APIView):
    """Tanlangan san'atkor va produser uchun amal qiladigan standart kelishuv."""

    permission_classes = [IsAdmin]

    class Query(serializers.Serializer):
        artist = serializers.PrimaryKeyRelatedField(queryset=Artist.objects.all())
        producer = serializers.PrimaryKeyRelatedField(queryset=Producer.objects.all(), required=False)

    def get(self, request: Request) -> Response:
        query = self.Query(data=request.query_params)
        query.is_valid(raise_exception=True)
        terms = AgreementService.resolve(query.validated_data["artist"], query.validated_data.get("producer"))
        return Response(
            {
                "admin_percentage": terms.admin_percentage,
                "artist_percentage": terms.artist_percentage,
                "producer_percentage": terms.producer_percentage,
            }
        )
