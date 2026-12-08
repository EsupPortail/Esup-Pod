"""
Esup-Pod - Completion permissions.
"""

from django.utils.translation import gettext_lazy as _
from rest_framework import permissions
from src.apps.completion.conf import completion_settings


def user_can_manage_video(user, video, perm_codename=None):
    """
    True if the user is the video owner, a co-owner, a superuser,
    or holds the given Django permission.
    """
    if not user or not user.is_authenticated:
        return False

    return (
        user == video.owner
        or user.is_superuser
        or user in video.co_owners.all()
        or bool(perm_codename and user.has_perm(perm_codename))
    )


class IsSpeakerModuleEnabled(permissions.BasePermission):
    """Denies access to the speaker endpoints when USE_SPEAKER is disabled."""

    message = _("The Speakers module is disabled (USE_SPEAKER=False).")

    def has_permission(self, request, view):
        """Allow only when the Speakers module is enabled."""
        return completion_settings.use_speaker


class IsVideoOwnerOrCoOwnerOrHasPerm(permissions.BasePermission):
    """
    Reproduces V4 has_video_rights logic:
    Access allowed if user is:
      - video owner OR
      - co-owner (collaborators/additional_owners) OR
      - superuser OR
      - has the specified Django permission
    """

    perm_codename = None

    def has_object_permission(self, request, view, obj):
        """Check if user has permission for the object."""
        video = obj if hasattr(obj, "owner") else obj.video
        return user_can_manage_video(request.user, video, self.perm_codename)


class CanManageContribution(IsVideoOwnerOrCoOwnerOrHasPerm):
    """Contribution: owner/co-owner + staff/superuser or has perm."""

    perm_codename = "completion.add_contribution_anywhere"


class CanManageVideoSpeaker(IsVideoOwnerOrCoOwnerOrHasPerm):
    """Video speaker: owner/co-owner, superuser or has perm."""

    def has_object_permission(self, request, view, obj):
        """Reading is open (the queryset only holds visible videos), writing is not."""
        if request.method in permissions.SAFE_METHODS:
            return True
        return super().has_object_permission(request, view, obj)


class CanManageDocument(IsVideoOwnerOrCoOwnerOrHasPerm):
    """Document: owner/co-owner + staff/superuser or has perm."""

    perm_codename = "completion.add_document_anywhere"


class CanManageOverlay(IsVideoOwnerOrCoOwnerOrHasPerm):
    """Overlay: owner/co-owner + staff/superuser or has perm."""

    perm_codename = "completion.add_overlay_anywhere"
