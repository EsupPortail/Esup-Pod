"""Esup-Pod - Test Obsolete videos.

Test with `python manage.py test pod.video.tests.test_obsolescence  --settings=pod.main.test_settings`
"""

import os
import tempfile
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sites.models import Site
from django.test import RequestFactory, TestCase, override_settings, SimpleTestCase
from django.utils.translation import gettext as _

from pod.authentication.models import Owner

from ..models import Type, Video, VideoToDelete
from ..utils import archive_pack, check_csv_header, read_archived_csv

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from pod.video.management.commands.arch_launcher import Command
from pod.video.utils import upload_zip_to_ftp

from datetime import date, datetime, timedelta
from pod.video.utils import VideoMetadatas
from unittest.mock import MagicMock, patch

DEFAULT_YEAR_DATE_DELETE = getattr(settings, "DEFAULT_YEAR_DATE_DELETE", 2)
ARCHIVE_OWNER_USERNAME = getattr(settings, "ARCHIVE_OWNER_USERNAME", "archive")


class ObsolescenceTestCase(TestCase):
    """Test the Obsolete videos."""

    fixtures = [
        "initial_data.json",
    ]

    def setUp(self):
        """Set up."""
        site = Site.objects.get(id=1)
        user = User.objects.create(
            username="pod", password="pod1234pod", email="pod@univ.fr"
        )

        user_faculty = User.objects.create(
            username="pod_faculty", password="pod1234pod", email="pod@univ.fr"
        )

        owner, owner_created = Owner.objects.get_or_create(user=user_faculty)
        owner.auth_type = "CAS"
        owner.affiliation = "faculty"
        owner.save()

        user1 = User.objects.create(
            username="pod1", password="pod1234pod", email="pod@univ.fr"
        )
        user2 = User.objects.create(
            username="pod2", password="pod1234pod", email="pod@univ.fr"
        )
        user3 = User.objects.create(
            username="pod3", password="pod1234pod", email="pod@univ.fr"
        )
        user4 = User.objects.create(
            username="pod4", password="pod1234pod", email="pod@univ.fr"
        )

        # Video 1
        Video.objects.create(
            title="Video_default",
            owner=user,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )

        # Video 2
        Video.objects.create(
            title="Video_faculty_with_accomodation_year",
            owner=user_faculty,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )

        # pour les 3 vidéos suivantes, la date n'est pas changée à la création
        # car l'affiliation du prop n'est pas dans ACCOMMODATION_YEARS

        # Video 3
        Video.objects.create(
            title="Video1_60",
            owner=user1,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        # Video 4
        Video.objects.create(
            title="Video2_30",
            owner=user2,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        # Video 5
        Video.objects.create(
            title="Video3_7",
            owner=user3,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )

        video60 = Video.objects.get(pk=3)
        video60.date_delete = date.today() + timedelta(days=60)
        video60.save(update_fields=["date_delete"])

        video30 = Video.objects.get(pk=4)
        video30.date_delete = date.today() + timedelta(days=30)
        video30.save(update_fields=["date_delete"])

        video7 = Video.objects.get(pk=5)
        video7.date_delete = date.today() + timedelta(days=7)
        video7.save(update_fields=["date_delete"])

        # Video 6
        vid6 = Video.objects.create(
            title="Video_to_archive",
            owner=user_faculty,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        # Modify the date after creation to ensure it is correct
        vid6.date_delete = date.today() - timedelta(days=1)
        vid6.is_draft = False
        vid6.save()

        # Video 7
        vid7 = Video.objects.create(
            title="Video_to_delete",
            owner=user4,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        vid7.date_delete = date.today() - timedelta(days=1)
        vid7.save(update_fields=["date_delete"])

        for vid in Video.objects.all():
            vid.sites.add(site)

        print(" --->  SetUp of ObsolescenceTestCase: OK!")

    @override_settings(ACCOMMODATION_YEARS={"faculty": 1})
    def test_check_video_date_delete(self) -> None:
        """Check that the videos deletion date complies with the settings."""
        ACCOMMODATION_YEARS = getattr(settings, "ACCOMMODATION_YEARS", {"faculty": 1})
        video1 = Video.objects.get(id=1)
        date1 = date.today() + timedelta(days=DEFAULT_YEAR_DATE_DELETE * 365)
        self.assertEqual(video1.date_delete, date1)

        user_faculty = User.objects.get(username="pod_faculty")
        video2 = Video.objects.create(
            title="faculty_video",
            owner=user_faculty,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        owner_affiliation = video2.owner.owner.affiliation
        self.assertEqual(owner_affiliation, "faculty")
        date2 = date.today() + timedelta(
            days=ACCOMMODATION_YEARS[owner_affiliation] * 365
        )
        self.assertEqual(video2.date_delete, date2)

        print("--->  check_video_date_delete of ObsolescenceTestCase: OK")

    def test_notify_user_obsolete_video(self):
        """Check user notification of obsolete video."""
        from pod.video.management.commands import check_obsolete_videos

        cmd = check_obsolete_videos.Command()
        # kwargs for your command -- lets you override stuff for testing...
        # opts = {}
        video60 = Video.objects.get(id=3)
        mail = cmd.notify_user(video60, 60)
        self.assertEqual(mail, 1)
        print("--->  test_notify_user_obsolete_video of \
            ObsolescenceTestCase: OK")

    def test_obsolete_video(self):
        """Check that videos with deletion date in 7,30 and 60 days will be notified."""
        from pod.video.management.commands import check_obsolete_videos

        cmd = check_obsolete_videos.Command()
        # kwargs for your command -- lets you override stuff for testing...
        # opts = {}
        list_video = cmd.get_video_treatment_and_notify_user()
        video60 = Video.objects.get(id=3)
        self.assertEqual(video60.title, "Video1_60")
        video30 = Video.objects.get(id=4)
        self.assertEqual(video30.title, "Video2_30")
        video7 = Video.objects.get(id=5)
        self.assertEqual(video7.title, "Video3_7")

        self.assertTrue(video60 in list_video["other"]["60"])
        self.assertTrue(video30 in list_video["other"]["30"])
        self.assertTrue(video7 in list_video["other"]["7"])
        print("--->  test_obsolete_video of ObsolescenceTestCase: OK")

    @override_settings(POD_ARCHIVE_AFFILIATION=["faculty"])
    def test_delete_obsolete_video(self):
        """Check that obsolete videos are deleted."""
        from pod.video.management.commands import check_obsolete_videos

        cmd = check_obsolete_videos.Command()
        # kwargs for your command -- lets you override stuff for testing...
        # opts = {}
        video_to_archive = Video.objects.get(id=6)
        self.assertEqual(video_to_archive.title, "Video_to_archive")

        video_to_delete = Video.objects.get(id=7)
        self.assertEqual(video_to_delete.title, "Video_to_delete")
        title2 = "%s - %s" % (video_to_delete.id, video_to_delete.title)

        (
            list_video_to_delete,
            list_video_to_archive,
        ) = cmd.get_video_archived_deleted_treatment()

        self.assertTrue(title2 in list_video_to_delete["other"]["0"])
        self.assertTrue(video_to_archive in list_video_to_archive["other"]["0"])

        # Check that the archived video has been really archived
        video_to_archive = Video.objects.get(id=6)
        archive_user, created = User.objects.get_or_create(
            username=ARCHIVE_OWNER_USERNAME,
        )
        self.assertTrue(_("Archived") in video_to_archive.title)
        self.assertTrue(video_to_archive.is_draft)
        self.assertTrue(video_to_archive.owner == archive_user)

        vid_delete = VideoToDelete.objects.get(date_deletion=video_to_archive.date_delete)
        self.assertTrue(video_to_archive in vid_delete.video.all())

        # Check that the deleted video has been permanently deleted
        self.assertEqual(Video.objects.filter(id=7).count(), 0)

        # Check that csv file has been created
        file1 = "%s/%s.csv" % (settings.LOG_DIRECTORY, "deleted")
        self.assertTrue(os.path.isfile(file1))
        file2 = "%s/%s.csv" % (settings.LOG_DIRECTORY, "archived")
        self.assertTrue(os.path.isfile(file2))

        fd = open(file1, "r")
        n = 0
        while fd.readline():
            n += 1
        fd.close()
        self.assertEqual(n, 2)

        fd = open(file2, "r")
        n = 0
        while fd.readline():
            n += 1
        fd.close()
        self.assertEqual(n, 2)

        print("--->  test_delete_obsolete_video of ObsolescenceTestCase: OK")

    def tearDown(self):
        """Cleanup all created stuffs."""
        try:
            os.remove("%s/%s.csv" % (settings.LOG_DIRECTORY, "deleted"))
            os.remove("%s/%s.csv" % (settings.LOG_DIRECTORY, "archived"))
        except FileNotFoundError:
            pass


class ValidFormRespitTestCase(TestCase):

    fixtures = [
        "initial_data.json",
    ]

    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username="testuser", password="password123")
        self.user.owner.affiliation = "faculty"
        self.user.owner.save()

        self.video1 = Video.objects.create(
            title="Video_to_delete",
            owner=self.user,
            video="test.mp4",
            type=Type.objects.get(id=1),
        )
        self.archive_user, created = User.objects.get_or_create(
            username=ARCHIVE_OWNER_USERNAME,
        )

    @override_settings(POD_ARCHIVE_AFFILIATION=["faculty"])
    def test_archive_action(self):
        """Test archive option in the form"""
        # Connect the user
        self.client.force_login(self.user)

        # Simulates the submission of the form with archive action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Archive"},
            follow=True,
        )
        self.assertContains(
            response, _("This video is not approaching its obsolescence date.")
        )

        self.video1.date_delete = date.today() + timedelta(days=30)
        self.video1.save(update_fields=["date_delete"])

        # Simulates the submission of the form with extend action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Archive"},
            follow=True,
        )
        from pod.video.utils import is_archiving_authorized

        print("is_archiving_authorized = %s" % is_archiving_authorized(self.video1))
        self.assertContains(response, _("Are you sure you want to archive this video?"))

        print("--->  test_archive_action of ValidFormRespitTestCase: OK")

    @override_settings(POD_ARCHIVE_AFFILIATION=["faculty"])
    def test_archive_option_hidden_if_user_not_authorized(self):
        """Test archive option is hidden when user affiliation is not allowed."""
        self.video1.date_delete = date.today() + timedelta(days=50)
        self.video1.save()

        self.user.owner.affiliation = "student"
        self.user.owner.save()
        self.client.force_login(self.user)

        response = self.client.get(f"/video/respite/{self.video1.slug}/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'value="Archive"')

    @override_settings(POD_ARCHIVE_AFFILIATION=["faculty"])
    def test_archive_action_forbidden_if_user_not_authorized(self):
        """Test archive action returns bad request when user is not allowed."""
        self.user.owner.affiliation = "student"
        self.user.owner.save()
        self.client.force_login(self.user)

        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Archive"},
            follow=True,
        )
        self.assertContains(
            response, _("This video is not approaching its obsolescence date.")
        )

        self.video1.date_delete = date.today() + timedelta(days=30)
        self.video1.save(update_fields=["date_delete"])
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Archive"},
            follow=True,
        )
        self.assertContains(response, _("This action is forbidden."))

    @override_settings(PROLONGATION_GRANTED=True)
    def test_extend_action(self):
        """Test extend option in the form"""
        ACCOMMODATION_YEARS = getattr(settings, "ACCOMMODATION_YEARS", {"faculty": 1})
        add_year = self.video1.get_date_delete_for_affiliation(ACCOMMODATION_YEARS)
        date1 = date.today() + timedelta(days=add_year * 365)
        self.assertEqual(self.video1.date_delete, date1)

        # Connect the user
        self.client.force_login(self.user)

        # Simulates the submission of the form with extend action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Extend"},
            follow=True,
        )
        self.assertContains(
            response, _("This video is not approaching its obsolescence date.")
        )

        self.video1.date_delete = date.today() + timedelta(days=30)
        self.video1.save(update_fields=["date_delete"])

        # Simulates the submission of the form with extend action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Extend"},
            follow=True,
        )
        self.assertContains(
            response, _("Are you sure to want to extend this video life span?")
        )

        print("--->  test_extend_action of ValidFormRespitTestCase: OK")

    def test_delete_action(self):
        """Test delete option in the form"""
        # Connect the user
        self.client.force_login(self.user)

        # Simulates the submission of the form with delete action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Delete"},
            follow=True,
        )
        self.assertContains(
            response, _("This video is not approaching its obsolescence date.")
        )

        self.video1.date_delete = date.today() + timedelta(days=30)
        self.video1.save(update_fields=["date_delete"])

        # Simulates the submission of the form with delete action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Delete"},
            follow=True,
        )

        self.assertContains(
            response, _("You cannot delete a media that is being encoded.")
        )

        print("--->  test_delete_action of ValidFormRespitTestCase: OK")

    def test_anonymous_action(self):
        """Test do respite actions when user is not connected."""
        # Simulates the submission of the form with delete action
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Archive"},
            follow=True,
        )
        self.assertContains(response, _("You are not logged in. Please log in first."))
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Extend"},
            follow=True,
        )
        self.assertContains(response, _("You are not logged in. Please log in first."))
        response = self.client.post(
            f"/video/valid/form/respite/{self.video1.slug}/",
            {"action": "Delete"},
            follow=True,
        )
        self.assertContains(response, _("You are not logged in. Please log in first."))
        print("--->  test_anonymous_action of ValidFormRespitTestCase: OK")

    @patch("pod.video.views.ENABLE_PAGE_OBSO_MAIL", True)
    def test_go_prolong_action(self):
        """Test extend confirmation by the form"""
        self.video1.date_delete = date.today() + timedelta(days=50)
        self.video1.save(update_fields=["date_delete"])

        # Connect the user
        self.client.force_login(self.user)

        response = self.client.post(f"/video/go/prolong/{self.video1.slug}/")
        self.assertEqual(response.get("Location"), f"/video/{self.video1.slug}/")
        vid = Video.objects.get(id=1)

        self.assertEqual(vid.date_delete, date.today() + timedelta(days=365 + 50))

        print("--->  test_go_prolong_action of ValidFormRespitTestCase: OK")

    @patch("pod.video.views.ENABLE_PAGE_OBSO_MAIL", True)
    @override_settings(POD_ARCHIVE_AFFILIATION=["faculty"])
    def test_go_archive_action(self):
        """Test archive confirmation by the form"""
        self.video1.date_delete = date.today() + timedelta(days=50)
        self.video1.save(update_fields=["date_delete"])

        self.assertEqual(self.video1.owner, self.user)
        # Connect the user
        self.client.force_login(self.user)

        response = self.client.post(f"/video/go/archive/{self.video1.slug}/")
        self.assertEqual(response.get("Location"), "/video/dashboard/")
        vid = Video.objects.get(id=1)
        self.assertEqual(vid.owner, self.archive_user)

        print("--->  test_go_archive_action of ValidFormRespitTestCase: OK")

    def test_check_csv_header_action(self):
        """Test check_csv_header in utils.py directly"""
        initial_content = "col1;col2\nvalue1;value2\n"

        with tempfile.NamedTemporaryFile(mode="w+", delete=False) as tmp:
            tmp.write(initial_content)
            tmp_path = tmp.name

        check_csv_header(tmp_path, ["col1", "col2", "col3"])

        with open(tmp_path, "r") as f:
            first_line = f.readline()

        self.assertEqual(first_line, "col1;col2;col3\n")

    def test_read_csv_action(self):
        """Test read_archived_csv in utils.py directly"""
        csv_content = "2024-01-01;John Doe;john@example.com;Affil;Estab;123;Title;url;type;2024-01-02\n"

        with tempfile.NamedTemporaryFile(
            mode="w+", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(csv_content)
            tmp_path = tmp.name

        with patch("pod.video.utils.ARCHIVE_CSV", tmp_path):
            result = read_archived_csv()

        self.assertIn("123", result)
        self.assertEqual(result["123"]["User name"], "John Doe")

    @patch("pod.video.utils.move_video_to_archive")
    @patch("pod.video.utils.copy_archive_to")
    @patch("pod.video.utils.export_complement")
    @patch("pod.video.utils.store_as_dublincore")
    @patch("pod.video.utils.os.makedirs")
    def test_archive_pack_move_and_real_mode(
        self,
        mock_makedirs,
        mock_store_dc,
        mock_export,
        mock_copy_archive,
        mock_move_archive,
    ):
        archive_pack("/tmp/test", "John", self.video1, only_copy=False, dry_mode=False)

        # ✅ Folder created
        mock_makedirs.assert_called_once_with("/tmp/test", exist_ok=True)

        # ✅ Dublincore generated with object
        mock_store_dc.assert_called_once_with(self.video1, "/tmp/test", "John")

        # ✅ Move called with object
        mock_export.assert_any_call("/tmp/test", "Video", [self.video1], False)

        # Check if dry_mode=False is well spread everywhere
        for call in mock_export.call_args_list:
            self.assertFalse(call.args[-1])

        # ❌ No copy
        mock_copy_archive.assert_not_called()

        # ✅ Move called with object
        mock_move_archive.assert_called_once_with("/tmp/test", self.video1, False)

    def tearDown(self):
        """Cleanup all created stuffs."""
        try:
            os.remove("%s/%s.csv" % (settings.LOG_DIRECTORY, "archived"))
        except FileNotFoundError:
            pass


class TestSendZip (SimpleTestCase):
    """Send and upload zip test class"""

    def setUp(self):
        """Init before each test."""
        # Paramètres communs
        self.file_path = "/tmp/archive.zip"
        self.sftp_host = "sftp.example.com"
        self.sftp_user = "test_user"
        self.sftp_password = "test_password"
        self.remote_dir = "/uploads"

        # Preparing STFP Mocks
        self.transport_patcher = patch(
            "pod.video.management.commands.arch_launcher.paramiko.Transport"
        )
        self.mock_transport_class = self.transport_patcher.start()
        self.addCleanup(self.transport_patcher.stop)

        self.mock_transport = MagicMock()
        self.mock_transport_class.return_value = self.mock_transport

        self.sftp_patcher = patch(
            "pod.video.management.commands.arch_launcher.paramiko.SFTPClient"
        )
        self.mock_sftp_client_class = self.sftp_patcher.start()
        self.addCleanup(self.sftp_patcher.stop)

        self.mock_sftp = MagicMock()
        self.mock_sftp_client_class.from_transport.return_value = (
            self.mock_sftp
        )

        self.command = Command()

        # Preparing temp ZIP files
        self.temp_dir = TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.ftp_file_path = Path(self.temp_dir.name) / "archive.zip"
        self.file_content = b"Fake content of ZIP file"
        self.ftp_file_path.write_bytes(self.file_content)

        # Preparing SFTP Mock
        self.ftp_patcher = patch("pod.video.utils.FTP")
        self.mock_ftp_class = self.ftp_patcher.start()
        self.addCleanup(self.ftp_patcher.stop)

        self.mock_ftp = MagicMock()
        self.mock_ftp_class.return_value.__enter__.return_value = (
            self.mock_ftp
        )

    def tearDown(self):
        """Cleaning up after each test."""
        # Clean by addCleanup().
        pass

    def test_send_zip_success(self):
        """Check FTP Sending success"""
        self.command.send_zip(
            self.file_path,
            self.sftp_host,
            self.sftp_user,
            self.sftp_password,
            self.remote_dir,
        )

        self.mock_transport_class.assert_called_once_with(
            (self.sftp_host, 22)
        )

        self.mock_transport.connect.assert_called_once_with(
            username=self.sftp_user,
            password=self.sftp_password,
        )

        self.mock_sftp_client_class.from_transport.assert_called_once_with(
            self.mock_transport
        )

        self.mock_sftp.put.assert_called_once_with(
            self.file_path,
            "/uploads/archive.zip",
        )

        self.mock_sftp.close.assert_called_once()
        self.mock_transport.close.assert_called_once()

    def test_send_zip_closes_connections_on_error(self):
        """Check SFTP Close in case of error"""
        self.mock_sftp.put.side_effect = OSError("Transfer Error")

        with self.assertRaises(OSError):
            self.command.send_zip(
                self.file_path,
                self.sftp_host,
                self.sftp_user,
                self.sftp_password,
                self.remote_dir,
            )

        self.mock_sftp.close.assert_called_once()
        self.mock_transport.close.assert_called_once()

    def test_upload_zip_to_ftp_success(self):
        """Check sending of a ZIP file by FTP."""

        # Catch file content during storbinary() call
        def verifier_transfert(command, file):
            self.assertEqual(command, "STORE archive.zip")
            self.assertEqual(file.read(), self.file_content)

        self.mock_ftp.storbinary.side_effect = verifier_transfert

        upload_zip_to_ftp(
            str(self.ftp_file_path),
            self.sftp_host,
            self.sftp_user,
            self.sftp_password,
            self.remote_dir,
        )

        # Check FTP Connection
        self.mock_ftp_class.assert_called_once_with(self.sftp_host)

        # Check Auth
        self.mock_ftp.login.assert_called_once_with(
            self.sftp_user,
            self.sftp_password,
        )

        # Check Remote dir
        self.mock_ftp.cwd.assert_called_once_with(self.remote_dir)

        # Check file tranfer
        self.mock_ftp.storbinary.assert_called_once_with(
            "STORE archive.zip",
            self.mock_ftp.storbinary.call_args.args[1],
        )

        # Check FTP close connection
        self.mock_ftp_class.return_value.__exit__.assert_called_once()

    def test_upload_zip_to_ftp_file_not_found(self):
        """Check error if the file is missing."""
        missing_file = Path(self.temp_dir.name) / "inexistant.zip"

        with self.assertRaises(FileNotFoundError):
            upload_zip_to_ftp(
                str(missing_file),
                self.sftp_host,
                self.sftp_user,
                self.sftp_password,
                self.remote_dir,
            )

        self.mock_ftp_class.assert_not_called()

    def test_upload_zip_to_ftp_invalid_extension(self):
        """Check if this is not a zip file."""
        invalid_file = Path(self.temp_dir.name) / "archive.txt"
        invalid_file.write_text("Test content")

        with self.assertRaisesRegex(
                ValueError,
                "The file must be a ZIP file",
        ):
            upload_zip_to_ftp(
                str(invalid_file),
                self.sftp_host,
                self.sftp_user,
                self.sftp_password,
                self.remote_dir,
            )

        self.mock_ftp_class.assert_not_called()


class VideoMetadatasTestCase(TestCase):
    """Test VideoMetadatas.get_video_data."""

    def setUp(self):
        self.video = MagicMock()

        self.video.id = 123
        self.video.title = "Test video"
        self.video.get_viewcount.side_effect = [1500, 500]
        self.video.is_draft = False
        self.video.is_restricted = False

        self.video.date_added = datetime.now() - timedelta(days=10)
        self.video.date_delete = None
        self.video.description = "Description de test"
        self.video.duration = 3600
        self.video.type = "VIDEO"

        self.video.owner.username = "test_user"
        self.video.additional_owners.all.return_value = [
            "owner2",
            "owner3",
        ]

        self.metadata = VideoMetadatas()

    @patch("pod.video.utils.Channel.objects.filter", return_value=[])
    @patch("pod.video.utils.Playlist.objects.filter")
    @patch("pod.video.utils.Comment.objects.filter", return_value=[])
    @patch("pod.video.utils.Discipline.objects.filter", return_value=[])
    @patch("pod.video.utils.Theme.objects.filter", return_value=[])
    @patch("pod.video.utils.Category.objects.filter", return_value=[])
    def test_get_video_data(
            self,
            mock_category,
            mock_theme,
            mock_discipline,
            mock_comment,
            mock_playlist,
            mock_channel,
    ):
        """Test all metadata returned by get_video_data."""

        # Favorites
        favorites = MagicMock()
        favorites.filter.return_value.distinct.return_value = [
            "favorite1",
            "favorite2",
        ]
        mock_playlist.return_value = favorites

        result = self.metadata.get_video_data(self.video)

        # Basic information
        self.assertEqual(result["id"], 123)
        self.assertEqual(result["title"], "Test video")
        self.assertEqual(result["view_count"], 1500)
        self.assertEqual(result["view_count_year"], 500)

        # Video status
        self.assertFalse(result["is_draft"])
        self.assertFalse(result["is_restricted"])

        # Dates
        self.assertEqual(result["days_on_platform"], 10)
        self.assertIsNone(result["date_delete"])

        # Description and duration
        self.assertEqual(result["description"], "Description de test")
        self.assertEqual(result["duration"], 3600)

        # Relations
        self.assertEqual(result["channels"], [])
        self.assertEqual(result["disciplines"], [])
        self.assertEqual(result["themes"], [])
        self.assertEqual(result["categories"], [])

        # Favorites and comments
        self.assertEqual(result["nb_fav"], 2)
        self.assertEqual(result["nb_comment"], 0)

        # Type and owners
        self.assertEqual(result["type"], "VIDEO")
        self.assertEqual(result["owner"], "test_user")
        self.assertEqual(
            result["additional_owners"],
            ["owner2", "owner3"],
        )

        # Check method calls
        self.video.get_viewcount.assert_any_call()
        self.video.get_viewcount.assert_any_call(365)

        mock_channel.assert_called_once_with(video=self.video)
        mock_comment.assert_called_once_with(video=self.video)
        mock_discipline.assert_called_once_with(video=self.video)
        mock_theme.assert_called_once_with(video=self.video)
        mock_category.assert_called_once_with(video=self.video)

        mock_playlist.assert_called_once_with(name__exact="Favorites")
