from django.db.models import Count, QuerySet
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.capabilities import Capability
from apps.accounts.service import UserService
from apps.core.guards import ensure_can
from apps.core.permissions import IsAdmin
from apps.finance.balances import with_producer_balance
from apps.producers.models import Producer
from apps.producers.serializers import ProducerSerializer, ProducerWriteSerializer
from apps.producers.service import ProducerService


class ProducerFilter(filters.FilterSet):
    search = filters.CharFilter(field_name="user__full_name", lookup_expr="icontains")
    is_active = filters.BooleanFilter(field_name="user__is_active")


class ProducerViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProducerSerializer
    permission_classes = [IsAdmin]
    filterset_class = ProducerFilter
    queryset = Producer.objects.none()

    def get_queryset(self) -> QuerySet[Producer]:
        queryset = Producer.objects.select_related("user").annotate(artist_count=Count("artists"))
        return with_producer_balance(queryset, self.request.user).order_by("user__full_name", "id")

    def create(self, request: Request) -> Response:
        data = ProducerWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        producer = ProducerService.create(request.user, **data.validated_data)
        return self._detail(producer.pk, status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str | None = None) -> Response:
        producer = self.get_object()
        data = ProducerWriteSerializer(producer.user, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        ProducerService.update(request.user, producer, **data.validated_data)
        return self._detail(producer.pk)

    @action(detail=True, methods=["post"])
    def invite(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.PEOPLE_MANAGE)
        return Response({"url": UserService.create_invite(request.user, self.get_object().user)})

    def _detail(self, pk: int, code: int = status.HTTP_200_OK) -> Response:
        return Response(self.get_serializer(self.get_queryset().get(pk=pk)).data, status=code)
