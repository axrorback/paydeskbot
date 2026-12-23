import io
from datetime import date
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.accounts.service import UserService
from apps.audit.models import AuditLog
from apps.core.renderers import ExactJSONRenderer
from apps.services.service import ServiceWorkflow
from tests.conftest import new_key

pytestmark = pytest.mark.django_db
D = Decimal
API = "/api/v1"


def post(client, path, data=None, key=None):
    return client.post(f"{API}{path}", data or {}, format="json", HTTP_IDEMPOTENCY_KEY=key or new_key())


@pytest.fixture
def outsiders(make_artist, make_producer):
    other_producer = make_producer("Begona Produser")
    return make_artist("Begona San'atkor", producer=other_producer).user, other_producer.user


def test_whole_workflow_over_http(admin, artist, producer, client_for):
    client = client_for(admin)
    body = {
        "title": "To'y",
        "service_type": "WEDDING",
        "artist": artist.pk,
        "producer": producer.pk,
        "client_name": "Ali",
        "event_date": "2026-12-25",
        "agreed_amount": "10000000",
        "confirm": True,
    }
    created = post(client, "/services/", body)
    assert created.status_code == 201, created.data
    path = f"/services/{created.data['id']}"
    income = {"amount": "10000000", "method": "CASH", "paid_on": "2026-01-10"}
    assert post(client, f"{path}/income/", income).status_code == 201

    submitted = post(
        client_for(producer.user),
        "/expenses/",
        {
            "service": created.data["id"],
            "title": "Yo'l",
            "category": "TRANSPORT",
            "amount": "2000000",
            "spent_on": "2026-01-10",
        },
    )
    assert submitted.data["status"] == "PENDING"
    assert post(client, f"/expenses/{submitted.data['id']}/approve/").data["status"] == "APPROVED"

    for action in ("complete", "submit_settlement"):
        assert post(client, f"{path}/transition/", {"action": action}).status_code == 200
    preview = client.get(f"{API}{path}/settlement/").data["preview"]
    assert preview["artist_share"] == D("4320000")
    approved = post(client, f"{path}/settlement/approve/", {"fingerprint": preview["fingerprint"]})
    assert approved.status_code == 201

    share = next(s for s in approved.data["shares"] if s["recipient_type"] == "ARTIST")
    paid = post(client, f"/shares/{share['id']}/payouts/", {**income, "amount": "2000000"})
    assert paid.status_code == 201
    mine = client_for(artist.user).get(f"{API}/shares/").data["results"]
    assert [s["remaining"] for s in mine] == ["2320000.00"]


def test_anonymous_requests_are_rejected():
    for path in ("/services/", "/dashboard/", "/shares/", "/transactions/", "/users/", "/reports/"):
        assert APIClient().get(f"{API}{path}").status_code == 401


def test_outsiders_see_nothing(settled, service, outsiders, client_for):
    for user in outsiders:
        client = client_for(user)
        for path in ("/services/", "/expenses/", "/shares/", "/transactions/", "/payments/"):
            assert client.get(f"{API}{path}").data["count"] == 0, path
        for path in (
            f"/services/{service.pk}/",
            f"/services/{service.pk}/settlement/",
            f"/artists/{service.artist_id}/",
        ):
            assert client.get(f"{API}{path}").status_code == 404, path
        assert client.get(f"{API}/dashboard/").data["totals"]["gross_income"] == 0


def test_roles_see_only_their_share(settled, service, artist, producer, pay, client_for):
    for share in settled.shares.all():
        pay(share, "1000000")
    for user, own in ((artist.user, "ARTIST"), (producer.user, "PRODUCER")):
        client = client_for(user)
        detail = client.get(f"{API}/services/{service.pk}/").data
        assert "admin_percentage" not in detail
        settlement = client.get(f"{API}/services/{service.pk}/settlement/").data["settlement"]
        assert "admin_commission" not in settlement
        assert [s["recipient_type"] for s in settlement["shares"]] == [own]
        types = {t["type"] for t in client.get(f"{API}/transactions/?page_size=100").data["results"]}
        assert types == {"INCOME", "EXPENSE", f"{own}_PAYOUT"}
        assert "admin_commission" not in client.get(f"{API}/dashboard/").data["totals"]
        report = client.get(f"{API}/reports/?date_from=2026-01-01&date_to=2026-12-31").data
        assert "by_producer" not in report
        assert "admin_commission" not in report["summary"]
        assert {row["recipient_type"] for row in report["unpaid"]} == {own}


