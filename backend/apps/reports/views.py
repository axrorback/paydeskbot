from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.capabilities import Capability
from apps.artists.models import Artist
from apps.artists.selectors import visible_artists
from apps.core.permissions import requires
from apps.reports.exports import render_pdf, render_xlsx
from apps.reports.service import ReportFilter, ReportService
from apps.services.serializers import ServiceSerializer
from apps.transactions.serializers import TransactionSerializer

FORMATS = {
    "xlsx": (render_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "pdf": (render_pdf, "application/pdf"),
}


class ReportQuery(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    artist = serializers.PrimaryKeyRelatedField(queryset=Artist.objects.none(), required=False)
    granularity = serializers.ChoiceField(choices=["day", "week", "month", "year"], default="month")

    def __init__(self, *args, artists, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["artist"].queryset = artists


class ExportQuery(ReportQuery):
    file_format = serializers.ChoiceField(choices=list(FORMATS))


def _build(request: Request, query_class: type[ReportQuery]) -> tuple[dict, dict]:
    query = query_class(data=request.query_params, artists=visible_artists(request.user))
    query.is_valid(raise_exception=True)
    data = query.validated_data
    artist = data.get("artist")
    filters = ReportFilter(data["date_from"], data["date_to"], artist.pk if artist else None, data["granularity"])
    return data, ReportService(request.user).build(filters)


class DashboardView(APIView):
    def get(self, request: Request) -> Response:
        data = ReportService(request.user).dashboard()
        context = {"request": request}
        data["recent_services"] = ServiceSerializer(data["recent_services"], many=True, context=context).data
        data["recent_transactions"] = TransactionSerializer(data["recent_transactions"], many=True).data
        return Response(data)


class ReportView(APIView):
    permission_classes = [requires(Capability.REPORTS_VIEW)]

    def get(self, request: Request) -> Response:
        return Response(_build(request, ReportQuery)[1])


class ReportExportView(APIView):
    permission_classes = [requires(Capability.REPORTS_VIEW, Capability.REPORTS_EXPORT)]
    throttle_scope = "export"

    def get(self, request: Request) -> HttpResponse:
        data, report = _build(request, ExportQuery)
        render, content_type = FORMATS[data["file_format"]]
        artist = data.get("artist")
        subtitle = artist.user.full_name if artist else "barcha san'atkorlar"
        response = HttpResponse(render(report, subtitle), content_type=content_type)
        name = f"paydesk-{data['date_from']}-{data['date_to']}.{data['file_format']}"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        response["Cache-Control"] = "no-store"
        return response
