from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.accounts.models import User
from apps.accounts.service import UserService
from apps.core.exceptions import DomainError


class Command(BaseCommand):
    help = "Birinchi administratorni yaratadi"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--telegram-id", type=int, required=True)
        parser.add_argument("--name", required=True)
        parser.add_argument("--phone", default="")

    def handle(self, *args, **options) -> None:
        user = User(
            role="ADMIN",
            full_name=options["name"],
            phone=options["phone"],
            telegram_id=options["telegram_id"],
        )
        user.clean_fields()
        try:
            UserService.create_admin(
                None, full_name=user.full_name, phone=user.phone, telegram_id=user.telegram_id
            )
        except DomainError as exc:
            raise CommandError(exc.message) from exc
        self.stdout.write(self.style.SUCCESS(f"Administrator yaratildi: {user.full_name}"))
