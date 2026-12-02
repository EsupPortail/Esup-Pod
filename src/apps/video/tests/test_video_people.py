"""
Esup-Pod - Tests for speakers and contributors in the video API
(representation, search and filters).
"""

from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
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


def results(response):
    """Returns the list of results of a (possibly paginated) response."""
    data = response.data
    return data.get("results", data) if isinstance(data, dict) else data


class VideoPeopleTests(APITestCase):
    """Speakers and contributors seen through the video endpoints."""

    def setUp(self):
        """Creates two public videos with speakers and contributors."""
        self._old_use_speaker = completion_settings.use_speaker
        completion_settings.use_speaker = True

        for code, category in [
            ("author", Role.Category.CONTRIBUTOR),
            ("director", Role.Category.CONTRIBUTOR),
            ("speaker", Role.Category.SPEAKER),
            ("actor", Role.Category.SPEAKER),
        ]:
            Role.objects.update_or_create(
                code=code,
                defaults={"label": code.title(), "category": category},
            )

        site = Site.objects.get_current()
        owner = User.objects.create_user(username="owner", password="password")  # nosec
        self.v1 = Video.objects.create(
            title="First", owner=owner, status=Video.Status.PUBLISHED
        )
        self.v2 = Video.objects.create(
            title="Second", owner=owner, status=Video.Status.PUBLISHED
        )
        for video in (self.v1, self.v2):
            video.sites.add(site)

        self.ada = Speaker.objects.create(first_name="Ada", last_name="Lovelace")
        self.alan = Speaker.objects.create(first_name="Alan", last_name="Turing")
        self.carol = Contributor.objects.create(first_name="Carol", last_name="Reed")
        self.dave = Contributor.objects.create(first_name="Dave", last_name="Lean")

        # v1: Ada is the speaker, Alan the actor; Carol authored, Dave directed
        VideoSpeaker.objects.create(
            video=self.v1, speaker=self.ada, role_id="speaker", job_title="Pioneer"
        )
        VideoSpeaker.objects.create(video=self.v1, speaker=self.alan, role_id="actor")
        Contribution.objects.create(video=self.v1, contributor=self.carol, role="author")
        Contribution.objects.create(video=self.v1, contributor=self.dave, role="director")
        # v2: nobody

    def tearDown(self):
        """Restores the original settings."""
        completion_settings.use_speaker = self._old_use_speaker

    def _ids(self, query):
        """Returns the ids of the videos listed for the given query string."""
        response = self.client.get(f"/api/videos/?{query}")
        self.assertEqual(response.status_code, 200)
        return {v["id"] for v in results(response)}

    # --- Representation ---
    def test_video_detail_exposes_speakers(self):
        """The video detail lists its speakers with their role and job title."""
        response = self.client.get(f"/api/videos/{self.v1.slug}/")
        self.assertEqual(response.status_code, 200)
        speakers = {
            s["speaker_details"]["last_name"]: s for s in response.data["speakers"]
        }
        self.assertEqual(set(speakers), {"Lovelace", "Turing"})
        self.assertEqual(speakers["Lovelace"]["role"], "speaker")
        self.assertEqual(speakers["Lovelace"]["job_title"], "Pioneer")

    def test_video_detail_has_no_speakers_when_module_off(self):
        """speakers is empty when the Speakers module is disabled."""
        completion_settings.use_speaker = False
        response = self.client.get(f"/api/videos/{self.v1.slug}/")
        self.assertEqual(response.data["speakers"], [])

    # --- Filters ---
    def test_filter_by_speaker(self):
        """?speaker=<id> returns the videos in which the speaker appears."""
        self.assertEqual(self._ids(f"speaker={self.ada.id}"), {self.v1.id})

    def test_filter_speaker_and_role_apply_to_the_same_link(self):
        """Ada is 'speaker' but not 'actor': the conditions must not mix links."""
        self.assertEqual(
            self._ids(f"speaker={self.ada.id}&speaker_role=speaker"), {self.v1.id}
        )
        self.assertEqual(self._ids(f"speaker={self.ada.id}&speaker_role=actor"), set())

    def test_filter_by_contributor_and_role(self):
        """Contributor and role are checked on the same contribution."""
        self.assertEqual(
            self._ids(f"contributor={self.carol.id}&contributor_role=author"),
            {self.v1.id},
        )
        self.assertEqual(
            self._ids(f"contributor={self.carol.id}&contributor_role=director"), set()
        )

    def test_filter_by_role_only(self):
        """A role code alone matches any person holding it."""
        self.assertEqual(self._ids("speaker_role=actor"), {self.v1.id})
        self.assertEqual(self._ids("contributor_role=author,director"), {self.v1.id})

    def test_speaker_filters_ignored_when_module_off(self):
        """With the module off, speaker filters do not restrict the list."""
        completion_settings.use_speaker = False
        self.assertEqual(self._ids(f"speaker={self.ada.id}"), {self.v1.id, self.v2.id})

    # --- Search ---
    def test_search_matches_speaker_and_contributor_names(self):
        """The text search also looks into speaker and contributor names."""
        self.assertEqual(self._ids("search=Lovelace"), {self.v1.id})
        self.assertEqual(self._ids("search=Carol"), {self.v1.id})
        self.assertEqual(self._ids("search=Nobody"), set())
