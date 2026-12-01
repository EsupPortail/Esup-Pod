"""
Esup-Pod - VideoSpeaker serializer.
"""

from rest_framework import serializers

from src.apps.completion.models import Role, Speaker, VideoSpeaker

from .SpeakerSerializer import SpeakerSerializer


class VideoSpeakerSerializer(serializers.ModelSerializer):
    """Serializer for the VideoSpeaker model."""

    role = serializers.SlugRelatedField(
        slug_field="code",
        queryset=Role.objects.filter(is_active=True, category=Role.Category.SPEAKER),
    )

    speaker_details = SpeakerSerializer(source="speaker", read_only=True)
    speaker_id = serializers.PrimaryKeyRelatedField(
        source="speaker",
        queryset=Speaker.objects.all(),
        write_only=True,
    )

    class Meta:
        """Meta options for VideoSpeakerSerializer."""

        model = VideoSpeaker
        fields = [
            "id",
            "video",
            "speaker_id",
            "speaker_details",
            "role",
            "job_title",
        ]
