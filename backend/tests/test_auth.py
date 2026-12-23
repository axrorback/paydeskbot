import pyotp
import pytest
from rest_framework.test import APIClient

from apps.accounts.models import AuthSession, User
from apps.accounts.service import UserService
from apps.core.exceptions import AccessDenied, Conflict, InvalidState

pytestmark = pytest.mark.django_db


def login(data: str):
    return APIClient().post("/api/v1/auth/telegram/", {"init_data": data}, format="json")


def bearer(token: str) -> APIClient:
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


def test_artist_logs_in_with_valid_init_data(artist, init_data):
    response = login(init_data(artist.user.telegram_id))
    assert response.status_code == 200
    assert response.data["second_factor"] == "none"
    me = bearer(response.data["token"]).get("/api/v1/me/")
    assert me.data["role"] == "ARTIST"


def test_token_is_stored_only_as_hash(artist, init_data):
    token = login(init_data(artist.user.telegram_id)).data["token"]
    assert AuthSession.objects.get().token_hash != token


@pytest.mark.parametrize("case", ["wrong_token", "expired", "future", "tampered", "duplicate", "garbage", "empty"])
def test_forged_init_data_is_rejected(artist, init_data, case):
    telegram_id = artist.user.telegram_id
    data = {
        "wrong_token": lambda: init_data(telegram_id, token="1:other"),
        "expired": lambda: init_data(telegram_id, age=3601),
        "future": lambda: init_data(telegram_id, age=-600),
        "tampered": lambda: init_data(999_999).replace("999999", str(telegram_id)),
        "duplicate": lambda: init_data(telegram_id) + "&query_id=x",
        "garbage": lambda: "hello",
        "empty": lambda: "hash=",
    }[case]()
    assert login(data).status_code == 403
    assert not AuthSession.objects.exists()


def test_unknown_and_inactive_users_cannot_log_in(artist, init_data):
    assert login(init_data(555)).status_code == 403
    User.objects.filter(pk=artist.user_id).update(is_active=False)
    assert login(init_data(artist.user.telegram_id)).status_code == 403


def test_deactivation_kills_open_sessions(admin, artist, client_for):
    client = client_for(artist.user)
    assert client.get("/api/v1/me/").status_code == 200
    UserService.update(admin, artist.user, is_active=False)
    assert client.get("/api/v1/me/").status_code == 401


def test_admin_must_pass_second_factor(admin, init_data):
    issued = login(init_data(admin.telegram_id)).data
    client = bearer(issued["token"])
    assert issued["second_factor"] == "setup"
    assert client.get("/api/v1/dashboard/").status_code == 403

    secret = client.post("/api/v1/auth/2fa/setup/").data["secret"]
    admin.refresh_from_db()
    assert secret not in admin.totp_secret
    code = pyotp.TOTP(secret).now()
    assert client.post("/api/v1/auth/2fa/verify/", {"code": code}, format="json").status_code == 200
    assert client.get("/api/v1/dashboard/").status_code == 200

    # Yangi sessiya yana kod so'raydi, ishlatilgan kod esa ikkinchi marta o'tmaydi.
    second = login(init_data(admin.telegram_id)).data
    assert second["second_factor"] == "verify"
    replay = bearer(second["token"]).post("/api/v1/auth/2fa/verify/", {"code": code}, format="json")
    assert replay.status_code == 400
    assert bearer(second["token"]).post("/api/v1/auth/2fa/setup/").status_code == 409


def test_second_factor_locks_after_failures(admin, init_data):
    client = bearer(login(init_data(admin.telegram_id)).data["token"])
    secret = client.post("/api/v1/auth/2fa/setup/").data["secret"]
    good = pyotp.TOTP(secret).now()
    bad = "000000" if good != "000000" else "111111"
    for _ in range(5):
        assert client.post("/api/v1/auth/2fa/verify/", {"code": bad}, format="json").status_code == 400
    assert client.post("/api/v1/auth/2fa/verify/", {"code": good}, format="json").status_code == 403


def test_login_is_rate_limited():
    codes = [login("bad").status_code for _ in range(12)]
    assert codes[0] == 403
    assert codes[-1] == 429


def test_web_login_link_works_once(artist):
    token = UserService.web_login_url(artist.user).split("#token=")[1]
    client = APIClient()
    assert client.post("/api/v1/auth/web/", {"token": token}, format="json").status_code == 200
    assert client.post("/api/v1/auth/web/", {"token": token}, format="json").status_code == 403


def test_invite_links_telegram_account_once(admin, make_artist):
    artist = make_artist("Yangi")
    User.objects.filter(pk=artist.user_id).update(telegram_id=None)
    artist.user.refresh_from_db()
    token = UserService.create_invite(admin, artist.user).split("inv_")[1]
    with pytest.raises(Conflict):
        UserService.accept_invite(token, admin.telegram_id, "")
    assert UserService.accept_invite(token, 777, "yangi").pk == artist.user_id
    with pytest.raises(AccessDenied):
        UserService.accept_invite(token, 778, "boshqa")


def test_limited_admin_cannot_escalate(admin):
    limited = UserService.create_admin(admin, full_name="Yordamchi", capabilities=["USERS_MANAGE", "REPORTS_VIEW"])
    with pytest.raises(AccessDenied):
        UserService.create_admin(limited, full_name="Yangi bosh")
    with pytest.raises(AccessDenied):
        UserService.update(limited, limited, capabilities=["PAYOUTS_RECORD"])
    with pytest.raises(AccessDenied):
        UserService.update(limited, admin, is_active=False)


def test_last_manager_cannot_be_removed(admin):
    other = UserService.create_admin(admin, full_name="Ikkinchi")
    UserService.update(other, admin, is_active=False)
    admin.refresh_from_db()
    admin.is_active = True  # O'chirilgan administrator eski obyekt bilan urinib ko'radi.
    with pytest.raises(InvalidState):
        UserService.update(admin, other, is_active=False)


def test_logout_revokes_session(artist, client_for):
    client = client_for(artist.user)
    assert client.delete("/api/v1/auth/session/").status_code == 204
    assert client.get("/api/v1/me/").status_code == 401
