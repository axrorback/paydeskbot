from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "kind", "text", "service", "expense", "created_at", "read_at", "delivery_status"]


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    filterset_fields = {"read_at": ["isnull"]}

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        return Notification.objects.filter(user=self.request.user)


class NotificationReadView(APIView):
    """`ids` berilsa faqat o'shalar, berilmasa hammasi o'qilgan bo'ladi."""

    class Input(serializers.Serializer):
        ids = serializers.ListField(child=serializers.IntegerField(), required=False, max_length=200)

    def post(self, request: Request) -> Response:
        data = self.Input(data=request.data)
        data.is_valid(raise_exception=True)
        unread = Notification.objects.filter(user=request.user, read_at__isnull=True)
        if "ids" in data.validated_data:
            unread = unread.filter(pk__in=data.validated_data["ids"])
        return Response({"updated": unread.update(read_at=timezone.now())})


class UnreadCountView(APIView):
    def get(self, request: Request) -> Response:
        unread = Notification.objects.filter(user=request.user, read_at__isnull=True).count()
        return Response({"unread": unread})
