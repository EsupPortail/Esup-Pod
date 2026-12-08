"""
Esup-Pod - Contribution role model.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.Model):
    """Configurable role, assigned either to a contributor or to a speaker."""

    class Category(models.TextChoices):
        """Which kind of person can hold the role."""

        CONTRIBUTOR = "contributor", _("Contributor (worked on the video)")
        SPEAKER = "speaker", _("Speaker (appears in the video)")

    code = models.SlugField(
        _("Code"),
        max_length=200,
        primary_key=True,
        help_text=_("Stable identifier used by the API and integrations."),
    )
    label = models.CharField(_("Label"), max_length=200)
    category = models.CharField(
        _("Category"),
        max_length=20,
        choices=Category.choices,
        default=Category.CONTRIBUTOR,
        help_text=_(
            "Contributor roles go with contributions, speaker roles with video speakers."
        ),
    )
    is_active = models.BooleanField(_("Active"), default=True)
    order = models.PositiveIntegerField(_("Order"), default=0)

    class Meta:
        """Meta options for Role."""

        ordering = ["order", "label"]
        verbose_name = _("Role")
        verbose_name_plural = _("Roles")

    def __str__(self):
        return self.label
