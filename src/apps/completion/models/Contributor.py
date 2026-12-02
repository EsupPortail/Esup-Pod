"""
Esup-Pod - Contributor model.
"""

import base64

from django.db import models
from django.utils.translation import gettext_lazy as _

from .Person import Person


class Contributor(Person):
    """
    Global directory of contributors: people who worked on videos
    (author, director, technician...). People appearing in a video are Speakers.
    """

    email_address = models.EmailField(
        null=True, blank=True, default="", verbose_name=_("Email address")
    )
    weblink = models.URLField(
        max_length=200, null=True, blank=True, verbose_name=_("Web link")
    )

    class Meta(Person.Meta):
        """Meta options for Contributor."""

        abstract = False
        verbose_name = _("Contributor")
        verbose_name_plural = _("Contributors")

    def get_base_mail(self):
        """Returns base64 encoded email for anti-spam protection (like in V4)."""
        if self.email_address:
            return base64.b64encode(self.email_address.encode("utf-8")).decode("utf-8")
        return ""

    def get_noscript_mail(self):
        """Returns email with @ replaced for non-JS clients."""
        if self.email_address:
            return self.email_address.replace("@", "__AT__")
        return ""
