"""
Esup-Pod - Tests for the Speaker and VideoSpeaker components.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from src.apps.completion.conf import completion_settings
from src.apps.completion.models import (
    Contribution,
    Contributor,
    Role,
    Speaker,
    VideoSpeaker,
)
from src.apps.video.models import Video

User = get_user_model()


def make_roles():
    """Creates one contributor role and two speaker roles."""
    Role.objects.update_or_create(
        code="author",
        defaults={"label": "Author", "category": Role.Category.CONTRIBUTOR},
    )
    Role.objects.update_or_create(
        code="speaker",
        defaults={"label": "Speaker", "category": Role.Category.SPEAKER},
    )
    Role.objects.update_or_create(
        code="actor",
        defaults={"label": "Actor", "category": Role.Category.SPEAKER},
    )


def results(response):
    """Returns the list of results of a (possibly paginated) response."""
    data = response.data
    return data.get("results", data) if isinstance(data, dict) else data


class SpeakerModelTests(TestCase):
    """Tests for the Speaker / VideoSpeaker models."""

    def setUp(self):
        """Creates roles, a video and a speaker."""
        make_roles()
        owner = User.objects.create_user(username="owner", password="password")  # nosec
        self.video = Video.objects.create(title="V", owner=owner)
        self.speaker = Speaker.objects.create(first_name="Ada", last_name="Lovelace")

    def test_full_name(self):
        """Speaker inherits full_name and __str__ from Person."""
        self.assertEqual(self.speaker.full_name, "Ada Lovelace")
        self.assertEqual(str(self.speaker), "Ada Lovelace")

    def test_speaker_role_accepted(self):
        """A speaker role is valid on a VideoSpeaker."""
        link = VideoSpeaker(video=self.video, speaker=self.speaker, role_id="speaker")
        link.full_clean()

    def test_contributor_role_rejected_for_speaker(self):
        """A contributor role cannot be assigned to a speaker."""
        link = VideoSpeaker(video=self.video, speaker=self.speaker, role_id="author")
        with self.assertRaises(ValidationError):
            link.full_clean()

    def test_speaker_role_rejected_for_contributor(self):
        """A speaker role cannot be assigned to a contributor."""
        contributor = Contributor.objects.create(first_name="Bob", last_name="Smith")
        link = Contribution(video=self.video, contributor=contributor, role_id="actor")
        with self.assertRaises(ValidationError):
            link.full_clean()

    def test_unique_video_speaker_role(self):
        """The same speaker cannot have the same role twice on a video."""
        VideoSpeaker.objects.create(
            video=self.video, speaker=self.speaker, role_id="speaker"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            VideoSpeaker.objects.create(
                video=self.video, speaker=self.speaker, role_id="speaker"
            )

    def test_same_speaker_with_two_roles(self):
        """The same speaker can appear with two different roles."""
        VideoSpeaker.objects.create(
            video=self.video, speaker=self.speaker, role_id="speaker"
        )
        VideoSpeaker.objects.create(
            video=self.video, speaker=self.speaker, role_id="actor"
        )
        self.assertEqual(self.video.speaker_links.count(), 2)


class SpeakerApiTests(APITestCase):
    """Tests for the Speaker and VideoSpeaker endpoints."""

    def setUp(self):
        """Enables the Speakers module and creates users, roles and videos."""
        self._old_use_speaker = completion_settings.use_speaker
        self._old_required = completion_settings.required_speaker_firstname
        completion_settings.use_speaker = True
        completion_settings.required_speaker_firstname = True

        make_roles()
        self.owner = User.objects.create_user(
            username="owner", password="password"  # nosec
        )
        self.other = User.objects.create_user(
            username="other", password="password"  # nosec
        )
        self.admin = User.objects.create_superuser(
            username="admin", password="password"  # nosec
        )
        self.public_video = Video.objects.create(
            title="Public", owner=self.owner, status=Video.Status.PUBLISHED
        )
        self.draft_video = Video.objects.create(
            title="Draft", owner=self.owner, status=Video.Status.DRAFT
        )
        self.foreign_video = Video.objects.create(
            title="Foreign", owner=self.other, status=Video.Status.PUBLISHED
        )
        self.speaker = Speaker.objects.create(first_name="Ada", last_name="Lovelace")

    def tearDown(self):
        """Restores the original settings."""
        completion_settings.use_speaker = self._old_use_speaker
        completion_settings.required_speaker_firstname = self._old_required

    def _payload(self, video, role="speaker", **extra):
        """Builds the POST payload linking the test speaker to a video."""
        return {
            "video": video.id,
            "speaker_id": self.speaker.id,
            "role": role,
            **extra,
        }

    # --- Module switch ---
    def test_module_disabled_denies_access(self):
        """Every speaker endpoint answers 403 when USE_SPEAKER is off."""
        completion_settings.use_speaker = False
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.get(reverse("speaker-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(reverse("video-speaker-list")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    # --- Speaker directory ---
    def test_speaker_list_requires_authentication(self):
        """Anonymous users cannot read the directory."""
        response = self.client.get(reverse("speaker-list"))
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_speaker_search(self):
        """The directory can be searched by name."""
        Speaker.objects.create(first_name="Alan", last_name="Turing")
        self.client.force_authenticate(user=self.other)
        response = self.client.get(reverse("speaker-list") + "?search=Turing")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([s["last_name"] for s in results(response)], ["Turing"])

    def test_speaker_write_is_superuser_only(self):
        """Only superusers can create speakers."""
        data = {"first_name": "Grace", "last_name": "Hopper"}
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(
            self.client.post(reverse("speaker-list"), data).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post(reverse("speaker-list"), data).status_code,
            status.HTTP_201_CREATED,
        )

    def test_first_name_required_by_default(self):
        """first_name is mandatory when REQUIRED_SPEAKER_FIRSTNAME is on."""
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(reverse("speaker-list"), {"last_name": "Hopper"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_first_name_optional_when_setting_off(self):
        """first_name may be omitted when REQUIRED_SPEAKER_FIRSTNAME is off."""
        completion_settings.required_speaker_firstname = False
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(reverse("speaker-list"), {"last_name": "Hopper"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    # --- VideoSpeaker ---
    def test_owner_can_add_speaker_to_video(self):
        """The video owner can link a speaker to their video."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            reverse("video-speaker-list"),
            self._payload(self.public_video, job_title="Mathematician"),
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["speaker_details"]["last_name"], "Lovelace")
        self.assertEqual(response.data["job_title"], "Mathematician")

    def test_non_owner_cannot_add_speaker(self):
        """Another user cannot link a speaker to someone else's video."""
        self.client.force_authenticate(user=self.other)
        response = self.client.post(
            reverse("video-speaker-list"), self._payload(self.public_video)
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_contributor_role_rejected_by_api(self):
        """A contributor role is refused on a video speaker."""
        self.client.force_authenticate(user=self.owner)
        response = self.client.post(
            reverse("video-speaker-list"), self._payload(self.public_video, "author")
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_is_rejected(self):
        """The same (video, speaker, role) cannot be created twice."""
        self.client.force_authenticate(user=self.owner)
        url = reverse("video-speaker-list")
        self.assertEqual(
            self.client.post(url, self._payload(self.public_video)).status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            self.client.post(url, self._payload(self.public_video)).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_list_hides_speakers_of_invisible_videos(self):
        """Speakers of a draft video are only listed for people who can see it."""
        VideoSpeaker.objects.create(
            video=self.draft_video, speaker=self.speaker, role_id="speaker"
        )
        VideoSpeaker.objects.create(
            video=self.public_video, speaker=self.speaker, role_id="speaker"
        )
        url = reverse("video-speaker-list")

        self.client.force_authenticate(user=self.other)
        videos = {r["video"] for r in results(self.client.get(url))}
        self.assertEqual(videos, {self.public_video.id})

        self.client.force_authenticate(user=self.owner)
        videos = {r["video"] for r in results(self.client.get(url))}
        self.assertEqual(videos, {self.public_video.id, self.draft_video.id})

    def test_cannot_move_link_to_unmanaged_video(self):
        """Moving a link to a video the user does not manage is refused."""
        link = VideoSpeaker.objects.create(
            video=self.public_video, speaker=self.speaker, role_id="speaker"
        )
        self.client.force_authenticate(user=self.owner)
        response = self.client.patch(
            reverse("video-speaker-detail", args=[link.id]),
            {"video": self.foreign_video.id},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_read_is_open_but_write_is_not(self):
        """Anyone who sees the video can read a link, only managers can delete it."""
        link = VideoSpeaker.objects.create(
            video=self.public_video, speaker=self.speaker, role_id="speaker"
        )
        url = reverse("video-speaker-detail", args=[link.id])
        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_403_FORBIDDEN)

    # --- Roles ---
    def test_roles_filtered_by_category(self):
        """The role endpoint can be filtered by category."""
        self.client.force_authenticate(user=self.other)
        response = self.client.get(reverse("role-list") + "?category=speaker")
        codes = {r["code"] for r in results(response)}
        self.assertEqual(codes, {"speaker", "actor"})
