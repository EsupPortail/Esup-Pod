"""
Esup-Pod - VideoSpeaker model.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .Role import Role


class VideoSpeaker(models.Model):
    """Links a Speaker to a Video with a specific role (and job title)."""

    video = models.ForeignKey(
        "video.Video",
        on_delete=models.CASCADE,
        related_name="speaker_links",
        verbose_name=_("Video"),
    )
    speaker = models.ForeignKey(
        "completion.Speaker",
        on_delete=models.CASCADE,
        related_name="video_links",
        verbose_name=_("Speaker"),
    )
    role = models.ForeignKey(
        "completion.Role",
        on_delete=models.PROTECT,
        related_name="video_speakers",
        db_column="role",
        default="speaker",
        verbose_name=_("Role"),
    )
    job_title = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name=_("Job title"),
        help_text=_("Function of the speaker in this video."),
    )

    class Meta:
        """Meta options for VideoSpeaker."""

        verbose_name = _("Video speaker")
        verbose_name_plural = _("Video speakers")
        unique_together = ("video", "speaker", "role")
        permissions = [
            (
                "add_videospeaker_anywhere",
                _("Can add/manage video speakers on ANY video"),
            ),
        ]

    def __str__(self):
        return f"{self.speaker} - {self.role} on {self.video}"

    def clean(self):
        """Validates the role category and the uniqueness of (video, speaker, role)."""
        super().clean()

        if not (self.video_id and self.speaker_id and self.role_id):
            return  # incomplete form (e.g. in Django admin): required fields report it

        if self.role.category != Role.Category.SPEAKER:
            raise ValidationError(
                {"role": _("This role cannot be assigned to a speaker.")}
            )

        if (
            VideoSpeaker.objects.filter(
                video=self.video, speaker=self.speaker, role=self.role
            )
            .exclude(pk=self.pk)
            .exists()
        ):
            raise ValidationError(
                _("This speaker already has this role on this video.")
            )
