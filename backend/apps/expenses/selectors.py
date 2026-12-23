from django.db.models import QuerySet

from apps.accounts.capabilities import Role
from apps.accounts.models import User
from apps.expenses.models import Expense, ExpenseStatus
from apps.services.selectors import service_scope


def visible_expenses(user: User) -> QuerySet[Expense]:
    queryset = Expense.objects.filter(service_scope(user, "service__"))
    if user.role == Role.ARTIST:
        # San'atkorga faqat hisob-kitobga ta'sir qiladigan xarajatlar ko'rinadi.
        queryset = queryset.filter(status=ExpenseStatus.APPROVED)
    return queryset
