from bson import ObjectId
import app as app_module
from app import app, db
import gridfs
import mongomock.gridfs

mongomock.gridfs.enable_gridfs_integration()


def test_composition_audio_requires_login():
    response = app.test_client().get(
        f"/compositions/{ObjectId()}/audio"
    )

    assert response.status_code == 302


def test_composition_audio_invalid_id(client):
    response = client.get(
        "/compositions/invalid-id/audio"
    )

    assert response.status_code == 404


def test_composition_audio_not_found(client):
    composition_id = ObjectId()

    response = client.get(
        f"/compositions/{composition_id}/audio"
    )

    assert response.status_code == 404


def test_composition_audio_missing_file(client, user_id):
    composition_id = ObjectId()

    db.compositions.insert_one({
        "_id": composition_id,
        "user_id": user_id,
        "name": "Unfinished Composition",
        "composition_audio_file_id": None,
    })

    response = client.get(
        f"/compositions/{composition_id}/audio"
    )

    assert response.status_code == 404


def test_composition_audio_other_user(client):
    composition_id = ObjectId()

    db.compositions.insert_one({
        "_id": composition_id,
        "user_id": str(ObjectId()),
        "name": "Private Composition",
        "composition_audio_file_id": ObjectId(),
    })

    response = client.get(
        f"/compositions/{composition_id}/audio"
    )

    assert response.status_code == 404


def test_composition_audio_playback_success(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs

    composition_id = ObjectId()
    audio_data = b"composition wav audio"
    file_id = None

    try:
        file_id = fs.put(
            audio_data,
            content_type="audio/wav"
        )

        db.compositions.insert_one({
            "_id": composition_id,
            "user_id": user_id,
            "name": "Finished Composition",
            "composition_audio_file_id": file_id,
        })

        response = client.get(
            f"/compositions/{composition_id}/audio"
        )

        assert response.status_code == 200
        assert response.data == audio_data
        assert response.mimetype == "audio/wav"
    finally:
        if file_id is not None:
            fs.delete(file_id)
        app_module.fs = original_fs


def test_composition_audio_default_format(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs

    composition_id = ObjectId()
    audio_data = b"composition without format"
    file_id = None

    try:
        file_id = fs.put(audio_data)

        db.compositions.insert_one({
            "_id": composition_id,
            "user_id": user_id,
            "name": "Composition No Format",
            "composition_audio_file_id": file_id,
        })

        response = client.get(
            f"/compositions/{composition_id}/audio"
        )

        assert response.status_code == 200
        assert response.data == audio_data
        assert response.mimetype == "audio/wav"
    finally:
        if file_id is not None:
            fs.delete(file_id)
        app_module.fs = original_fs

        