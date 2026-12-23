from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.accounts.models import User
from apps.accounts.service import TwoFactorService


class Command(BaseCommand):
    help = "Autentifikator yo'qolganda ikki bosqichli tasdiqlashni qayta sozlashga ruxsat beradi"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--telegram-id", type=int, required=True)

    def handle(self, *args, **options) -> None:
        user = User.objects.filter(telegram_id=options["telegram_id"]).first()
        if user is None:
            raise CommandError("Foydalanuvchi topilmadi")
        TwoFactorService.reset(user)
        self.stdout.write(self.style.SUCCESS("Bajarildi. Keyingi kirishda yangi kod sozlanadi"))
