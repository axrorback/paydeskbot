"""Qisqa muddatli yuklab olish havolalari.

Telegram ichidagi brauzer Authorization sarlavhasi bilan fayl saqlay olmaydi, shuning uchun ilova
avval havola oladi. Havola 2 daqiqa yashaydi va ochilganda foydalanuvchi ruxsati qayta tekshiriladi.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from django.core import signing
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers

from apps.accounts.capabilities import Capability
from apps.accounts.models import User
from apps.artists.models import Artist
from apps.artists.selectors import visible_artists
from apps.core.exceptions import AccessDenied
from apps.core.guards import ensure_can
from apps.core.uploads import file_response
from apps.expenses.selectors import visible_expenses
from apps.reports.exports import render_pdf, render_xlsx
from apps.reports.service import ReportFilter, ReportService
from apps.services.selectors import visible_services

if TYPE_CHECKING:
    from django.db.models import QuerySet

SALT = "paydesk.download"
MAX_AGE = 120
FORMATS = {
    "xlsx": (render_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "pdf": (render_pdf, "application/pdf"),
}
Producer = Callable[[], HttpResponse | FileResponse]


class ReportQuery(serializers.Serializer):
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    artist = serializers.PrimaryKeyRelatedField(queryset=Artist.objects.none(), required=False)
    granularity = serializers.ChoiceField(choices=["day", "week", "month", "year"], default="month")

    def __init__(self, *args, artists: "QuerySet[Artist]", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fields["artist"].queryset = artists

    def to_filter(self) -> ReportFilter:
        data = self.validated_data
        artist = data.get("artist")
        return ReportFilter(data["date_from"], data["date_to"], artist.pk if artist else None, data["granularity"])


class ExportQuery(ReportQuery):
    file_format = serializers.ChoiceField(choices=list(FORMATS))


class _ReceiptParams(serializers.Serializer):
    expense = serializers.IntegerField()


class _AttachmentParams(serializers.Serializer):
    service = serializers.IntegerField()
    file = serializers.IntegerField()


def prepare_report(user: User, params: dict[str, Any]) -> Producer:
    ensure_can(user, Capability.REPORTS_VIEW)
    ensure_can(user, Capability.REPORTS_EXPORT)
    query = ExportQuery(data=params, artists=visible_artists(user))
    query.is_valid(raise_exception=True)
    filters, data = query.to_filter(), query.validated_data

    def produce() -> HttpResponse:
        render, content_type = FORMATS[data["file_format"]]
        subtitle = data["artist"].user.full_name if "artist" in data else "barcha san'atkorlar"
        content = render(ReportService(user).build(filters), subtitle)
        response = HttpResponse(content, content_type=content_type)
        name = f"paydesk-{filters.date_from}-{filters.date_to}.{data['file_format']}"
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        response["Cache-Control"] = "no-store"
        return response

    return produce


def _prepare_receipt(user: User, params: dict[str, Any]) -> Producer:
    data = _ReceiptParams(data=params)
    data.is_valid(raise_exception=True)
    expense = get_object_or_404(visible_expenses(user), pk=data.validated_data["expense"])
    return lambda: file_response(expense.receipt)


def _prepare_attachment(user: User, params: dict[str, Any]) -> Producer:
    data = _AttachmentParams(data=params)
    data.is_valid(raise_exception=True)
    service = get_object_or_404(visible_services(user), pk=data.validated_data["service"])
    attachment = get_object_or_404(service.attachments, pk=data.validated_data["file"])
    return lambda: file_response(attachment.file, attachment.name)


KINDS: dict[str, Callable[[User, dict[str, Any]], Producer]] = {
    "report": prepare_report,
    "receipt": _prepare_receipt,
    "attachment": _prepare_attachment,
}


def issue_token(user: User, kind: str, params: dict[str, Any]) -> str:
    KINDS[kind](user, params)
    return signing.dumps({"user": user.pk, "kind": kind, "params": params}, salt=SALT, compress=True)


def redeem_token(token: str) -> HttpResponse | FileResponse:
    try:
        payload = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature as exc:
        raise AccessDenied("Havola eskirgan. Faylni ilovadan qayta yuklang") from exc
    user = User.objects.filter(pk=payload["user"], is_active=True).first()
    if user is None:
        raise Http404
    return KINDS[payload["kind"]](user, payload["params"])()
