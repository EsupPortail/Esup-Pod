"""
Esup-Pod - Speaker viewset.
"""

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import filters, permissions, viewsets

from src.apps.authentication.permissions import IsSuperUser
from src.apps.completion.models import Speaker
from src.apps.completion.permissions import IsSpeakerModuleEnabled
from src.apps.completion.serializers import SpeakerSerializer


@extend_schema_view(
    list=extend_schema(
        summary="List speakers",
        description="Global directory of speakers (people appearing in videos). "
        "Disabled (403) when the Speakers module is off (`USE_SPEAKER`).",
    ),
)
class SpeakerViewSet(viewsets.ModelViewSet):
    """
    API view set for the global Speaker directory.
    Superusers can manage it. Everyone authenticated can read and search it.
    """

    queryset = Speaker.objects.all()
    serializer_class = SpeakerSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ["first_name", "last_name"]
    filterset_fields = ["first_name", "last_name"]
    ordering_fields = ["last_name", "first_name", "created_at"]
    ordering = ["last_name", "first_name"]

    def get_permissions(self):
        """Return permissions based on the action."""
        if self.action in ["list", "retrieve"]:
            return [permissions.IsAuthenticated(), IsSpeakerModuleEnabled()]
        # Creation, update and deletion are restricted to superusers
        return [IsSuperUser(), IsSpeakerModuleEnabled()]
