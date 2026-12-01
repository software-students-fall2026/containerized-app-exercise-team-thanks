"""tests for transformed audio playback"""

from bson import ObjectId
from app import app, db


def test_transformed_audio_requires_login():
    """checks if login is needed for transformed audio"""
    response = app.test_client().get(f"/sounds/{ObjectId()}/transformed-audio")
    assert response.status_code == 302


def test_transformed_audio_invalid_id(client):
    """checks what happens with an invalid sound id"""
    response = client.get("/sounds/invalid-id/transformed-audio")
    assert response.status_code == 404


def test_transformed_audio_not_found(client):
    """checks when the transformed sound doesnt exist"""
    sound_id = ObjectId()
    response = client.get(f"/sounds/{sound_id}/transformed-audio")
    assert response.status_code == 404


def test_transformed_audio_playback_success(client, user_id, audio_fs):
    """checks if transformed audio plays correctly"""
    fs = audio_fs
    sound_id = ObjectId()
    audio_data = b"transformed wav audio"

    file_id = fs.put(audio_data, content_type="audio/wav")

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Edited Sound",
            "transformed_audio_file_id": file_id,
        }
    )

    response = client.get(f"/sounds/{sound_id}/transformed-audio")

    assert response.status_code == 200
    assert response.data == audio_data
    assert response.mimetype == "audio/wav"


def test_transformed_audio_default_format(client, user_id, audio_fs):
    """checks transformed audio when theres no file format"""
    fs = audio_fs
    sound_id = ObjectId()
    audio_data = b"audio without format"

    file_id = fs.put(audio_data)

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Edited Audio No Format",
            "transformed_audio_file_id": file_id,
        }
    )

    response = client.get(f"/sounds/{sound_id}/transformed-audio")

    assert response.status_code == 200
    assert response.data == audio_data
    assert response.mimetype == "audio/wav"


def test_transformed_audio_missing_file(client, user_id):
    """checks when the transformed audio file is missing"""
    sound_id = ObjectId()

    db.sounds.insert_one(
        {
            "_id": sound_id,
            "user_id": user_id,
            "name": "Untransformed Sound",
            "transformed_audio_file_id": None,
        }
    )

    response = client.get(f"/sounds/{sound_id}/transformed-audio")
    assert response.status_code == 404
