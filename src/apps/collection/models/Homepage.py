"""
Esup-Pod - Homepage model.
"""

from django.db import models
from src.apps.video.models import Video
from django.contrib.sites.models import Site
from django.utils.translation import gettext_lazy as _


class Homepage(models.Model):
    """Model to store configuration for homepage."""

    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="homepages")

    class Meta:
        """Homepage metadata."""

        verbose_name = _("Homepage")
        verbose_name_plural = _("Homepages")

    def __str__(self):
        return self.title


class HomepageItem(models.Model):
    """Join table between Homepage and Video."""

    homepage = models.ForeignKey(Homepage, on_delete=models.CASCADE, related_name="items")
    video = models.ForeignKey(
        Video, on_delete=models.CASCADE, related_name="homepage_items"
    )
    is_highlighted = models.BooleanField(default=False)

    class Meta:
        """HomepageItem metadata."""

        verbose_name = _("Homepage Item")
        verbose_name_plural = _("Homepage Items")
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["homepage", "video"],
                name="unique_video_per_homepage",
            )
        ]

    def __str__(self):
        return f"{self.homepage} - {self.video}"
