"""Rol imkoniyatlari. Rol to'plamni belgilaydi, administrator esa undan ayrimlarini o'chira oladi."""

from django.db import models


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Administrator"
    PRODUCER = "PRODUCER", "Produser"
    ARTIST = "ARTIST", "San'atkor"


class Capability(models.TextChoices):
    USERS_MANAGE = "USERS_MANAGE", "Administratorlar va ruxsatlarni boshqarish"
    PEOPLE_MANAGE = "PEOPLE_MANAGE", "San'atkor va produserlarni boshqarish"
    SETTINGS_MANAGE = "SETTINGS_MANAGE", "Komissiya va standart ulushlarni sozlash"
    SERVICES_MANAGE = "SERVICES_MANAGE", "Xizmatlarni yaratish va yuritish"
    INCOME_RECORD = "INCOME_RECORD", "Tushum va qaytarishlarni kiritish"
    EXPENSES_SUBMIT = "EXPENSES_SUBMIT", "Xarajat kiritish"
    EXPENSES_APPROVE = "EXPENSES_APPROVE", "Xarajatlarni tasdiqlash"
    SETTLEMENTS_APPROVE = "SETTLEMENTS_APPROVE", "Hisob-kitoblarni tasdiqlash va tuzatish"
    PAYOUTS_RECORD = "PAYOUTS_RECORD", "Ulushlarni to'lash"
    REPORTS_VIEW = "REPORTS_VIEW", "Hisobotlarni ko'rish"
    REPORTS_EXPORT = "REPORTS_EXPORT", "Hisobotlarni yuklab olish"
    AUDIT_VIEW = "AUDIT_VIEW", "Audit jurnalini ko'rish"


ROLE_CAPABILITIES: dict[str, frozenset[str]] = {
    Role.ADMIN: frozenset(Capability.values),
    Role.PRODUCER: frozenset({Capability.EXPENSES_SUBMIT, Capability.REPORTS_VIEW, Capability.REPORTS_EXPORT}),
    Role.ARTIST: frozenset({Capability.REPORTS_VIEW, Capability.REPORTS_EXPORT}),
}
