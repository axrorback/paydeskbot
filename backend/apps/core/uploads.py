"""Yuklangan fayllarni tekshirish va xavfsiz qaytarish."""

import io
import uuid
import warnings
from pathlib import PurePath

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile
from django.db.models.fields.files import FieldFile
from django.http import FileResponse, Http404
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.core.exceptions import InvalidInput

_IMAGE_FORMATS = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png"), "WEBP": ("webp", "image/webp")}
_CONTENT_TYPES = dict(_IMAGE_FORMATS.values()) | {"pdf": "application/pdf"}


def clean_upload(upload: UploadedFile, *, field: str = "file", images_only: bool = False) -> ContentFile:
    """Fayl turini kengaytmasidan emas, mazmunidan aniqlaydi va tasodifiy nom beradi.

    Rasmlar qayta kodlanadi: EXIF (joylashuv) va rasm ichiga yashirilgan ma'lumot yo'qoladi.
    """
    if upload.size > settings.MAX_UPLOAD_BYTES:
        limit = settings.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise InvalidInput(f"Fayl hajmi {limit} MB dan oshmasligi kerak", field=field)
    data = upload.read()
    if data.startswith(b"%PDF-") and not images_only:
        return ContentFile(data, name=f"{uuid.uuid4().hex}.pdf")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=list(_IMAGE_FORMATS)) as image:
                image_format = image.format or ""
                clean = ImageOps.exif_transpose(image)
                clean.info.pop("exif", None)
                buffer = io.BytesIO()
                clean.save(buffer, format=image_format)
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        kinds = "JPG, PNG yoki WEBP" if images_only else "JPG, PNG, WEBP yoki PDF"
        raise InvalidInput(f"Faqat {kinds} fayl qabul qilinadi", field=field) from exc
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.{_IMAGE_FORMATS[image_format][0]}")


def file_response(file: FieldFile, download_name: str = "") -> FileResponse:
    if not file or not file.storage.exists(file.name):
        raise Http404
    extension = PurePath(file.name).suffix.lstrip(".")
    response = FileResponse(
        file.open("rb"),
        as_attachment=True,
        filename=download_name or PurePath(file.name).name,
        content_type=_CONTENT_TYPES.get(extension, "application/octet-stream"),
    )
    response["Cache-Control"] = "private, max-age=300"
    return response
