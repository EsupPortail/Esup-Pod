"""Esup-Pod -
Migration des intervenants webtv -> Pod (Speakers -> Speakers).

Ze4fg_speaker devient un Speaker, Ze4fg_speakerfunction fournit son
job_title (tronqué à 200 caractères : ~4% des descriptions webtv dépassent
la limite du modèle), et Ze4fg_video_speaker crée les VideoSpeaker
(role="speaker") reliant Speaker et Video.
"""

from html import unescape

from django.db import connections, transaction

from src.apps.completion.models import Role, Speaker, VideoSpeaker
from src.apps.migration.models import CompletionMapping, VideoMapping


def _ensure_speaker_role():
    """Makes sure the 'speaker' role exists and belongs to the speaker category."""
    Role.objects.update_or_create(
        code="speaker",
        defaults={"label": "Speaker", "category": Role.Category.SPEAKER},
    )


def _migrate_speakers(self, speakers, speaker_mapping):
    """Migration helper."""
    created = 0
    errors = 0

    for old_id, firstname, lastname in speakers:

        # skip si déjà migré
        if old_id in speaker_mapping:
            continue

        try:
            with transaction.atomic():
                speaker = Speaker.objects.create(
                    first_name=(firstname or "")[:200],
                    last_name=(lastname or "")[:200],
                )

                CompletionMapping.objects.create(
                    old_id=old_id,
                    new_id=speaker.id,
                )

                speaker_mapping[old_id] = speaker.id
                created += 1

        except Exception as e:
            errors += 1
            self.stdout.write(self.style.ERROR(f"Error creating speaker {old_id}: {e}"))

    return created, errors


def _build_function_mapping(functions, speaker_mapping):
    """Migration helper."""
    function_mapping = {}

    for old_id, description, old_speaker_id in functions:
        speaker_id = speaker_mapping.get(old_speaker_id)

        if not speaker_id:
            continue

        function_mapping[old_id] = {
            "speaker_id": speaker_id,
            "job_title": unescape(description or "")[:200],
        }

    return function_mapping


def _migrate_video_speakers(self, links, function_mapping, video_mapping):
    """Migration helper."""
    created = skipped = errors = 0

    for old_video_id, old_function_id in links:

        new_video_id = video_mapping.get(old_video_id)
        data = function_mapping.get(old_function_id)

        if not new_video_id or not data:
            skipped += 1
            continue

        try:
            with transaction.atomic():
                _, created_flag = VideoSpeaker.objects.get_or_create(
                    video_id=new_video_id,
                    speaker_id=data["speaker_id"],
                    role_id="speaker",
                    defaults={
                        "job_title": data["job_title"],
                    },
                )

                if created_flag:
                    created += 1

        except Exception as e:
            errors += 1
            self.stdout.write(
                self.style.ERROR(
                    f"Error creating video speaker video={old_video_id} function={old_function_id}: {e}"
                )
            )

    return created, skipped, errors


def speakerMigrate(self, *args, **kwargs):
    """Migration helper."""
    limit = kwargs.get("limit", 0)

    video_mapping = {m.old_id: m.new_id for m in VideoMapping.objects.all()}
    speaker_mapping = {m.old_id: m.new_id for m in CompletionMapping.objects.all()}

    self.stdout.write(f"Videos mapped: {len(video_mapping)}")
    self.stdout.write(f"Speakers already mapped: {len(speaker_mapping)}")

    _ensure_speaker_role()

    # -------------------------
    # 1. SPEAKERS -> SPEAKERS
    # -------------------------
    with connections["webtv"].cursor() as cursor:
        query = "SELECT id, firstname, lastname FROM Ze4fg_speaker"
        if limit > 0:
            query += f" LIMIT {limit}"
        cursor.execute(query)
        speakers = cursor.fetchall()

    created_speakers, speaker_errors = _migrate_speakers(
        self, speakers, speaker_mapping
    )
    self.stdout.write(f"{created_speakers} speakers created")

    # -------------------------
    # 2. SPEAKERFUNCTION -> META INFOS
    # -------------------------
    with connections["webtv"].cursor() as cursor:
        cursor.execute("SELECT id, description, speaker_id FROM Ze4fg_speakerfunction")
        functions = cursor.fetchall()

    function_mapping = _build_function_mapping(functions, speaker_mapping)

    # -------------------------
    # 3. VIDEO SPEAKER -> VIDEO SPEAKER
    # -------------------------
    with connections["webtv"].cursor() as cursor:
        cursor.execute("SELECT video_id, speakerfunction_id FROM Ze4fg_video_speaker")
        links = cursor.fetchall()

    created, skipped, link_errors = _migrate_video_speakers(
        self, links, function_mapping, video_mapping
    )

    self.stdout.write(
        self.style.SUCCESS(
            f"Finished — {created_speakers} speakers, "
            f"{created} video speakers created, "
            f"{skipped} ignored, "
            f"{speaker_errors + link_errors} errors"
        )
    )
