"""
Esup-Pod - Speaker model.
"""

from django.utils.translation import gettext_lazy as _

from .Person import Person


class Speaker(Person):
    """
    Global directory of speakers: people who appear in videos
    (speaker, actor, voice-over...). People who worked on a video are Contributors.
    """

    class Meta(Person.Meta):
        """Meta options for Speaker."""

        abstract = False
        verbose_name = _("Speaker")
        verbose_name_plural = _("Speakers")
