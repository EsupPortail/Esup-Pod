"""Esup-Pod - tests the views for meeting module."""

import random
from datetime import datetime
from http import HTTPStatus
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import requests
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from pod.authentication.models import AccessGroup
from pod.live.models import Broadcaster, Building
from pod.meeting.models import LiveGateway
from pod.video.models import Type

from .. import views
from ..models import InternalRecording, Meeting

VIDEO_TEST = getattr(settings, "VIDEO_TEST", "pod/main/static/video_test/pod.mp4")
ROOT_URLCONF = getattr(settings, "ROOT_URLCONF", "http://testserver")


class meeting_TestView(TestCase):
    """List of Meetings list View tests.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        user = User.objects.create(username="pod", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user)
        print(" --->  SetUp of meeting_TestView: OK!")

    def test_meeting_TestView_get_request(self):
        self.client = Client()
        # A personal meeting room is created at this moment
        url = reverse("meeting:my_meetings", kwargs={})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        with patch.object(Meeting, "get_is_meeting_running") as check_status:
            response = self.client.get(url)
        check_status.assert_not_called()
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertNotContains(response, 'data-meeting-group-link="past"')
        list_id = [meeting.id for meeting in response.context["meetings"]]
        self.assertEqual(
            list_id,
            list(
                self.user.owner_meeting.all()
                .values_list("id", flat=True)
                .order_by("is_personal", "start_at")
            ),
        )
        response = self.client.get(url, {"all": "true"})
        self.assertContains(response, 'data-meeting-group-link="past" hidden')
        print(" --->  test_meeting_TestView_get_request of meeting_TestView: OK!")

    @patch.object(views, "RESTRICT_EDIT_MEETING_ACCESS_TO_STAFF_ONLY", True)
    def test_meeting_TestView_get_request_restrict(self):
        self.client = Client()
        url = reverse("meeting:my_meetings", kwargs={})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.context["access_not_allowed"], True)
        self.user.is_staff = True
        self.user.save()
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        list_id = [meeting.id for meeting in response.context["meetings"]]
        self.assertEqual(
            list_id,
            list(
                self.user.owner_meeting.all()
                .values_list("id", flat=True)
                .order_by("is_personal", "start_at")
            ),
        )
        print(
            " --->  test_meeting_TestView_get_request_restrict ",
            "of meeting_TestView: OK!",
        )

    def test_list_groups_meetings_and_sorts_by_next_occurrence(self):
        """Prioritize active sections and sort future meetings by their next occurrence."""
        owner = User.objects.get(username="pod")
        self.client.force_login(owner)
        now = timezone.now()
        hour = timezone.timedelta(hours=1)
        regular = Meeting.objects.create(
            name="Next meeting", owner=owner, start_at=now + hour
        )
        recurring = Meeting.objects.create(
            name="Recurring meeting",
            owner=owner,
            start_at=now - timezone.timedelta(days=4) + 3 * hour,
            recurrence=Meeting.DAILY,
            frequency=2,
        )
        recurring.additional_owners.add(
            owner, User.objects.create_user(username="cohost")
        )
        past = Meeting.objects.create(
            name="Past meeting", owner=owner, start_at=now - 3 * hour
        )
        running = Meeting.objects.create(
            name="Running meeting", owner=owner, start_at=now - 3 * hour, is_running=True
        )
        url = reverse("meeting:my_meetings")

        response = self.client.get(url, HTTP_ACCEPT_LANGUAGE="en")
        groups = response.context["meeting_groups"]
        self.assertTrue(groups["personal"][0].is_personal)
        self.assertEqual(groups["running"], [running])
        self.assertEqual(groups["upcoming"][-2:], [regular, recurring])
        self.assertEqual(groups["past"], [])
        self.assertNotContains(response, 'data-meeting-group-link="past"')
        for group, title in (
            ("running", "Current event"),
            ("upcoming", "Coming events"),
            ("personal", "Personal meeting room"),
        ):
            self.assertContains(
                response,
                f'<a class="btn btn-outline-secondary btn-sm" href="#meeting-group-{group}" '
                f'data-meeting-group-link="{group}">{title}</a>',
                html=True,
            )
        headings = [
            response.content.index(f'id="meeting-group-{group}"'.encode())
            for group in ("running", "upcoming", "personal", "past")
        ]
        self.assertEqual(headings, sorted(headings))

        response = self.client.get(url, {"all": "true"}, HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(response.context["meeting_groups"]["past"], [past])
        self.assertContains(
            response,
            '<a class="btn btn-outline-secondary btn-sm" href="#meeting-group-past" '
            'data-meeting-group-link="past">Past events</a>',
            html=True,
        )


class MeetingAddEditTestView(TestCase):
    """List of tests for editing views of a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingAddEditTestView: OK!")

    def test_meeting_add_edit_get_request(self):
        self.client = Client()
        url = reverse("meeting:add", kwargs={})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].instance.id, None)
        self.assertEqual(response.context["form"].current_user, self.user)
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:edit", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)
        url = reverse("meeting:edit", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.context["form"].instance, meeting)
        self.user = User.objects.get(username="pod2")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        print(" --->  test_meeting_add_edit_get_request of MeetingEditTestView: OK!")

    def test_meeting_add_post_request(self):
        self.client = Client()
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        nb_meeting = Meeting.objects.all().count()
        url = reverse("meeting:add", kwargs={})
        response = self.client.post(
            url,
            {
                "name": "test1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {
                "name": "test1",
                "voice_bridge": 70000 + random.randint(0, 9999),
                "attendee_password": "1234",
                "start": "2022-08-26",
                "start_time": "21:00:00",
                "expected_duration": "2",
                "frequency": "1",
                "monthly_type": "date_day",
                "max_participants": 100,
                "welcome_text": "Hello",
            },
            follow=True,
        )
        self.assertTrue(b"The changes have been saved." in response.content)
        # check if meeting has been updated
        m = Meeting.objects.get(name="test1")
        self.assertEqual(m.attendee_password, "1234")
        # Also includes personal meeting room
        self.assertEqual(Meeting.objects.all().count(), nb_meeting + 2)
        self.assertEqual(m.start_at, timezone.make_aware(datetime(2022, 8, 26, 21, 0, 0)))
        print("   --->  test_meeting_add_post_request of MeetingEditTestView: OK!")

    def test_meeting_edit_post_request(self):
        self.client = Client()
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:edit", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.post(
            url,
            {
                "name": "test1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {
                "name": "test1",
                "voice_bridge": 70000 + random.randint(0, 9999),
                "attendee_password": "1234",
                "start": "2022-08-26",
                "start_time": "14:00:00",
                "expected_duration": "2",
                "frequency": "1",
                "monthly_type": "date_day",
                "max_participants": 100,
                "welcome_text": "Hello",
            },
            follow=True,
        )
        self.assertTrue(b"The changes have been saved." in response.content)
        # check if meeting has been updated
        m = Meeting.objects.get(name="test1")
        self.assertEqual(m.attendee_password, "1234")
        self.assertEqual(m.start_at, timezone.make_aware(datetime(2022, 8, 26, 14, 0, 0)))
        print("   --->  test_meeting_edit_post_request of MeetingEditTestView: OK!")


