from django.db.models import Q, QuerySet
from django.http import FileResponse
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.capabilities import Capability
from apps.core.api import idempotency_key
from apps.core.fields import ReasonSerializer
from apps.core.guards import ensure_can
from apps.core.uploads import file_response
from apps.expenses.models import Expense, ExpenseStatus
from apps.expenses.serializers import ExpenseInput, ExpenseSerializer
from apps.expenses.service import ExpenseService
from apps.services.selectors import service_scope, visible_services


class ExpenseFilter(filters.FilterSet):
    status = filters.MultipleChoiceFilter(choices=ExpenseStatus.choices)
    date_from = filters.DateFilter(field_name="spent_on", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="spent_on", lookup_expr="lte")
    artist = filters.NumberFilter(field_name="service__artist")
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = Expense
        fields = ["service", "category"]

    def filter_search(self, queryset: QuerySet, name: str, value: str) -> QuerySet:
        return queryset.filter(Q(title__icontains=value) | Q(service__title__icontains=value))


class ExpenseViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ExpenseSerializer
    filterset_class = ExpenseFilter
    queryset = Expense.objects.none()

    def get_queryset(self) -> QuerySet[Expense]:
        queryset = Expense.objects.filter(service_scope(self.request.user, "service__"))
        if self.request.user.is_artist:
            # San'atkorga faqat hisob-kitobga ta'sir qiladigan xarajatlar ko'rinadi.
            queryset = queryset.filter(status=ExpenseStatus.APPROVED)
        return queryset.select_related("service__artist__user", "submitted_by", "reviewed_by")

    def create(self, request: Request) -> Response:
        ensure_can(request.user, Capability.EXPENSES_SUBMIT)
        data = ExpenseInput(data=request.data, services=visible_services(request.user))
        data.is_valid(raise_exception=True)
        expense = ExpenseService.submit(
            request.user, idempotency_key=idempotency_key(request), **data.validated_data
        )
        return Response(ExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str | None = None) -> Response:
        return Response(ExpenseSerializer(ExpenseService.approve(request.user, self.get_object())).data)

    @action(detail=True, methods=["post"])
    def reject(self, request: Request, pk: str | None = None) -> Response:
        expense = ExpenseService.reject(request.user, self.get_object(), self._reason(request))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        expense = ExpenseService.cancel(request.user, self.get_object(), self._reason(request))
        return Response(ExpenseSerializer(expense).data)

    @action(detail=True, methods=["get"])
    def receipt(self, request: Request, pk: str | None = None) -> FileResponse:
        return file_response(self.get_object().receipt)

    @staticmethod
    def _reason(request: Request) -> str:
        data = ReasonSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return data.validated_data["reason"]
