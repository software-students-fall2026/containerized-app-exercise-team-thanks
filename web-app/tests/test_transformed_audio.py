from bson import ObjectId 
import app as app_module 
from app import app, db 
import gridfs 
import mongomock.gridfs

mongomock.gridfs.enable_gridfs_integration()

def test_transformed_audio_requires_login():
    response = app.test_client().get(
        f"/sounds/{ObjectId()}/transformed-audio"
    )

    assert response.status_code == 302


def test_transformed_audio_invalid_id(client):
    response = client.get(
        "/sounds/invalid-id/transformed-audio"
    )

    assert response.status_code == 404


def test_transformed_audio_not_found(client):
    sound_id = ObjectId()

    response = client.get(
        f"/sounds/{sound_id}/transformed-audio"
    )

    assert response.status_code == 404


def test_transformed_audio_missing_file(client, user_id):
    sound_id = ObjectId()

    db.sounds.insert_one({
        "_id": sound_id,
        "user_id": user_id,
        "name": "Untransformed Sound",
        "transformed_audio_file_id": None,
    })

    response = client.get(
        f"/sounds/{sound_id}/transformed-audio"
    )

    assert response.status_code == 404


def test_transformed_audio_other_user(client):
    sound_id = ObjectId()

    db.sounds.insert_one({
        "_id": sound_id,
        "user_id": str(ObjectId()),
        "name": "Private Transformed Sound",
        "transformed_audio_file_id": ObjectId(),
    })

    response = client.get(
        f"/sounds/{sound_id}/transformed-audio"
    )

    assert response.status_code == 404


def test_transformed_audio_playback_success(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs

    sound_id = ObjectId()
    audio_data = b"transformed wav audio"
    file_id = None

    try:
        file_id = fs.put(
            audio_data,
            content_type="audio/wav"
        )

        db.sounds.insert_one({
            "_id": sound_id,
            "user_id": user_id,
            "name": "Edited Sound",
            "transformed_audio_file_id": file_id,
        })

        response = client.get(
            f"/sounds/{sound_id}/transformed-audio"
        )

        assert response.status_code == 200
        assert response.data == audio_data
        assert response.mimetype == "audio/wav"
    finally:
        if file_id is not None:
            fs.delete(file_id)
        app_module.fs = original_fs


def test_transformed_audio_default_format(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs

    sound_id = ObjectId()
    audio_data = b"audio without format"
    file_id = None

    try:
        file_id = fs.put(audio_data)

        db.sounds.insert_one({
            "_id": sound_id,
            "user_id": user_id,
            "name": "Edited Audio No Format",
            "transformed_audio_file_id": file_id,
        })

        response = client.get(
            f"/sounds/{sound_id}/transformed-audio"
        )

        assert response.status_code == 200
        assert response.data == audio_data
        assert response.mimetype == "audio/wav"
    finally:
        if file_id is not None:
            fs.delete(file_id)
        app_module.fs = original_fs