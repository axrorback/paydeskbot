from typing import TYPE_CHECKING

from django.db.models import QuerySet

from apps.accounts.capabilities import Role
from apps.artists.models import Artist
from apps.finance.balances import with_artist_balance

if TYPE_CHECKING:
    from apps.accounts.models import User


def visible_artists(user: "User") -> QuerySet[Artist]:
    queryset = Artist.objects.select_related("user", "producer__user")
    if user.role == Role.PRODUCER:
        queryset = queryset.filter(producer__user=user)
    elif user.role == Role.ARTIST:
        queryset = queryset.filter(user=user)
    return with_artist_balance(queryset, user).order_by("user__full_name", "id")
