"""Kirish, ikkinchi bosqich, takliflar va foydalanuvchilarni boshqarish."""

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.capabilities import ROLE_CAPABILITIES, Capability, Role
from apps.accounts.models import AuthSession, OneTimeToken, User
from apps.accounts.telegram import TelegramIdentity, verify_init_data
from apps.audit.service import AuditService, snapshot
from apps.core.context import get_context
from apps.core.exceptions import AccessDenied, Conflict, InvalidInput, InvalidState

TOTP_PERIOD = 30
TOTP_MAX_FAILURES = 5
TOTP_LOCK = timedelta(minutes=15)
INVITE_TTL = timedelta(days=7)
WEB_LOGIN_TTL = timedelta(minutes=3)
USER_AUDIT_FIELDS = ["full_name", "phone", "telegram_id", "is_active", "role", "revoked_capabilities"]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _cipher() -> Fernet:
    digest = hashlib.sha256(b"paydesk-totp:" + settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


@dataclass(frozen=True)
class IssuedSession:
    token: str
    session: AuthSession
    second_factor: str  # "none" | "setup" | "verify"


class AuthService:
    @classmethod
    def login_with_telegram(cls, init_data: str) -> IssuedSession:
        identity = verify_init_data(init_data)
        user = User.objects.filter(telegram_id=identity.telegram_id, is_active=True).first()
        if user is None:
            raise AccessDenied("Siz ro'yxatdan o'tmagansiz. Administratordan taklif havolasini so'rang")
        cls._remember_username(user, identity)
        return cls._issue(user)

    @classmethod
    @transaction.atomic
    def login_with_web_token(cls, token: str) -> IssuedSession:
        record = OneTimeTokenService.consume(token, OneTimeToken.Purpose.WEB_LOGIN)
        if not record.user.is_active:
            raise AccessDenied("Hisob faol emas")
        return cls._issue(record.user)

    @staticmethod
    def resolve(token: str) -> AuthSession | None:
        return (
            AuthSession.objects.select_related("user")
            .filter(token_hash=_hash(token), expires_at__gt=timezone.now(), user__is_active=True)
            .first()
        )

    @staticmethod
    def logout(session: AuthSession) -> None:
        session.delete()

    @staticmethod
    def second_factor(session: AuthSession) -> str:
        if session.is_verified:
            return "none"
        return "verify" if session.user.totp_confirmed_at else "setup"

    @classmethod
    def _issue(cls, user: User) -> IssuedSession:
        token = secrets.token_urlsafe(32)
        needs_second = user.is_admin and (settings.ADMIN_2FA_REQUIRED or bool(user.totp_confirmed_at))
        session = AuthSession.objects.create(
            user=user,
            token_hash=_hash(token),
            is_verified=not needs_second,
            expires_at=timezone.now() + timedelta(hours=settings.SESSION_TOKEN_TTL_HOURS),
            ip_address=get_context().ip_address,
        )
        AuditService.record(user, "auth.login", user, new={"second_factor_pending": needs_second})
        return IssuedSession(token, session, cls.second_factor(session))

    @staticmethod
    def _remember_username(user: User, identity: TelegramIdentity) -> None:
        if user.telegram_username != identity.username:
            user.telegram_username = identity.username
            user.save(update_fields=["telegram_username", "updated_at"])


class TwoFactorService:
    @staticmethod
    @transaction.atomic
    def begin_setup(session: AuthSession) -> dict[str, str]:
        user = User.objects.select_for_update().get(pk=session.user_id)
        if user.totp_confirmed_at:
            raise InvalidState("Ikki bosqichli tasdiqlash allaqachon yoqilgan")
        secret = pyotp.random_base32()
        user.totp_secret = _cipher().encrypt(secret.encode()).decode()
        user.save(update_fields=["totp_secret", "updated_at"])
        uri = pyotp.TOTP(secret).provisioning_uri(name=user.full_name, issuer_name="PayDeskBot")
        return {"secret": secret, "otpauth_url": uri, "qr": segno.make(uri).svg_data_uri(scale=4)}

    @classmethod
    def verify(cls, session: AuthSession, code: str) -> None:
        """Xato urinishlar hisoblagichi saqlanishi uchun istisno tranzaksiyadan tashqarida ko'tariladi."""
        error = cls._verify(session, code)
        if error:
            raise error

    @classmethod
    @transaction.atomic
    def _verify(cls, session: AuthSession, code: str) -> Exception | None:
        user = User.objects.select_for_update().get(pk=session.user_id)
        now = timezone.now()
        if user.totp_locked_until and user.totp_locked_until > now:
            return AccessDenied("Urinishlar soni oshib ketdi. 15 daqiqadan keyin qayta urinib ko'ring")
        if not user.totp_secret:
            return InvalidState("Avval ikki bosqichli tasdiqlashni sozlang")

        step = cls._matching_step(user, code)
        if step is None:
            user.totp_failures += 1
            if user.totp_failures >= TOTP_MAX_FAILURES:
                user.totp_failures = 0
                user.totp_locked_until = now + TOTP_LOCK
                AuditService.record(user, "auth.2fa_locked", user)
            user.save(update_fields=["totp_failures", "totp_locked_until", "updated_at"])
            return InvalidInput("Kod noto'g'ri yoki eskirgan", field="code")

        if user.totp_confirmed_at is None:
            user.totp_confirmed_at = now
            AuditService.record(user, "auth.2fa_enabled", user)
        user.totp_last_step = step
        user.totp_failures = 0
        user.totp_locked_until = None
        user.save()
        AuthSession.objects.filter(pk=session.pk).update(is_verified=True)
        return None

    @staticmethod
    def _matching_step(user: User, code: str) -> int | None:
        try:
            secret = _cipher().decrypt(user.totp_secret.encode()).decode()
        except InvalidToken:
            return None
        totp = pyotp.TOTP(secret)
        current = int(time.time()) // TOTP_PERIOD
        for step in (current, current - 1, current + 1):
            # Bir marta ishlatilgan kod qayta qabul qilinmaydi.
            if step > user.totp_last_step and secrets.compare_digest(
                totp.generate_otp(step).encode(), code.encode()
            ):
                return step
        return None

    @staticmethod
    @transaction.atomic
    def reset(user: User) -> None:
        user.totp_secret = ""
        user.totp_confirmed_at = None
        user.totp_failures = 0
        user.totp_locked_until = None
        user.save()
        user.auth_sessions.all().delete()
        AuditService.record(None, "auth.2fa_reset", user)


class OneTimeTokenService:
    @staticmethod
    @transaction.atomic
    def issue(user: User, purpose: str, ttl: timedelta) -> str:
        """Yangi token eskisini bekor qiladi."""
        OneTimeToken.objects.filter(user=user, purpose=purpose, used_at__isnull=True).delete()
        token = secrets.token_urlsafe(24)
        OneTimeToken.objects.create(
            user=user, purpose=purpose, token_hash=_hash(token), expires_at=timezone.now() + ttl
        )
        return token

    @staticmethod
    def consume(token: str, purpose: str) -> OneTimeToken:
        record = (
            OneTimeToken.objects.select_for_update(of=("self",))
            .select_related("user")
            .filter(token_hash=_hash(token), purpose=purpose)
            .first()
        )
        if record is None or not record.is_usable():
            raise AccessDenied("Havola eskirgan yoki allaqachon ishlatilgan")
        record.used_at = timezone.now()
        record.save(update_fields=["used_at"])
        return record


class UserService:
    @staticmethod
    def create(actor: User | None, *, role: str, **data: Any) -> User:
        user = User(role=role, **data)
        UserService._save(user)
        AuditService.record(actor, "user.created", user, new=snapshot(user, USER_AUDIT_FIELDS))
        return user

    @classmethod
    @transaction.atomic
    def create_admin(cls, actor: User | None, *, capabilities: list[str] | None = None, **data: Any) -> User:
        revoked = cls._revoked_for(Role.ADMIN, capabilities)
        if actor is not None:
            cls._require_can_grant(actor, ROLE_CAPABILITIES[Role.ADMIN] - set(revoked))
        return cls.create(actor, role=Role.ADMIN, revoked_capabilities=revoked, **data)

    @classmethod
    @transaction.atomic
    def update(cls, actor: User, user: User, *, capabilities: list[str] | None = None, **data: Any) -> User:
        """Administrator boshqa foydalanuvchini tahrirlaydi. Rol o'zgarmaydi."""
        # Barcha administratorlar qulflanadi: parallel so'rovlar oxirgi boshqaruvchini o'chira olmasin.
        locked = {u.pk: u for u in User.objects.select_for_update().filter(role=Role.ADMIN).order_by("pk")}
        user = locked.get(user.pk) or User.objects.select_for_update().get(pk=user.pk)
        old = snapshot(user, USER_AUDIT_FIELDS)
        if user.is_admin and actor.pk != user.pk:
            cls._require_can_grant(actor, ROLE_CAPABILITIES[Role.ADMIN] - set(user.revoked_capabilities))
        if actor.pk == user.pk and (capabilities is not None or data.get("is_active") is False):
            raise AccessDenied("O'zingizning ruxsatlaringizni o'zgartira olmaysiz")

        for name, value in data.items():
            setattr(user, name, value)
        if capabilities is not None:
            user.revoked_capabilities = cls._revoked_for(user.role, capabilities)
            if user.is_admin:
                cls._require_can_grant(actor, user.capabilities)
        cls._save(user)
        if user.is_admin:
            cls._require_manager_left()

        new = snapshot(user, USER_AUDIT_FIELDS)
        if old != new:
            AuditService.record(actor, "user.updated", user, old=old, new=new)
        if not user.is_active or old["telegram_id"] != new["telegram_id"]:
            user.auth_sessions.all().delete()
            user.one_time_tokens.filter(used_at__isnull=True).delete()
        return user

    @staticmethod
    def create_invite(actor: User, user: User) -> str:
        if not user.is_active:
            raise InvalidState("Faol bo'lmagan foydalanuvchini taklif qilib bo'lmaydi")
        if user.telegram_id:
            raise InvalidState("Foydalanuvchining Telegram hisobi allaqachon bog'langan")
        token = OneTimeTokenService.issue(user, OneTimeToken.Purpose.INVITE, INVITE_TTL)
        AuditService.record(actor, "user.invited", user)
        return f"https://t.me/{settings.TELEGRAM_BOT_USERNAME}?start=inv_{token}"

    @classmethod
    @transaction.atomic
    def accept_invite(cls, token: str, telegram_id: int, username: str) -> User:
        if User.objects.filter(telegram_id=telegram_id).exists():
            raise Conflict("Bu Telegram hisobi allaqachon boshqa foydalanuvchiga bog'langan")
        user = OneTimeTokenService.consume(token, OneTimeToken.Purpose.INVITE).user
        if not user.is_active or user.telegram_id:
            raise AccessDenied("Taklif endi amal qilmaydi")
        user.telegram_id = telegram_id
        user.telegram_username = username[:64]
        cls._save(user)
        AuditService.record(user, "user.telegram_linked", user, new={"telegram_id": telegram_id})
        return user

    @staticmethod
    def web_login_url(user: User) -> str:
        token = OneTimeTokenService.issue(user, OneTimeToken.Purpose.WEB_LOGIN, WEB_LOGIN_TTL)
        # Token "#" dan keyin turadi: server loglariga va Referer ga tushmaydi.
        return f"{settings.WEBAPP_URL}/login#token={token}"

    @staticmethod
    def _save(user: User) -> None:
        try:
            with transaction.atomic():
                user.save()
        except IntegrityError as exc:
            if "telegram_id" in str(exc):
                raise Conflict("Bu Telegram ID band", field="telegram_id") from exc
            raise

    @staticmethod
    def _revoked_for(role: str, capabilities: list[str] | None) -> list[str]:
        available = ROLE_CAPABILITIES[role]
        if capabilities is None:
            return []
        unknown = set(capabilities) - available
        if unknown:
            raise InvalidInput("Bu rolga tegishli bo'lmagan ruxsat tanlangan", field="capabilities")
        return sorted(available - set(capabilities))

    @staticmethod
    def _require_can_grant(actor: User, capabilities: frozenset[str] | set[str]) -> None:
        if not set(capabilities) <= actor.capabilities:
            raise AccessDenied("O'zingizda yo'q ruxsatga ega administratorni boshqara olmaysiz")

    @staticmethod
    def _require_manager_left() -> None:
        has_manager = (
            User.objects.filter(role=Role.ADMIN, is_active=True)
            .exclude(revoked_capabilities__contains=[Capability.USERS_MANAGE])
            .exists()
        )
        if not has_manager:
            raise InvalidState("Kamida bitta faol bosh administrator qolishi kerak")
