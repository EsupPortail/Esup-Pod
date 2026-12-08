"""
Esup-Pod - Contribution model.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from .Role import Role


class Contribution(models.Model):
    """
    Links a Contributor to a Video with a specific role.
    Fusions V4 Contributor (when attached to video) and JobVideo.
    """

    video = models.ForeignKey(
        "video.Video",
        on_delete=models.CASCADE,
        related_name="contributions",
        verbose_name=_("Video"),
    )
    contributor = models.ForeignKey(
        "completion.Contributor",
        on_delete=models.CASCADE,
        related_name="contributions",
        verbose_name=_("Contributor"),
    )
    role = models.ForeignKey(
        "completion.Role",
        on_delete=models.PROTECT,
        related_name="contributions",
        db_column="role",
        default="author",
        verbose_name=_("Role"),
    )
    job_title = models.CharField(
        max_length=200,
        blank=True,
        null=True,
        verbose_name=_("Job title"),
        help_text=_("Only used if role is 'speaker'"),
    )

    class Meta:
        """Meta options for Contribution."""

        verbose_name = _("Contribution")
        verbose_name_plural = _("Contributions")
        unique_together = ("video", "contributor", "role")
        permissions = [
            ("add_contribution_anywhere", _("Can add/manage contributions on ANY video")),
        ]

    def __init__(self, *args, **kwargs):
        """Accept role codes when creating objects programmatically."""
        role = kwargs.get("role")
        if isinstance(role, str):
            kwargs["role_id"] = role
            del kwargs["role"]
        super().__init__(*args, **kwargs)

    def __str__(self):
        return f"{self.contributor} - {self.role} on {self.video}"

    def clean(self):
        """
        Validate that the same person does not have the same role twice on the same video.
        (unique_together handles this at DB level, clean handles it at form/serializer level)
        """
        super().clean()

        if not (
            self.video_id and self.contributor_id and self.role_id
        ):  # Prevent crash when creating a new Contribution if contributor dosn't exist yet (in django admin)
            return

        if self.role.category != Role.Category.CONTRIBUTOR:
            raise ValidationError(
                {"role": _("This role cannot be assigned to a contributor.")}
            )

        if (
            Contribution.objects.filter(
                video=self.video, contributor=self.contributor, role=self.role
            )
            .exclude(pk=self.pk)
            .exists()
        ):
            raise ValidationError(
                _("This contributor already has this role on this video.")
            )
