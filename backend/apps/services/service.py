"""Xizmatning hayotiy sikli: yaratish, tahrirlash va holatlar orasida o'tish."""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction

from apps.accounts.capabilities import Capability
from apps.audit.service import AuditService, snapshot
from apps.core.exceptions import InvalidInput, InvalidState
from apps.core.guards import ensure_can, ensure_reason, find_replay
from apps.core.money import ZERO, format_uzs, require_positive
from apps.core.uploads import clean_upload
from apps.expenses.models import ExpenseStatus
from apps.finance.service import AgreementService
from apps.notifications.service import NotificationService
from apps.services.models import OPEN_STATUSES, Service, ServiceAttachment, ServiceStatus
from apps.services.selectors import lock_service
from apps.transactions.service import TransactionService

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.artists.models import Artist
    from apps.producers.models import Producer

MAX_ATTACHMENTS = 20
AUDIT_FIELDS = [
    "title",
    "service_type",
    "status",
    "artist",
    "producer",
    "client_name",
    "client_phone",
    "location",
    "event_date",
    "agreed_amount",
    "notes",
    "admin_percentage",
    "artist_percentage",
    "producer_percentage",
]
_PERCENT_FIELDS = ("admin_percentage", "artist_percentage", "producer_percentage")
_EDITABLE = {ServiceStatus.DRAFT, *OPEN_STATUSES}

TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    "confirm": (frozenset({ServiceStatus.DRAFT}), ServiceStatus.CONFIRMED),
    "start": (frozenset({ServiceStatus.CONFIRMED}), ServiceStatus.IN_PROGRESS),
    "complete": (
        frozenset({ServiceStatus.CONFIRMED, ServiceStatus.IN_PROGRESS}),
        ServiceStatus.COMPLETED,
    ),
    "submit_settlement": (frozenset({ServiceStatus.COMPLETED}), ServiceStatus.SETTLEMENT_PENDING),
    "reopen": (frozenset({ServiceStatus.SETTLEMENT_PENDING}), ServiceStatus.COMPLETED),
    "cancel": (
        frozenset({ServiceStatus.DRAFT, ServiceStatus.CONFIRMED, ServiceStatus.IN_PROGRESS}),
        ServiceStatus.CANCELLED,
    ),
}


def available_transitions(service: Service) -> list[str]:
    return [name for name, (sources, _) in TRANSITIONS.items() if service.status in sources]