def test_drafts_are_hidden_from_parties(make_service, artist, client_for, admin):
    draft = make_service(confirm=False)
    client = client_for(artist.user)
    assert client.get(f"{API}/services/{draft.pk}/").status_code == 404
    ServiceWorkflow.transition(admin, draft, "confirm")
    assert client.get(f"{API}/services/{draft.pk}/").status_code == 200


def test_non_admins_cannot_write(settled, service, artist, producer, client_for):
    share = settled.shares.get(recipient_type="ARTIST")
    income = {"amount": "1000", "method": "CASH", "paid_on": "2026-01-10"}
    for user in (artist.user, producer.user):
        client = client_for(user)
        own_share = settled.shares.get(recipient=user)
        for path, body in [
            ("/services/", {}),
            (f"/services/{service.pk}/income/", income),
            (f"/services/{service.pk}/transition/", {"action": "complete"}),
            (f"/services/{service.pk}/settlement/reverse/", {"reason": "sabab"}),
            (f"/shares/{own_share.pk}/payouts/", income),
            ("/artists/", {"full_name": "X"}),
            ("/producers/", {"full_name": "X"}),
            ("/users/", {"full_name": "X"}),
        ]:
            assert post(client, path, body).status_code == 403, path
        for path in ("/users/", "/audit-logs/", "/producers/", "/settings/finance/"):
            assert client.get(f"{API}{path}").status_code == 403, path
        assert client.patch(f"{API}/artists/{artist.pk}/", {"default_percentage": "99"}).status_code == 403
    share.refresh_from_db()
    assert share.paid_amount == 0


def test_revoked_capability_is_enforced(admin, service, client_for):
    limited = UserService.create_admin(admin, full_name="Kassir", telegram_id=42, capabilities=["INCOME_RECORD"])
    client = client_for(limited)
    income = {"amount": "1000", "method": "CASH", "paid_on": "2026-01-10"}
    assert post(client, f"/services/{service.pk}/income/", income).status_code == 201
    assert post(client, f"/services/{service.pk}/transition/", {"action": "complete"}).status_code == 403
    assert client.get(f"{API}/reports/?date_from=2026-01-01&date_to=2026-01-02").status_code == 403


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"agreed_amount": "0"}, "agreed_amount"),
        ({"agreed_amount": "abc"}, "agreed_amount"),
        ({"artist_percentage": "60", "producer_percentage": "50"}, "artist_percentage"),
        ({"artist_percentage": "101"}, "artist_percentage"),
        ({"client_phone": "abc"}, "client_phone"),
        ({"event_date": "2026-13-01"}, "event_date"),
        ({"artist": 999999}, "artist"),
        ({"title": ""}, "title"),
    ],
)
def test_validation_errors_name_the_field(admin, artist, producer, client_for, override, field):
    body = {
        "title": "To'y",
        "service_type": "WEDDING",
        "artist": artist.pk,
        "producer": producer.pk,
        "client_name": "Ali",
        "event_date": "2026-12-25",
        "agreed_amount": "10000000",
    } | override
    response = post(client_for(admin), "/services/", body)
    assert response.status_code == 400
    assert field in response.data["fields"]
    assert response.data["message"]


def test_money_requests_require_idempotency_key(admin, service, client_for):
    body = {"amount": "1000", "method": "CASH", "paid_on": "2026-01-10"}
    response = client_for(admin).post(f"{API}/services/{service.pk}/income/", body, format="json")
    assert response.status_code == 400


def test_audit_log_records_actor_ip_and_changes(admin, client_for, settings):
    settings.TRUSTED_PROXY_COUNT = 1
    client = client_for(admin)
    response = client.put(
        f"{API}/settings/finance/",
        {"admin_percentage": "12", "artist_percentage": "60"},
        format="json",
        HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.7",
    )
    assert response.status_code == 200
    entry = AuditLog.objects.get(action="settings.updated")
    assert entry.user == admin
    assert entry.ip_address == "203.0.113.7"
    assert entry.new_values == {"admin_percentage": "12.00"} or entry.new_values == {"admin_percentage": "12"}
    assert client.delete(f"{API}/audit-logs/").status_code == 405


def test_attachment_access_follows_service(admin, service, artist, outsiders, client_for):
    upload = io.BytesIO(b"%PDF-1.4 shartnoma")
    upload.name = "shartnoma.pdf"
    created = client_for(admin).post(f"{API}/services/{service.pk}/attachments/", {"file": upload})
    assert created.status_code == 201
    path = f"{API}/services/{service.pk}/attachments/{created.data['attachments'][0]['id']}/"
    allowed = client_for(artist.user).get(path)
    assert b"".join(allowed.streaming_content).startswith(b"%PDF")
    assert "attachment" in allowed["Content-Disposition"]
    assert client_for(outsiders[0]).get(path).status_code == 404


