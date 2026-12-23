from django_filters import rest_framework as filters
from rest_framework import generics, serializers

from apps.accounts.capabilities import Capability
from apps.audit.models import AuditLog
from apps.core.permissions import requires


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.full_name", default="Tizim")

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "user",
            "user_name",
            "action",
            "object_type",
            "object_id",
            "old_values",
            "new_values",
            "ip_address",
            "channel",
            "created_at",
        ]


class AuditLogFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    action = filters.CharFilter(lookup_expr="startswith")

    class Meta:
        model = AuditLog
        fields = ["user", "object_type", "object_id"]


class AuditLogListView(generics.ListAPIView):
    """Faqat o'qish. Yozuvni o'zgartiradigan endpoint yo'q."""

    queryset = AuditLog.objects.select_related("user")
    serializer_class = AuditLogSerializer
    permission_classes = [requires(Capability.AUDIT_VIEW)]
    filterset_class = AuditLogFilter
