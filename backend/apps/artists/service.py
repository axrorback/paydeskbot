from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.accounts.capabilities import Capability, Role
from apps.accounts.service import UserService
from apps.artists.models import Artist
from apps.audit.service import AuditService, snapshot
from apps.core.exceptions import InvalidInput
from apps.core.guards import ensure_can
from apps.core.money import require_percent
from apps.core.uploads import clean_upload

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.producers.models import Producer

_FIELDS = ["producer", "default_percentage"]


class ArtistService:
    @staticmethod
    @transaction.atomic
    def create(
        actor: "User",
        *,
        producer: "Producer | None" = None,
        default_percentage: Decimal | None = None,
        **contact: Any,
    ) -> Artist:
        ensure_can(actor, Capability.PEOPLE_MANAGE)
        ArtistService._validate(producer, default_percentage)
        user = UserService.create(actor, role=Role.ARTIST, **contact)
        artist = Artist.objects.create(user=user, producer=producer, default_percentage=default_percentage)
        AuditService.record(actor, "artist.created", artist, new=snapshot(artist, _FIELDS))
        return artist

    @staticmethod
    @transaction.atomic
    def update(actor: "User", artist: Artist, **data: Any) -> Artist:
        ensure_can(actor, Capability.PEOPLE_MANAGE)
        old = snapshot(artist, _FIELDS)
        for name in _FIELDS:
            if name in data:
                setattr(artist, name, data.pop(name))
        if artist.producer_id != old["producer"]:
            ArtistService._validate(artist.producer, None)
        ArtistService._validate(None, artist.default_percentage)
        artist.save()
        if data:
            artist.user = UserService.update(actor, artist.user, **data)
        new = snapshot(artist, _FIELDS)
        if old != new:
            AuditService.record(actor, "artist.updated", artist, old=old, new=new)
        return artist

    @staticmethod
    @transaction.atomic
    def set_photo(actor: "User", artist: Artist, upload: UploadedFile) -> Artist:
        ensure_can(actor, Capability.PEOPLE_MANAGE)
        previous = artist.photo.name
        artist.photo = clean_upload(upload, field="photo", images_only=True)
        artist.save()
        AuditService.record(actor, "artist.photo_changed", artist)
        if previous:
            storage = artist.photo.storage
            transaction.on_commit(lambda: storage.delete(previous))
        return artist

    @staticmethod
    def _validate(producer: "Producer | None", default_percentage: Decimal | None) -> None:
        if producer is not None and not producer.user.is_active:
            raise InvalidInput("Produser faol emas", field="producer")
        if default_percentage is not None:
            require_percent(default_percentage, "default_percentage")
