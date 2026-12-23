from django.http import FileResponse, HttpResponse
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.capabilities import Capability
from apps.artists.selectors import visible_artists
from apps.core.permissions import requires
from apps.reports.downloads import KINDS, ReportQuery, issue_token, prepare_report, redeem_token
from apps.reports.service import ReportService
from apps.services.serializers import ServiceSerializer
from apps.transactions.serializers import TransactionSerializer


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
        query = ReportQuery(data=request.query_params, artists=visible_artists(request.user))
        query.is_valid(raise_exception=True)
        return Response(ReportService(request.user).build(query.to_filter()))


class ReportExportView(APIView):
    throttle_scope = "export"

    def get(self, request: Request) -> HttpResponse:
        return prepare_report(request.user, request.query_params.dict())()


class DownloadLinkView(APIView):
    throttle_scope = "export"

    class Input(serializers.Serializer):
        kind = serializers.ChoiceField(choices=list(KINDS))
        params = serializers.DictField()

    def post(self, request: Request) -> Response:
        data = self.Input(data=request.data)
        data.is_valid(raise_exception=True)
        token = issue_token(request.user, data.validated_data["kind"], data.validated_data["params"])
        return Response({"path": f"/api/v1/downloads/{token}/"})


class DownloadView(APIView):
    """Imzolangan havola o'zi ruxsat hisoblanadi, shuning uchun sessiya talab qilinmaydi."""

    authentication_classes: list = []
    permission_classes = [AllowAny]
    schema = None

    def get(self, request: Request, token: str) -> HttpResponse | FileResponse:
        return redeem_token(token)
