"""tests for composition audio playback"""

from bson import ObjectId
from app import app, db


def test_composition_audio_requires_login():
    """checks if login is needed for composition audio"""
    response = app.test_client().get(f"/compositions/{ObjectId()}/audio")
    assert response.status_code == 302


def test_composition_audio_invalid_id(client):
    """checks what happens with an invalid composition id"""
    response = client.get("/compositions/invalid-id/audio")
    assert response.status_code == 404


def test_composition_audio_not_found(client):
    """checks when the composition doesnt exist"""
    composition_id = ObjectId()
    response = client.get(f"/compositions/{composition_id}/audio")
    assert response.status_code == 404


def test_composition_audio_missing_file(client, user_id):
    """checks when the composition audio file is missing"""
    composition_id = ObjectId()

    db.compositions.insert_one(
        {
            "_id": composition_id,
            "user_id": user_id,
            "name": "Unfinished Composition",
            "composition_audio_file_id": None,
        }
    )

    response = client.get(f"/compositions/{composition_id}/audio")
    assert response.status_code == 404


def test_composition_audio_other_user(client):
    """checks if another user can access the composition"""
    composition_id = ObjectId()

    db.compositions.insert_one(
        {
            "_id": composition_id,
            "user_id": str(ObjectId()),
            "name": "Private Composition",
            "composition_audio_file_id": ObjectId(),
        }
    )

    response = client.get(f"/compositions/{composition_id}/audio")
    assert response.status_code == 404


def test_composition_audio_playback_success(client, user_id, audio_fs):
    """checks if composition audio plays correctly"""
    fs = audio_fs
    composition_id = ObjectId()
    audio_data = b"composition wav audio"

    file_id = fs.put(audio_data, content_type="audio/wav")

    db.compositions.insert_one(
        {
            "_id": composition_id,
            "user_id": user_id,
            "name": "Finished Composition",
            "composition_audio_file_id": file_id,
        }
    )

    response = client.get(f"/compositions/{composition_id}/audio")

    assert response.status_code == 200
    assert response.data == audio_data
    assert response.mimetype == "audio/wav"


def test_composition_audio_default_format(client, user_id, audio_fs):
    """checks composition audio when theres no file format"""
    fs = audio_fs
    composition_id = ObjectId()
    audio_data = b"composition without format"

    file_id = fs.put(audio_data)

    db.compositions.insert_one(
        {
            "_id": composition_id,
            "user_id": user_id,
            "name": "Composition No Format",
            "composition_audio_file_id": file_id,
        }
    )

    response = client.get(f"/compositions/{composition_id}/audio")

    assert response.status_code == 200
    assert response.data == audio_data
    assert response.mimetype == "audio/wav"