class ServiceWorkflow:
    @staticmethod
    def create(
        actor: "User",
        *,
        idempotency_key: str,
        artist: "Artist",
        producer: "Producer | None" = None,
        agreed_amount: Decimal,
        event_date: date,
        confirm: bool = False,
        admin_percentage: Decimal | None = None,
        artist_percentage: Decimal | None = None,
        producer_percentage: Decimal | None = None,
        **details: Any,
    ) -> Service:
        ensure_can(actor, Capability.SERVICES_MANAGE)
        expected = {
            "artist": artist,
            "agreed_amount": agreed_amount,
            "event_date": event_date,
            "title": details.get("title"),
        }
        owner = {"created_by": actor}
        replay = find_replay(Service, owner=owner, key=idempotency_key, expected=expected)
        if replay:
            return replay

        ServiceWorkflow._require_active(artist, producer)
        terms = AgreementService.resolve(
            artist,
            producer,
            admin_percentage=admin_percentage,
            artist_percentage=artist_percentage,
            producer_percentage=producer_percentage,
        )
        ServiceWorkflow._require_consistent(producer, terms.producer_percentage)
        try:
            with transaction.atomic():
                service = Service.objects.create(
                    artist=artist,
                    producer=producer,
                    agreed_amount=require_positive(agreed_amount, "agreed_amount"),
                    event_date=event_date,
                    status=ServiceStatus.CONFIRMED if confirm else ServiceStatus.DRAFT,
                    admin_percentage=terms.admin_percentage,
                    artist_percentage=terms.artist_percentage,
                    producer_percentage=terms.producer_percentage,
                    created_by=actor,
                    idempotency_key=idempotency_key,
                    **details,
                )
                AuditService.record(actor, "service.created", service, new=snapshot(service, AUDIT_FIELDS))
                if confirm:
                    NotificationService.service_confirmed(service, actor)
        except IntegrityError:
            # Ikkita bir xil so'rov bir vaqtda kelgan bo'lsa, birinchisi yaratgan yozuv qaytadi.
            replay = find_replay(Service, owner=owner, key=idempotency_key, expected=expected)
            if replay is None:
                raise
            return replay
        return service

    @staticmethod
    @transaction.atomic
    def update(actor: "User", service: Service, **data: Any) -> Service:
        ensure_can(actor, Capability.SERVICES_MANAGE)
        service = lock_service(service.pk)
        if service.status not in _EDITABLE:
            raise InvalidState("Hisob-kitobga yuborilgan yoki yopilgan xizmatni tahrirlab bo'lmaydi")
        old = snapshot(service, AUDIT_FIELDS)

        percents = {name: data.pop(name, None) for name in _PERCENT_FIELDS}
        parties_before = (service.artist_id, service.producer_id)
        for name, value in data.items():
            setattr(service, name, value)
        require_positive(service.agreed_amount, "agreed_amount")
        parties_changed = parties_before != (service.artist_id, service.producer_id)
        if parties_changed:
            ServiceWorkflow._require_active(service.artist, service.producer)

        if percents["admin_percentage"] is None:
            percents["admin_percentage"] = service.admin_percentage
        no_split_given = percents["artist_percentage"] is None and percents["producer_percentage"] is None
        if no_split_given and not parties_changed:
            percents["artist_percentage"] = service.artist_percentage
            percents["producer_percentage"] = service.producer_percentage
        terms = AgreementService.resolve(service.artist, service.producer, **percents)
        ServiceWorkflow._require_consistent(service.producer, terms.producer_percentage)
        for name in _PERCENT_FIELDS:
            setattr(service, name, getattr(terms, name))
        service.save()

        new = snapshot(service, AUDIT_FIELDS)
        if old != new:
            AuditService.record(actor, "service.updated", service, old=old, new=new)
        return service

    @staticmethod
    @transaction.atomic
    def transition(actor: "User", service: Service, name: str, *, reason: str = "") -> Service:
        ensure_can(actor, Capability.SETTLEMENTS_APPROVE if name == "reopen" else Capability.SERVICES_MANAGE)
        service = lock_service(service.pk)
        sources, target = TRANSITIONS[name]
        if service.status not in sources:
            raise InvalidState(f"Xizmat hozir «{service.get_status_display()}» holatida, amal bajarilmaydi")

        if name == "submit_settlement":
            ServiceWorkflow._require_no_pending_expenses(service)
        if name == "cancel":
            service.cancel_reason = ensure_reason(reason)
            received = TransactionService.service_totals(service).income
            if received != ZERO:
                raise InvalidState(
                    f"Avval buyurtmachiga {format_uzs(received)} qaytarilganini kiriting, keyin bekor qiling"
                )
            ServiceWorkflow._require_no_pending_expenses(service)

        old_status = service.status
        service.status = target
        service.save(update_fields=["status", "cancel_reason", "updated_at"])
        AuditService.record(
            actor,
            f"service.{name}",
            service,
            old={"status": old_status},
            new={"status": target, **({"reason": service.cancel_reason} if name == "cancel" else {})},
        )
        if name == "confirm":
            NotificationService.service_confirmed(service, actor)
        elif name == "cancel" and old_status != ServiceStatus.DRAFT:
            NotificationService.service_cancelled(service, actor)
        return service

    @staticmethod
    @transaction.atomic
    def attach(actor: "User", service: Service, upload: UploadedFile) -> ServiceAttachment:
        ensure_can(actor, Capability.SERVICES_MANAGE)
        content = clean_upload(upload)
        service = lock_service(service.pk)
        if service.attachments.count() >= MAX_ATTACHMENTS:
            raise InvalidState(f"Bitta xizmatga ko'pi bilan {MAX_ATTACHMENTS} ta fayl biriktiriladi")
        name = (upload.name or content.name)[:150]
        attachment = ServiceAttachment.objects.create(service=service, file=content, name=name, uploaded_by=actor)
        AuditService.record(actor, "service.file_added", service, new={"file": name})
        return attachment

    @staticmethod
    def _require_active(artist: "Artist", producer: "Producer | None") -> None:
        if not artist.user.is_active:
            raise InvalidInput("San'atkor faol emas", field="artist")
        if producer is not None and not producer.user.is_active:
            raise InvalidInput("Produser faol emas", field="producer")

    @staticmethod
    def _require_consistent(producer: "Producer | None", producer_percentage: Decimal) -> None:
        if producer is None and producer_percentage != ZERO:
            raise InvalidInput(
                "Produser tanlanmagan, san'atkor ulushi 100% bo'lishi kerak", field="artist_percentage"
            )

    @staticmethod
    def _require_no_pending_expenses(service: Service) -> None:
        pending = service.expenses.filter(status=ExpenseStatus.PENDING).count()
        if pending:
            raise InvalidState(f"Avval {pending} ta kutilayotgan xarajatni ko'rib chiqing")
