from django.db.models import QuerySet
from django.http import FileResponse
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.capabilities import Capability
from apps.accounts.service import UserService
from apps.artists.models import Artist
from apps.artists.selectors import visible_artists
from apps.artists.serializers import ArtistSerializer, ArtistWriteSerializer
from apps.artists.service import ArtistService
from apps.core.fields import UploadSerializer
from apps.core.guards import ensure_can
from apps.core.uploads import file_response


class ArtistFilter(filters.FilterSet):
    search = filters.CharFilter(field_name="user__full_name", lookup_expr="icontains")
    is_active = filters.BooleanFilter(field_name="user__is_active")

    class Meta:
        model = Artist
        fields = ["producer"]


class ArtistViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ArtistSerializer
    filterset_class = ArtistFilter
    queryset = Artist.objects.none()

    def get_queryset(self) -> QuerySet[Artist]:
        return visible_artists(self.request.user)

    def create(self, request: Request) -> Response:
        ensure_can(request.user, Capability.PEOPLE_MANAGE)
        data = ArtistWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        artist = ArtistService.create(request.user, **data.validated_data)
        return self._detail(artist.pk, status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.PEOPLE_MANAGE)
        artist = self.get_object()
        data = ArtistWriteSerializer(artist.user, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        ArtistService.update(request.user, artist, **data.validated_data)
        return self._detail(artist.pk)

    @action(detail=True, methods=["post"])
    def invite(self, request: Request, pk: str | None = None) -> Response:
        ensure_can(request.user, Capability.PEOPLE_MANAGE)
        return Response({"url": UserService.create_invite(request.user, self.get_object().user)})

    @action(detail=True, methods=["get", "post"])
    def photo(self, request: Request, pk: str | None = None) -> Response | FileResponse:
        artist = self.get_object()
        if request.method == "GET":
            return file_response(artist.photo)
        ensure_can(request.user, Capability.PEOPLE_MANAGE)
        data = UploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ArtistService.set_photo(request.user, artist, data.validated_data["file"])
        return self._detail(artist.pk)

    def _detail(self, pk: int, code: int = status.HTTP_200_OK) -> Response:
        return Response(self.get_serializer(self.get_queryset().get(pk=pk)).data, status=code)