def test_dashboard_numbers(admin, settled, client_for):
    data = client_for(admin).get(f"{API}/dashboard/").data
    totals = data["totals"]
    assert (totals["gross_income"], totals["net_profit"]) == (D("10000000"), D("8000000"))
    assert (totals["admin_commission"], totals["outstanding"]) == (D("800000"), D("7200000"))
    assert len(data["monthly"]) == 12
    assert data["top_artists"][0]["income"] == D("10000000")


def test_report_periods_are_continuous(admin, service, add_income, client_for):
    add_income(service, "1000", paid_on=date(2026, 1, 31))
    add_income(service, "2000", paid_on=date(2026, 3, 1))
    client = client_for(admin)
    base = f"{API}/reports/?date_from=2026-01-10&date_to=2026-04-02"
    monthly = client.get(f"{base}&granularity=month").data["series"]
    assert [row["income"] for row in monthly] == [D("1000"), D("0"), D("2000"), D("0")]
    for granularity in ("day", "week", "year"):
        series = client.get(f"{base}&granularity={granularity}").data["series"]
        assert sum(row["income"] for row in series) == D("3000"), granularity


def test_report_filters(admin, settled, outsiders, client_for):
    client = client_for(admin)
    base = f"{API}/reports/?date_from=2026-01-01&date_to=2026-12-31"
    other = outsiders[0].artist.pk
    assert client.get(f"{base}&artist={other}").data["summary"]["gross_income"] == 0
    assert client.get(f"{API}/reports/?date_from=2026-02-01&date_to=2026-01-01").status_code == 400
    # San'atkor boshqa san'atkor bo'yicha filtr bera olmaydi.
    assert client_for(settled.service.artist.user).get(f"{base}&artist={other}").status_code == 400


def test_exports(admin, make_service, make_artist, add_income, client_for):
    evil = make_artist("=HYPERLINK(1)")
    add_income(make_service(artist=evil, title="Тўй & <b>"), "5000000")
    client = client_for(admin)
    base = f"{API}/reports/export/?date_from=2026-01-01&date_to=2026-12-31&file_format="
    book = load_workbook(io.BytesIO(client.get(base + "xlsx").content))
    cell = book["Sanʻatkorlar"]["A5"]
    assert (cell.value, cell.data_type) == ("=HYPERLINK(1)", "s")
    assert book["Umumiy"]["B5"].value == 5000000
    assert client.get(base + "pdf").content.startswith(b"%PDF")
    assert client.get(base + "exe").status_code == 400


def test_health_endpoints(db):
    assert APIClient().get("/health/live/").status_code == 200
    ready = APIClient().get("/health/ready/")
    assert ready.data["checks"] == {"database": True, "cache": True}


def test_download_links_recheck_access(admin, settled, service, artist, outsiders, client_for, monkeypatch):
    client = client_for(artist.user)
    params = {"date_from": "2026-01-01", "date_to": "2026-12-31", "file_format": "pdf"}
    issued = post(client, "/downloads/", {"kind": "report", "params": params})
    path = issued.data["path"]
    assert APIClient().get(path).content.startswith(b"%PDF")
    assert APIClient().get(path[:-3] + "xx/").status_code == 403

    foreign = {"kind": "attachment", "params": {"service": service.pk, "file": 1}}
    assert post(client_for(outsiders[0]), "/downloads/", foreign).status_code == 404

    UserService.update(admin, artist.user, is_active=False)
    assert APIClient().get(path).status_code == 404

    monkeypatch.setattr("apps.reports.downloads.MAX_AGE", -1)
    assert APIClient().get(path).status_code == 403


def test_agreement_preview(admin, artist, producer, client_for):
    data = client_for(admin).get(f"{API}/agreements/?artist={artist.pk}&producer={producer.pk}").json()
    assert all(isinstance(value, str) for value in data.values())
    assert (D(data["artist_percentage"]), D(data["producer_percentage"])) == (D("60"), D("40"))


def test_money_never_becomes_a_json_float():
    body = ExactJSONRenderer().render({"net": D("9999999999999999.99"), "rows": [{"share": D("0.10")}]})
    assert body == b'{"net":"9999999999999999.99","rows":[{"share":"0.10"}]}'


def test_errors_are_in_uzbek(admin, client_for):
    client = client_for(admin)
    assert client.get(f"{API}/services/999999/").json()["message"] == "Topilmadi"
    fields = post(client, "/artists/", {"full_name": ""}).json()["fields"]
    assert fields["full_name"] == ["Bu maydonni to'ldiring"]