class MeetingWebinarTestView(TestCase):
    """List of tests for useful views for a webinar.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        AccessGroup.objects.create(code_name="faculty", display_name="Group Faculty")
        user = User.objects.create(username="pod", password="pod1234pod")
        # User with faculty affiliation
        user_faculty = User.objects.create(
            username="pod_faculty", password="pod1234pod", email="pod@univ.fr"
        )
        user_faculty.owner.auth_type = "CAS"
        user_faculty.owner.affiliation = "faculty"
        user_faculty.owner.sites.add(Site.objects.get_current())
        user_faculty.owner.accessgroup_set.add(
            AccessGroup.objects.get(code_name="faculty")
        )
        user_faculty.owner.save()

        Meeting.objects.create(
            id=1, name="webinar", owner=user, site=site, is_webinar=True
        )
        Meeting.objects.create(
            id=2, name="webinar_faculty", owner=user_faculty, site=site, is_webinar=True
        )

        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()

        # Default event type
        Type.objects.create(title="type1")

        # Create a broadcaster
        building = Building.objects.create(name="building1")
        broadcaster = Broadcaster.objects.create(
            name="broadcaster1",
            url="http://test.live",
            status=True,
            enable_add_event=True,
            is_restricted=True,
            building=building,
        )
        # Create a live gateway
        LiveGateway.objects.create(
            id=1,
            rtmp_stream_url="rtmp://localhost:1935/live/sipmediagw",
            broadcaster=broadcaster,
            site=site,
        )

        print(" --->  SetUp of MeetingWebinarTestView: OK!")

    def test_meeting_webinar_add_edit1_get_request(self):
        self.client = Client()
        url = reverse("meeting:add", kwargs={})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].instance.id, None)
        self.assertEqual(response.context["form"].current_user, self.user)
        meeting = Meeting.objects.get(name="webinar")
        url = reverse("meeting:edit", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.context["form"].instance, meeting)
        print(
            " --->  test_meeting_webinar_add_edit1_get_request of MeetingWebinarTestView: OK!"
        )

    def test_meeting_webinar_add_edit2_get_request(self):
        self.client = Client()
        url = reverse("meeting:add", kwargs={})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod_faculty")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"].instance.id, None)
        self.assertEqual(response.context["form"].current_user, self.user)
        meeting = Meeting.objects.get(name="webinar_faculty")
        url = reverse("meeting:edit", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(response.context["form"].instance, meeting)
        print(
            " --->  test_meeting_webinar_add_edit2_get_request of MeetingWebinarTestView: OK!"
        )

    def test_meeting_webinar_add1_post_request(self):
        self.client = Client()
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        nb_meeting = Meeting.objects.all().count()
        url = reverse("meeting:add", kwargs={})
        response = self.client.post(
            url,
            {
                "name": "webinar1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {
                "name": "webinar1",
                "voice_bridge": 70000 + random.randint(0, 9999),
                "attendee_password": "1234",
                "start": "2022-08-26",
                "start_time": "21:00:00",
                "expected_duration": "2",
                "frequency": "1",
                "monthly_type": "date_day",
                "max_participants": 100,
                "welcome_text": "Hello",
                "is_webinar": True,
            },
            follow=True,
        )
        self.assertTrue(b"The changes have been saved." in response.content)
        # check if meeting has been updated
        m = Meeting.objects.get(name="webinar1")
        self.assertEqual(m.attendee_password, "1234")
        # Also includes personal meeting room
        self.assertEqual(Meeting.objects.all().count(), nb_meeting + 2)
        self.assertEqual(m.start_at, timezone.make_aware(datetime(2022, 8, 26, 21, 0, 0)))
        print(
            "   --->  test_meeting_webinar_add1_post_request of MeetingWebinarTestView: OK!"
        )

    def test_meeting_webinar_add2_post_request(self):
        self.client = Client()
        self.user = User.objects.get(username="pod_faculty")
        self.client.force_login(self.user)
        nb_meeting = Meeting.objects.all().count()
        url = reverse("meeting:add", kwargs={})
        response = self.client.post(
            url,
            {
                "name": "webinar_faculty1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {
                "name": "webinar_faculty1",
                "voice_bridge": 70000 + random.randint(0, 9999),
                "attendee_password": "1234",
                "start": "2022-08-26",
                "start_time": "21:00:00",
                "expected_duration": "2",
                "frequency": "1",
                "monthly_type": "date_day",
                "max_participants": 100,
                "welcome_text": "Hello",
                "is_webinar": True,
            },
            follow=True,
        )
        # self.assertTrue(b"It is not possible to hold a webinar during this period" in response.content)
        self.assertTrue(b"The changes have been saved." in response.content)
        # check if meeting has been updated
        m = Meeting.objects.get(name="webinar_faculty1")
        self.assertEqual(m.attendee_password, "1234")
        # Also includes personal meeting room
        self.assertEqual(Meeting.objects.all().count(), nb_meeting + 2)
        self.assertEqual(m.start_at, timezone.make_aware(datetime(2022, 8, 26, 21, 0, 0)))
        print(
            "   --->  test_meeting_webinar_add2_post_request of MeetingWebinarTestView: OK!"
        )

    def test_meeting_webinar_edit_post_request(self):
        self.client = Client()
        meeting = Meeting.objects.get(name="webinar")
        url = reverse("meeting:edit", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.post(
            url,
            {
                "name": "webinar1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {
                "name": "webinar1",
                "voice_bridge": 70000 + random.randint(0, 9999),
                "attendee_password": "1234",
                "start": "2022-08-26",
                "start_time": "14:00:00",
                "expected_duration": "2",
                "frequency": "1",
                "monthly_type": "date_day",
                "max_participants": 100,
                "welcome_text": "Hello",
                "is_webinar": True,
            },
            follow=True,
        )
        self.assertTrue(b"The changes have been saved." in response.content)
        # check if meeting has been updated
        m = Meeting.objects.get(name="webinar1")
        self.assertEqual(m.attendee_password, "1234")
        self.assertEqual(m.start_at, timezone.make_aware(datetime(2022, 8, 26, 14, 0, 0)))
        print(
            "   --->  test_meeting_webinar_edit1_post_request of MeetingWebinarTestView: OK!"
        )


class MeetingDeleteTestView(TestCase):
    """List of tests for deleting views from a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingDeleteTestView: OK!")

    def test_meeting_delete_get_request(self):
        self.client = Client()
        # check auth
        url = reverse("meeting:delete", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting
        self.user = User.objects.get(username="pod2")
        self.client.force_login(self.user)
        url = reverse("meeting:delete", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:delete", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue("form" in response.context)

        print(" --->  test_meeting_delete_get_request of MeetingDeleteTestView: OK!")

    def test_meeting_delete_post_request(self):
        self.client = Client()

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:delete", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.post(
            url,
            {
                "name": "test1",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        response = self.client.post(
            url,
            {"agree": False},
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(response.context["form"].errors)
        # check if meeting has not been deleted
        self.assertEqual(Meeting.objects.all().count(), 1)
        response = self.client.post(url, {"agree": True}, follow=True)
        self.assertTrue(b"The meeting has been deleted." in response.content)
        # check if meeting has been deleted
        # Also includes personal meeting room
        self.assertEqual(Meeting.objects.all().count(), 1)
        print(" --->  test_meeting_delete_post_request of MeetingDeleteTestView: OK!")

    def test_delayed_bbb_status_does_not_restore_deleted_meeting(self):
        """Keep the meeting deleted when a pending BBB status check completes."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        delete_url = reverse("meeting:delete", args=(meeting.meeting_id,))

        def finish_status_request(url, *, timeout):
            """Delete the meeting before BBB reports that its room is running."""
            response = self.client.post(delete_url, {"agree": True})
            self.assertEqual(response.status_code, HTTPStatus.FOUND)
            return Mock(
                status_code=HTTPStatus.OK,
                content=b"<response><returncode>SUCCESS</returncode>"
                b"<running>true</running></response>",
            )

        with (
            patch("pod.meeting.models.TEST_SETTINGS", False),
            patch("pod.meeting.models.requests.get", side_effect=finish_status_request),
        ):
            response = self.client.get(
                reverse("meeting:status", args=(meeting.meeting_id,))
            )

        self.assertFalse(Meeting.objects.filter(pk=meeting.pk).exists())
        self.assertEqual(response.json(), {"status": False})
        response = self.client.get(reverse("meeting:my_meetings"), {"all": "true"})
        self.assertNotIn(meeting, response.context["meetings"])

    def test_delayed_bbb_creation_does_not_restore_deleted_meeting(self):
        """Reject the join when the meeting vanished while BBB opened the room."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        delete_url = reverse("meeting:delete", args=(meeting.meeting_id,))

        def finish_create_request(url):
            """Delete the meeting before BBB confirms that its room was created."""
            response = self.client.post(delete_url, {"agree": True})
            self.assertEqual(response.status_code, HTTPStatus.FOUND)
            return Mock(
                status_code=HTTPStatus.OK,
                content=b"<response><returncode>SUCCESS</returncode>"
                b"<internalMeetingID>bbb-session</internalMeetingID></response>",
            )

        with patch.object(
            Meeting, "get_create_response", side_effect=finish_create_request
        ):
            response = self.client.get(
                reverse("meeting:join", args=(meeting.meeting_id,))
            )

        self.assertFalse(Meeting.objects.filter(pk=meeting.pk).exists())
        self.assertEqual(response.status_code, HTTPStatus.NOT_FOUND)


class MeetingJoinTestView(TestCase):
    """List of view tests for joining a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingJoinTestView: OK!")

    @override_settings(DEBUG=False, LANGUAGE_CODE="en")
    def test_meeting_join_invalid_direct_access(self):
        """Reject invalid links without logging a security error or contacting BBB."""
        meeting = Meeting.objects.get(name="test")
        participant = User.objects.get(username="pod2")
        with patch.object(Meeting, "get_is_meeting_running") as is_running:
            for user in (None, participant):
                if user:
                    self.client.force_login(user)
                else:
                    self.client.logout()
                for key in (meeting.get_hashkey()[:53], "0" * 64):
                    url = reverse(
                        "meeting:join",
                        kwargs={"meeting_id": meeting.meeting_id, "direct_access": key},
                    )
                    for method in ("get", "post"):
                        with self.subTest(user=user, key=key, method=method):
                            with self.assertNoLogs("django.security", level="ERROR"):
                                response = getattr(self.client, method)(url)
                            self.assertTemplateUsed(
                                response, "meeting/access_denied.html"
                            )
                            self.assertContains(
                                response,
                                "The security key in this link is invalid.",
                                status_code=HTTPStatus.FORBIDDEN,
                            )
                            self.assertContains(
                                response,
                                "Please ask the meeting owner for a new link.",
                                status_code=HTTPStatus.FORBIDDEN,
                            )
                            self.assertNotContains(
                                response,
                                "meeting_password_form",
                                status_code=HTTPStatus.FORBIDDEN,
                            )
            is_running.assert_not_called()

    @override_settings(LANGUAGE_CODE="en")
    def test_meeting_join_invalid_direct_access_in_english(self):
        """Display the explanation to English-speaking visitors."""
        meeting = Meeting.objects.get(name="test")
        url = reverse(
            "meeting:join",
            kwargs={"meeting_id": meeting.meeting_id, "direct_access": "invalid-key"},
        )
        response = self.client.get(url, HTTP_ACCEPT_LANGUAGE="en")
        self.assertContains(response, "Access denied", status_code=HTTPStatus.FORBIDDEN)
        self.assertContains(
            response,
            "The security key in this link is invalid.",
            status_code=HTTPStatus.FORBIDDEN,
        )
        self.assertContains(
            response,
            "Please ask the meeting owner for a new link.",
            status_code=HTTPStatus.FORBIDDEN,
        )

    def test_existing_invitation_links_still_resolve(self):
        """Resolve both a stored legacy ID and an older title in an invitation URL."""
        meeting = Meeting.objects.get(name="test")
        legacy_id = "9999-original-id"
        Meeting.objects.filter(pk=meeting.pk).update(meeting_id=legacy_id)

        for meeting_id in (legacy_id, f"{meeting.pk:04d}-old-title"):
            with self.subTest(meeting_id=meeting_id):
                url = reverse("meeting:join", args=(meeting_id, meeting.get_hashkey()))
                response = self.client.get(url)
                self.assertEqual(response.status_code, HTTPStatus.OK)
                self.assertEqual(response.context["meeting"], meeting)

    def test_meeting_join_valid_direct_access(self):
        """Keep valid direct links usable without asking for the meeting password."""
        meeting = Meeting.objects.get(name="test")
        url = reverse(
            "meeting:join",
            kwargs={
                "meeting_id": meeting.meeting_id,
                "direct_access": meeting.get_hashkey(),
            },
        )
        with patch.object(Meeting, "get_is_meeting_running", return_value=True):
            response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTemplateUsed(response, "meeting/join.html")
        self.assertIn("name", response.context["form"].fields)
        self.assertNotIn("password", response.context["form"].fields)

    def test_meeting_join_get_request(self):
        self.client = Client()
        # check meeting
        url = reverse("meeting:join", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 400)  # SuspiciousOperation
        url = reverse("meeting:join", kwargs={"meeting_id": "2-test"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)  # Not found

        meeting = Meeting.objects.get(name="test")
        self.assertEqual(meeting.is_running, False)
        url = reverse("meeting:join", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)

        # meeting is not running - go to waiting room
        self.assertEqual(response.context["form"], None)

        # join as moderator to make meeting running
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        url = reverse("meeting:join", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertTrue(response.status_code == 302 or response.status_code == 200)
        # self.assertEqual(response.status_code, 302)  # Redirect
        # update the meeting after creating to get last info
        newmeeting = Meeting.objects.get(name="test")
        fullname = (
            self.user.get_full_name()
            if (self.user.get_full_name() != "")
            else self.user.get_username()
        )
        join_url = newmeeting.get_join_url(
            fullname, "MODERATOR", self.user.get_username()
        )
        if response.status_code == 200:
            # Modification/problem in BlindSiteNetworks test BBB
            # See http://test-install.blindsidenetworks.com/bigbluebutton/api/join
            # In case of 200, we are on the waiting room / moderator not created page (?)
            # The view renders 'meeting/join.html' with form=None
            self.assertIsNone(response.context.get("form"))
            return  # End of test here
        self.assertRedirects(
            response,
            join_url,
            status_code=302,
            target_status_code=200,
            msg_prefix="",
            fetch_redirect_response=False,
        )
        sess = newmeeting.get_current_session()
        self.assertEqual(len(sess.get_moderators()), 1)
        self.assertEqual(sess.get_moderators()[0][1], fullname)
        # check if meeting is created, try to join it
        response = requests.get(join_url)
        self.assertEqual(response.status_code, 200)  # OK
        # fake running meeting
        newmeeting.is_running = True
        newmeeting.save()
        # Anonymous User --> ask for name and attendee_password
        self.client.logout()
        url = reverse("meeting:join", kwargs={"meeting_id": newmeeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)  # OK: NOT redirect
        self.assertTrue("form" in response.context)
        self.assertTrue("name" in response.context["form"].fields)
        self.assertTrue("password" in response.context["form"].fields)

        # check to send name and password
        response = self.client.post(
            url, {"name": "anonymous", "password": newmeeting.attendee_password}
        )
        join_url = newmeeting.get_join_url("anonymous", "VIEWER")
        self.assertRedirects(
            response,
            join_url,
            status_code=302,
            target_status_code=200,
            msg_prefix="",
            fetch_redirect_response=False,
        )
        sess = newmeeting.get_current_session()
        self.assertEqual(len(sess.get_viewers()), 1)
        self.assertEqual(sess.get_viewers()[0][1], "anonymous")
        # Authenticated User --> ask for name and attendee_password
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        url = reverse("meeting:join", kwargs={"meeting_id": newmeeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)  # OK: NOT redirect
        self.assertTrue("form" in response.context)
        self.assertFalse("name" in response.context["form"].fields)
        self.assertTrue("password" in response.context["form"].fields)

        # check to send password
        response = self.client.post(
            url,
            {"password": newmeeting.attendee_password},
            # follow=True,
        )
        fullname = (
            self.user2.get_full_name()
            if (self.user2.get_full_name() != "")
            else self.user2.get_username()
        )
        join_url = newmeeting.get_join_url(fullname, "VIEWER", self.user2.get_username())
        self.assertRedirects(
            response,
            join_url,
            status_code=302,
            target_status_code=200,
            msg_prefix="",
            fetch_redirect_response=False,
        )
        # check to send bad password
        response = self.client.post(
            url,
            {"password": "bad password"},
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertTrue(b"Password given is not correct." in response.content)

        # meeting with restricted access
        newmeeting.is_restricted = True
        newmeeting.save()

        # Anonymous user asks to auth
        self.client.logout()
        url = reverse("meeting:join", kwargs={"meeting_id": newmeeting.meeting_id})
        response = self.client.get(url)
        redirect_url = "%s?referrer=%s" % (settings.LOGIN_URL, url)
        self.assertRedirects(
            response,
            redirect_url,
            status_code=302,
            target_status_code=302,
            msg_prefix="",
            fetch_redirect_response=True,
        )

        # Auth user can have access and ask password
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        url = reverse("meeting:join", kwargs={"meeting_id": newmeeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)  # OK: NOT redirect
        self.assertTrue("form" in response.context)
        self.assertFalse("name" in response.context["form"].fields)
        self.assertTrue("password" in response.context["form"].fields)

        # restrict access to group
        ag = AccessGroup.objects.create(code_name="group1", display_name="Group 1")
        newmeeting.restrict_access_to_groups.add(ag)
        newmeeting.save()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)  # PermissionDenied
        self.assertTrue(b"You cannot access to this meeting." in response.content)

        self.user2.owner.accessgroup_set.add(ag)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)  # OK: NOT redirect
        self.assertTrue("form" in response.context)
        self.assertFalse("name" in response.context["form"].fields)
        self.assertTrue("password" in response.context["form"].fields)

        print(" --->  test_meeting_join_get_request of MeetingJoinTestView: OK!")


class MeetingStatusTestView(TestCase):
    """List of meeting status view tests.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        print(" --->  SetUp of MeetingStatusTestView: OK!")

    def test_status_timeout_keeps_the_last_known_state(self):
        """Report an unavailable status without altering the cached running flag."""
        meeting = Meeting.objects.get(name="test")
        Meeting.objects.filter(pk=meeting.pk).update(is_running=True)
        url = reverse("meeting:status", args=(meeting.meeting_id,))
        with (
            patch("pod.meeting.models.TEST_SETTINGS", False),
            patch("pod.meeting.models.requests.get", side_effect=requests.Timeout) as get,
        ):
            response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.SERVICE_UNAVAILABLE)
        self.assertEqual(response.json(), {"status": None})
        self.assertGreater(get.call_args.kwargs["timeout"], 0)
        meeting.refresh_from_db()
        self.assertTrue(meeting.is_running)

    def test_meeting_status_get_request(self):
        self.client = Client()
        # check meeting
        url = reverse("meeting:status", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)  # SuspiciousOperation

        meeting = Meeting.objects.get(name="test")
        self.assertEqual(meeting.is_running, False)
        url = reverse("meeting:status", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertJSONEqual(
            str(response.content, encoding="utf8"), {"status": meeting.is_running}
        )
        meeting.is_running = True
        meeting.save()
        response = self.client.get(url)
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertJSONEqual(
            str(response.content, encoding="utf8"), {"status": meeting.is_running}
        )
        print(" --->  test_meeting_status_get_request of MeetingStatusTestView: OK!")


class MeetingEndTestView(TestCase):
    """List of meeting end view tests.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingEndTestView: OK!")

    def test_end_requires_an_authorized_post(self):
        """Permit an authorized POST and call BBB exactly once."""
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:end", args=(meeting.meeting_id,))
        with patch.object(Meeting, "end", return_value=True) as end:
            self.assertEqual(self.client.post(url).status_code, HTTPStatus.FOUND)
            self.client.force_login(User.objects.get(username="pod2"))
            self.assertEqual(self.client.post(url).status_code, HTTPStatus.FORBIDDEN)
            self.client.force_login(meeting.owner)
            self.assertEqual(
                self.client.get(url).status_code, HTTPStatus.METHOD_NOT_ALLOWED
            )
            end.assert_not_called()

            response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

        self.assertEqual(response.json(), {"end": True, "msg": ""})
        end.assert_called_once()

    def test_end_returns_the_bbb_error_without_retrying(self):
        """Return the BBB error from the first and only attempt."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        url = reverse("meeting:end", args=(meeting.meeting_id,))
        with patch.object(
            Meeting, "end", side_effect=ValueError({"error": "Unavailable"})
        ) as end:
            response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(response.json()["end"])
        self.assertIn("Unavailable", response.json()["msg"])
        end.assert_called_once()

    def test_meeting_action_form_has_a_csrf_token(self):
        """Submit the action with the CSRF token from the meetings page."""
        meeting = Meeting.objects.get(name="test")
        client = Client(enforce_csrf_checks=True)
        client.force_login(meeting.owner)
        url = reverse("meeting:end", args=(meeting.meeting_id,))
        page = client.get(reverse("meeting:my_meetings"))
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertEqual(client.post(url).status_code, HTTPStatus.FORBIDDEN)
        with patch.object(Meeting, "end", return_value=True) as end:
            response = client.post(
                url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}
            )
        self.assertRedirects(
            response, reverse("meeting:my_meetings"), fetch_redirect_response=False
        )
        end.assert_called_once()


class MeetingRecordingTestView(TestCase):
    """List of tests of the views of the internal recordings of a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        meeting = Meeting.objects.create(id=1, name="test_pod1", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.affiliation = "faculty"
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        InternalRecording.objects.create(
            id=1,
            name="test recording1",
            recording_id="d058c39d3dc59d9e9516d95f76eb",
            meeting=meeting,
            site=site,
            owner=user,
        )
        print(" --->  SetUp of MeetingEndTestView: OK!")

    def test_meeting_recordings_get_request(self):
        """Check recordings list of a meeting."""
        self.client = Client()
        # check auth
        url = reverse(
            "meeting:internal_recordings", kwargs={"meeting_id": "slugauhasard"}
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        url = reverse(
            "meeting:internal_recordings", kwargs={"meeting_id": "slugauhasard"}
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right with user2
        meeting = Meeting.objects.get(name="test_pod1")
        url = reverse(
            "meeting:internal_recordings", kwargs={"meeting_id": meeting.meeting_id}
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)  # permission denied

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)  # permission ok

        self.assertEqual(response.context["recordings"], [])

        print(" --->  test_meeting_recordings_get_request of MeetingEndTestView: OK!")

    def test_meeting_delete_internal_recordings_get_request(self):
        self.client = Client()
        # check auth
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={
                "meeting_id": "slugauhasard",
                "recording_id": "slugauhasard",
            },
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth

        # check meeting
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)  # not found

        # check access right with user2
        meeting = Meeting.objects.get(name="test_pod1")
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={
                "meeting_id": meeting.meeting_id,
                "recording_id": "slugauhasard",
            },
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)  # permission denied

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        recording = InternalRecording.objects.get(id=1)
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={
                "meeting_id": meeting.meeting_id,
                "recording_id": recording.recording_id,
            },
        )
        # response = self.client.get(url)

        response = self.client.post(
            url,
            {},
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)

        print(
            " --->  test_meeting_delete_internal_recordings_get_request",
            " of MeetingEndTestView: OK!",
        )


class MeetingGetInfoTestView(TestCase):
    """List of tests for views to get information from a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingEndTestView: OK!")

    def test_meeting_get_info_get_request(self):
        self.client = Client()
        # check auth
        url = reverse("meeting:get_meeting_info", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        url = reverse("meeting:get_meeting_info", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right with user2
        meeting = Meeting.objects.get(name="test")
        url = reverse(
            "meeting:get_meeting_info", kwargs={"meeting_id": meeting.meeting_id}
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)  # permission denied
        response = self.client.get(url, {"format": "html"})
        self.assertEqual(response.status_code, HTTPStatus.FORBIDDEN)

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        with patch.object(
            Meeting, "get_meeting_info", return_value={"meetingName": "test"}
        ):
            response = self.client.get(url, HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"info": {"Meeting name": "test"}, "msg": ""})
        print(" --->  test_meeting_get_info_get_request of MeetingGetInfoTestView: OK!")

    def test_meeting_details_render_statistics_and_attendees(self):
        """Render the configured fields and both kinds of attendee with localized labels."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        url = reverse("meeting:get_meeting_info", args=(meeting.meeting_id,))
        info = {
            "meetingName": meeting.name,
            "hasUserJoined": "true",
            "recording": "false",
            "participantCount": "2",
            "listenerCount": "0",
            "moderatorCount": "1",
            "attendees": {
                "attendee__1": {"fullName": "Camille <guest>", "role": "MODERATOR"},
                "attendee__2": {"fullName": "Morgan", "role": "VIEWER"},
            },
        }

        with patch.object(Meeting, "get_meeting_info", return_value=info):
            response = self.client.get(url, {"format": "html"}, HTTP_ACCEPT_LANGUAGE="en")

        self.assertTemplateUsed(response, "meeting/meeting_details.html")
        self.assertContains(response, "Listener count")
        self.assertEqual(response.context["statistics"][1]["value"], "0")
        self.assertContains(response, "<strong>Yes</strong>", html=True)
        self.assertContains(response, "<strong>No</strong>", html=True)
        self.assertContains(response, "Camille &lt;guest&gt;")
        self.assertContains(response, "Morgan")
        self.assertContains(response, "Moderators")
        self.assertContains(response, "Viewer")

    def test_meeting_details_empty_and_unavailable(self):
        """Handle an empty attendee list and a BBB service failure in the dialog."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        url = reverse("meeting:get_meeting_info", args=(meeting.meeting_id,))

        with patch.object(Meeting, "get_meeting_info", return_value={"attendees": ""}):
            response = self.client.get(url, {"format": "html"}, HTTP_ACCEPT_LANGUAGE="en")
        self.assertContains(
            response,
            '<p class="small mb-0 p-3 meeting-detail-empty">None</p>',
            html=True,
        )

        with patch.object(
            Meeting, "get_meeting_info", side_effect=ValueError({"error": "BBB"})
        ):
            response = self.client.get(url, {"format": "html"})
        self.assertEqual(response.status_code, HTTPStatus.BAD_GATEWAY)


class MeetingEndCallbackTestView(TestCase):
    """List of tests for views to end callback from a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        print(" --->  SetUp of MeetingEndCallbackTestView: OK!")

    def test_meeting_end_callback_get_request(self):
        self.client = Client()
        url = reverse("meeting:end_callback", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)
        meeting = Meeting.objects.get(name="test")
        self.assertEqual(meeting.is_running, False)
        url = reverse("meeting:end_callback", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        meeting1 = Meeting.objects.get(name="test")
        self.assertEqual(meeting1.is_running, False)
        meeting1.is_running = True
        meeting1.save()
        meeting2 = Meeting.objects.get(name="test")
        self.assertEqual(meeting2.is_running, True)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        meeting3 = Meeting.objects.get(name="test")
        self.assertEqual(meeting3.is_running, False)
        msg = "--->  test_meeting_end_callback_get_request"
        msg += "of MeetingEndCallbackTestView: OK!"
        print(msg)


class MeetingInviteTestView(TestCase):
    """List of tests for views to invite users to a meeting.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        Meeting.objects.create(id=1, name="test", owner=user, site=site)
        user.owner.sites.add(Site.objects.get_current())
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of MeetingInviteTestView: OK!")

    def test_meeting_invite_get_request(self):
        self.client = Client()
        # check auth
        url = reverse("meeting:invite", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting
        self.user2 = User.objects.get(username="pod2")
        self.client.force_login(self.user2)
        url = reverse("meeting:invite", kwargs={"meeting_id": "slugauhasard"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right with user2
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:invite", kwargs={"meeting_id": meeting.meeting_id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)  # permission denied

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue("form" in response.context)
        self.assertTrue("emails" in response.context["form"].fields)
        msg = "--->  test_meeting_invite_get_request"
        msg += "of MeetingInviteTestView: OK!"
        print(msg)

    def test_meeting_invite_post_request(self):
        self.client = Client()
        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        meeting = Meeting.objects.get(name="test")
        url = reverse("meeting:invite", kwargs={"meeting_id": meeting.meeting_id})
        emails = "test@univ.fr\n\rtest2@univ.fr, test3@univ-lille.fr test4@univ-lille.fr"
        response = self.client.post(
            url,
            {"emails": emails},
        )
        self.assertRedirects(
            response,
            reverse("meeting:my_meetings"),
            status_code=302,
            target_status_code=200,
            msg_prefix="",
            fetch_redirect_response=True,
        )
        # check if not valid email
        response = self.client.post(url, {"emails": "test@univ"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue("form" in response.context)
        self.assertTrue("emails" in response.context["form"].fields)
        self.assertTrue(response.context["form"].errors)
        # check invalid email after a leading separator, and separators only
        for emails in (", test@univ", ", ;"):
            response = self.client.post(url, {"emails": emails})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors)
        msg = "--->  test_meeting_invite_post_request"
        msg += "of MeetingInviteTestView: OK!"
        print(msg)


class InternalRecordingDeleteTestView(TestCase):
    """List of view tests for deleting an internal recording.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        meeting = Meeting.objects.create(id=1, name="test", owner=user, site=site)
        InternalRecording.objects.create(
            id=1,
            name="test recording1",
            recording_id="d058c39d3dc59d9e9516d95f76eb",
            meeting=meeting,
            site=site,
            owner=user,
        )
        user.owner.sites.add(Site.objects.get_current())
        user.owner.affiliation = "faculty"
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of InternalRecordingDeleteTestView: OK!")

    def test_recording_TestView_get_request_restrict(self):
        """Test the list of internal recordings."""
        self.client = Client()
        meeting = Meeting.objects.get(id=1)
        url = reverse(
            "meeting:internal_recordings", kwargs={"meeting_id": meeting.meeting_id}
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.user = User.objects.get(username="pod2")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertTrue(b"Permission denied" in response.content)

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        self.assertTrue(b"Meeting recordings" in response.content)
        print(
            " --->  test_recording_TestView_get_request_restrict ",
            "of recording_TestView: OK!",
        )

    def test_recording_delete_get_request(self):
        """Test recording delete with Get request."""
        self.client = Client()
        # check auth
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={"meeting_id": "slugauhasard", "recording_id": "idauhasard"},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting / recording
        self.user = User.objects.get(username="pod2")
        self.client.force_login(self.user)
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={"meeting_id": "slugauhasard", "recording_id": "idauhasard"},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right
        meeting = Meeting.objects.get(name="test")
        recording = InternalRecording.objects.get(name="test recording1")
        url = reverse(
            "meeting:delete_internal_recording",
            kwargs={
                "meeting_id": meeting.meeting_id,
                "recording_id": recording.recording_id,
            },
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

        self.user = User.objects.get(username="pod")
        self.client.force_login(self.user)
        response = self.client.get(url)
        # No POST request
        self.assertEqual(response.status_code, 403)

        # With POST, good user, good URL
        response = self.client.post(
            url,
            follow=True,
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)

        print(" --->  test_recording_delete_get_request of RecordingDeleteTestView: OK!")


class InternalRecordingUploadTestView(TestCase):
    """List of view tests for upload to Pod an internal recording.

    Args:
        TestCase (class): test case
    """

    def setUp(self):
        """Set up tests views."""
        site = Site.objects.get(id=1)
        user = User.objects.create(username="pod", password="pod1234pod")
        user.save()
        user2 = User.objects.create(username="pod2", password="pod1234pod")
        user2.save()
        meeting = Meeting.objects.create(id=1, name="test", owner=user, site=site)
        InternalRecording.objects.create(
            id=1,
            name="test recording1",
            recording_id="d058c39d3dc59d9e9516d95f76eb",
            meeting=meeting,
            site=site,
            owner=user,
        )
        user.owner.sites.add(Site.objects.get_current())
        user.owner.affiliation = "faculty"
        user.owner.save()
        user2.owner.sites.add(Site.objects.get_current())
        user2.owner.save()
        print(" --->  SetUp of InternalRecordingUploadTestView: OK!")

    def test_recording_upload_get_request(self):
        """Test recording upload with Get request."""
        self.client = Client()
        # check auth
        url = reverse(
            "meeting:upload_internal_recording_to_pod",
            kwargs={"meeting_id": "slugauhasard", "recording_id": "idauhasard"},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)  # not auth
        # check meeting / recording
        self.user = User.objects.get(username="pod2")
        self.client.force_login(self.user)
        url = reverse(
            "meeting:upload_internal_recording_to_pod",
            kwargs={"meeting_id": "slugauhasard", "recording_id": "idauhasard"},
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

        # check access right
        meeting = Meeting.objects.get(name="test")
        recording = InternalRecording.objects.get(name="test recording1")
        url = reverse(
            "meeting:upload_internal_recording_to_pod",
            kwargs={
                "meeting_id": meeting.meeting_id,
                "recording_id": recording.recording_id,
            },
        )
        # Get Request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_recording_upload_post_request(self):
        """Mark a recording as imported only when the upload succeeds."""
        meeting = Meeting.objects.get(name="test")
        self.client.force_login(meeting.owner)
        recording_id = "bbb-recording-to-import"
        recording_name = "Recording to import"
        source_url = "https://bbb.example.test/video.mp4"
        bbb_response = {
            "recordings": {
                "recording": {
                    "recordID": recording_id,
                    "meetingID": meeting.meeting_id,
                    "name": recording_name,
                    "state": "published",
                    "startTime": "1760000000000",
                    "endTime": "1760000100000",
                    "playback": {"format": {"type": "video", "url": source_url}},
                }
            }
        }
        url = reverse(
            "meeting:upload_internal_recording_to_pod",
            args=[meeting.meeting_id, recording_id],
        )
        form_data = {"recording_name": recording_name}

        with (
            TemporaryDirectory() as media_root,
            self.settings(MEDIA_ROOT=media_root),
            patch.object(Meeting, "get_recording", return_value=bbb_response),
            patch.object(Meeting, "get_recordings", return_value=bbb_response),
            patch.object(
                views,
                "manage_download",
                side_effect=[ValueError("Download failed"), source_url, source_url],
            ) as download,
            patch.object(
                views,
                "save_video",
                side_effect=[ValueError("Video creation failed"), None],
            ) as save_video,
        ):
            for error in ("Download failed", "Video creation failed"):
                with self.subTest(error=error):
                    response = self.client.post(url, form_data, follow=True)
                    self.assertContains(response, error)
                    self.assertNotContains(response, "Video file already uploaded to Pod")
                    recording = InternalRecording.objects.get(
                        meeting=meeting, recording_id=recording_id
                    )
                    self.assertIsNone(recording.uploaded_to_pod_by)
                    self.assertEqual(recording.source_url, "")

            response = self.client.post(url, form_data, follow=True)
            self.assertContains(response, "Video file already uploaded to Pod")
            recording = InternalRecording.objects.get(
                meeting=meeting, recording_id=recording_id
            )
            self.assertEqual(recording.uploaded_to_pod_by, meeting.owner)
            self.assertEqual(recording.source_url, source_url)

            download.side_effect = ValueError("Download failed")
            response = self.client.post(url, form_data, follow=True)
            self.assertContains(response, "Download failed")
            self.assertContains(response, "Video file already uploaded to Pod")
            recording.refresh_from_db()
            self.assertEqual(recording.uploaded_to_pod_by, meeting.owner)
            self.assertEqual(recording.source_url, source_url)
            self.assertEqual(save_video.call_count, 2)
