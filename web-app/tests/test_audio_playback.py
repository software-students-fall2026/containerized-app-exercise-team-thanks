"""tests for original audio playback"""

from bson import ObjectId
from app import app, db


def test_audio_required_login():
    """checks if login is needed for audio"""
    response = app.test_client().get(f"/sounds/{ObjectId()}/audio")
    assert response.status_code == 302


def test_audio_invalid_id(client):
    """checks what happens with an invalid id"""
    response = client.get("/sounds/invalid-id/audio")

    assert response.status_code == 404


def test_audio_sound_not_found(client):
    """checks when the sound doesnt exist"""
    sound_id = ObjectId()

    response = client.get(f"/sounds/{sound_id}/audio")

    assert response.status_code == 404


def test_audio_missing_file(client, user_id):
    """checks when the audio file is missing"""
    sound_id = ObjectId()

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Test Sound",
            "audio_file_id": None,
        }
    )
    response = client.get(f"/sounds/{sound_id}/audio")

    assert response.status_code == 404


def test_audio_other_user(client):
    """checks if another user can access the audio"""
    sound_id = ObjectId()

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": str(ObjectId()),
            "name": "Private Sound",
            "audio_file_id": ObjectId(),
        }
    )

    response = client.get(f"/sounds/{sound_id}/audio")

    assert response.status_code == 404


def test_audio_playback_success(client, user_id, audio_fs):
    """checks if audio plays correctly"""
    fs = audio_fs
    sound_id = ObjectId()
    audio_data = b"fake wav audio data"

    file_id = fs.put(audio_data, content_type="audio/wav")

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Test Audio",
            "audio_file_id": file_id,
        }
    )

    response = client.get(f"/sounds/{sound_id}/audio")

    assert response.status_code == 200
    assert response.mimetype == "audio/wav"
    assert response.data == audio_data


def test_audio_playback_default_format(client, user_id, audio_fs):
    """checks audio when theres no file format"""
    fs = audio_fs
    sound_id = ObjectId()
    audio_data = b"audio without content type"

    file_id = fs.put(audio_data)

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Audio Without Format",
            "audio_file_id": file_id,
        }
    )

    response = client.get(f"/sounds/{sound_id}/audio")

    assert response.status_code == 200
    assert response.data == audio_data
    assert response.mimetype == "application/octet-stream"
