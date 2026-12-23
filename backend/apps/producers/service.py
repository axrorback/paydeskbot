from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.db import transaction

from apps.accounts.capabilities import Capability, Role
from apps.accounts.service import UserService
from apps.audit.service import AuditService, snapshot
from apps.core.guards import ensure_can
from apps.core.money import require_percent
from apps.producers.models import Producer

if TYPE_CHECKING:
    from apps.accounts.models import User

_FIELDS = ["default_percentage"]


class ProducerService:
    @staticmethod
    @transaction.atomic
    def create(actor: "User", *, default_percentage: Decimal | None = None, **contact: Any) -> Producer:
        ensure_can(actor, Capability.PEOPLE_MANAGE)
        if default_percentage is not None:
            require_percent(default_percentage, "default_percentage")
        user = UserService.create(actor, role=Role.PRODUCER, **contact)
        producer = Producer.objects.create(user=user, default_percentage=default_percentage)
        AuditService.record(actor, "producer.created", producer, new=snapshot(producer, _FIELDS))
        return producer

    @staticmethod
    @transaction.atomic
    def update(actor: "User", producer: Producer, **data: Any) -> Producer:
        ensure_can(actor, Capability.PEOPLE_MANAGE)
        old = snapshot(producer, _FIELDS)
        if "default_percentage" in data:
            percentage = data.pop("default_percentage")
            if percentage is not None:
                require_percent(percentage, "default_percentage")
            producer.default_percentage = percentage
            producer.save()
        if data:
            producer.user = UserService.update(actor, producer.user, **data)
        new = snapshot(producer, _FIELDS)
        if old != new:
            AuditService.record(actor, "producer.updated", producer, old=old, new=new)
        return producer
