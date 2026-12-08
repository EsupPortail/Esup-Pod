"""
Esup-Pod - Abstract Person model shared by Contributor and Speaker.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Person(models.Model):
    """
    Abstract base for people linked to videos.

    Contributors (people who worked on a video) and Speakers (people who appear
    in a video) are kept in two distinct tables but share this identity.
    """

    first_name = models.CharField(max_length=200, verbose_name=_("First name"))
    last_name = models.CharField(max_length=200, verbose_name=_("Last name"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Meta options for Person."""

        abstract = True
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        """Returns "first_name last_name" without superfluous spaces."""
        return f"{self.first_name} {self.last_name}".strip()
