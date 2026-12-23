from datetime import datetime

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.postgres.fields import ArrayField
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.accounts.capabilities import ROLE_CAPABILITIES, Capability, Role
from apps.core.models import TimestampedModel

phone_validator = RegexValidator(r"^\+?\d{9,15}$", "Telefon raqami +998901234567 ko'rinishida bo'lsin")


class User(AbstractBaseUser, TimestampedModel):
    """Platforma foydalanuvchisi. Parol yo'q: kirish faqat Telegram orqali."""

    password = None
    last_login = None

    full_name = models.CharField("ism familiya", max_length=150)
    role = models.CharField(max_length=10, choices=Role.choices)
    phone = models.CharField("telefon", max_length=16, blank=True, validators=[phone_validator])
    telegram_id = models.BigIntegerField(null=True, blank=True, unique=True)
    telegram_username = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)
    telegram_notifications = models.BooleanField(default=True)
    revoked_capabilities = ArrayField(
        models.CharField(max_length=32, choices=Capability.choices), default=list, blank=True
    )

    totp_secret = models.CharField(max_length=255, blank=True)
    totp_confirmed_at = models.DateTimeField(null=True, blank=True)
    totp_last_step = models.BigIntegerField(default=0)
    totp_failures = models.PositiveSmallIntegerField(default=0)
    totp_locked_until = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "id"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["full_name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(role__in=Role.values), name="user_role_valid"),
            models.CheckConstraint(
                condition=Q(telegram_id__isnull=True) | Q(telegram_id__gt=0),
                name="user_telegram_id_positive",
            ),
        ]

    def __str__(self) -> str:
        return self.full_name

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_producer(self) -> bool:
        return self.role == Role.PRODUCER

    @property
    def is_artist(self) -> bool:
        return self.role == Role.ARTIST

    @property
    def capabilities(self) -> frozenset[str]:
        if not self.is_active:
            return frozenset()
        return ROLE_CAPABILITIES[self.role] - set(self.revoked_capabilities)

    def has_capability(self, capability: str) -> bool:
        return capability in self.capabilities


class AuthSession(models.Model):
    """Web App sessiyasi. Bazada tokenning faqat xeshi saqlanadi."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="auth_sessions")
    token_hash = models.CharField(max_length=64, unique=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)


class OneTimeToken(models.Model):
    class Purpose(models.TextChoices):
        INVITE = "INVITE", "Telegram hisobini bog'lash"
        WEB_LOGIN = "WEB_LOGIN", "Brauzer orqali kirish"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="one_time_tokens")
    purpose = models.CharField(max_length=10, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)

    def is_usable(self, now: datetime | None = None) -> bool:
        return self.used_at is None and self.expires_at > (now or timezone.now())
