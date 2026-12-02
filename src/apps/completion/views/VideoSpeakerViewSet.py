"""
Esup-Pod - VideoSpeaker viewset.
"""

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, viewsets
from rest_framework.exceptions import PermissionDenied

from src.apps.completion.models import VideoSpeaker
from src.apps.completion.permissions import (
    CanManageVideoSpeaker,
    IsSpeakerModuleEnabled,
    user_can_manage_video,
)
from src.apps.completion.serializers import VideoSpeakerSerializer
from src.apps.video.models import Video


class VideoSpeakerViewSet(viewsets.ModelViewSet):
    """
    API view set for the link between videos and speakers.

    Everyone authenticated can read the speakers of the videos they can see.
    Only the video owner, co-owners, superusers (or holders of the
    `completion.add_videospeaker_anywhere` permission) can write.
    """

    serializer_class = VideoSpeakerSerializer
    permission_classes = [
        permissions.IsAuthenticated,
        IsSpeakerModuleEnabled,
        CanManageVideoSpeaker,
    ]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter, DjangoFilterBackend]
    search_fields = ["speaker__first_name", "speaker__last_name", "job_title"]
    filterset_fields = ["video", "role", "speaker"]
    ordering_fields = ["id"]
    ordering = ["id"]

    def get_queryset(self):
        """Only the speakers of videos the current user is allowed to see."""
        visible_videos = Video.objects.visible_for(self.request.user).values("pk")
        return VideoSpeaker.objects.filter(video__in=visible_videos).select_related(
            "video", "speaker", "role"
        )

    def _check_can_manage(self, video):
        """Raises PermissionDenied if the user cannot manage this video's speakers."""
        if not user_can_manage_video(
            self.request.user, video, CanManageVideoSpeaker.perm_codename
        ):
            raise PermissionDenied(
                "You do not have permission to manage speakers of this video."
            )

    def perform_create(self, serializer):
        """Checks the rights on the target video before creating the link."""
        self._check_can_manage(serializer.validated_data["video"])
        serializer.save()

    def perform_update(self, serializer):
        """Re-checks the rights when the link is moved to another video."""
        video = serializer.validated_data.get("video")
        if video is not None and video != serializer.instance.video:
            self._check_can_manage(video)
        serializer.save()
