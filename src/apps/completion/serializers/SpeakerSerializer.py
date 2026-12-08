"""
Esup-Pod - Speaker serializer.
"""

from rest_framework import serializers

from src.apps.completion.conf import completion_settings
from src.apps.completion.models import Speaker


class SpeakerSerializer(serializers.ModelSerializer):
    """Serializer for the Speaker model."""

    full_name = serializers.ReadOnlyField()

    class Meta:
        """Meta options for SpeakerSerializer."""

        model = Speaker
        fields = [
            "id",
            "first_name",
            "last_name",
            "full_name",
            "created_at",
        ]

    def __init__(self, *args, **kwargs):
        """Makes the first name optional when REQUIRED_SPEAKER_FIRSTNAME is off."""
        super().__init__(*args, **kwargs)
        if not completion_settings.required_speaker_firstname:
            self.fields["first_name"].required = False
            self.fields["first_name"].allow_blank = True
