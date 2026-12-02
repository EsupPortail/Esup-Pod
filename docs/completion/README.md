# Completion: Overview

The **Completion** application extends the Esup-Pod video ecosystem by providing advanced metadata, documents, overlays, and automated enrichment capabilities.

## Key Features

| Feature           | Description                                                                     |
| :---------------- | :------------------------------------------------------------------------------ |
| **Documents**     | Attach additional documents (PDFs, slides, etc.) directly to a video.           |
| **Contributors**  | Manage individuals (speakers, directors, etc.) involved in video production.    |
| **Contributions** | Link contributors to specific videos with distinct roles (author, director, etc.). |
| **Speakers**      | People appearing in a video (speaker, actor, voice-over). Needs `USE_SPEAKER=True`. |
| **Overlays**      | Add contextual time-based overlays (pop-ups, links) on top of the video player. |

## Data Models

| Model            | Role                                                                                  |
| :--------------- | :------------------------------------------------------------------------------------ |
| **Contributor**  | Represents an individual (name, email, organization) participating in a video.        |
| **Contribution** | Association between a Video and a Contributor, including the specific role.           |
| **Speaker**      | Represents a person appearing in a video (first name, last name).                     |
| **VideoSpeaker** | Association between a Video and a Speaker, with a role and a job title.              |
| **Role**         | Configurable role, with a `category` (`contributor` or `speaker`).                    |
| **Document**     | An auxiliary file attached to a video for viewers to download.                        |
| **Overlay**      | Content displayed at specific timestamps (`time_start` to `time_end`) over the video. |

## API Endpoints

| Method   | Endpoint              | Description                                        |
| :------- | :-------------------- | :------------------------------------------------- |
| **GET**  | `/api/contributors/`  | List all contributors (filterable).                |
| **POST** | `/api/contributors/`  | Create a new contributor profile.                  |
| **GET**  | `/api/contributions/` | List video contributions (filterable by video_id). |
| **POST** | `/api/contributions/` | Add a new contribution to a video.                 |
| **GET**  | `/api/speakers/`      | List speakers (searchable). Module `USE_SPEAKER`.  |
| **POST** | `/api/speakers/`      | Create a speaker (superusers only).                |
| **GET**  | `/api/video-speakers/` | List speakers of the videos you can see.          |
| **POST** | `/api/video-speakers/` | Add a speaker to a video (owner/co-owner).         |
| **GET**  | `/api/documents/`     | List attached documents (filterable by video_id).  |
| **POST** | `/api/documents/`     | Upload a document to a video.                      |
| **GET**  | `/api/overlays/`      | List overlays for videos (filterable by video_id). |
| **POST** | `/api/overlays/`      | Create a new time-based overlay for a video.       |

## Further Reading

- ➡️ **[Technical Details & Configuration](details.md)**: Models, signals, permissions, serializer behavior, and settings.
- ⬅️ **[Back to Index](../README.md)**
