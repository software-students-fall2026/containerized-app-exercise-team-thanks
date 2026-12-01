from bson import ObjectId
import app as app_module
from app import app, db
import gridfs
import mongomock.gridfs 
mongomock.gridfs.enable_gridfs_integration()


def test_audio_required_login():

    response=app.test_client().get(
        f"/sounds/{ObjectId()}/audio"

    )

    assert response.status_code==302


def test_audio_invalid_id(client):
    response = client.get("/sounds/invalid-id/audio") 
    
    assert response.status_code == 404


def test_audio_sound_not_found(client):
    sound_id = ObjectId() 
    
    response = client.get(f"/sounds/{sound_id}/audio") 
    
    assert response.status_code == 404

def test_audio_missing_file(client, user_id):

    sound_id = ObjectId() 
    
    db.sounds.insert_one({ 
        "_id": sound_id, 
        "user_id": user_id, 
        "name": "Test Sound", 
        "audio_file_id": None, 
        }) 
    response = client.get(f"/sounds/{sound_id}/audio") 
    
    assert response.status_code == 404

def test_audio_other_user(client):
    sound_id = ObjectId() 
    
    db.sounds.insert_one({ 
        "_id": sound_id, 
        "user_id": str(ObjectId()), 
        "name": "Private Sound", 
        "audio_file_id": ObjectId(), 
        }) 
    
    response = client.get(f"/sounds/{sound_id}/audio") 
    
    assert response.status_code == 404

def test_audio_playback_success(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs
    sound_id = ObjectId() 
    
    audio_data = b"fake wav audio data" 
    
    file_id = fs.put( 
        audio_data, content_type="audio/wav" 
        ) 
    
    db.sounds.insert_one({ 
        "_id": sound_id, 
        "user_id": user_id, 
        "name": "Test Audio", 
        "audio_file_id": file_id, 
        }) 
    
    try: 
        response = client.get(f"/sounds/{sound_id}/audio") 
        assert response.status_code == 200 
        assert response.data == audio_data 
        assert response.mimetype == "audio/wav" 
    finally: 
        fs.delete(file_id) 
        app_module.fs = original_fs

def test_audio_playback_default_format(client, user_id):
    fs = gridfs.GridFS(db)
    original_fs = app_module.fs
    app_module.fs = fs
    
    sound_id = ObjectId() 
    audio_data = b"audio without content type" 
    
    file_id = fs.put(audio_data) 
    db.sounds.insert_one({ 
        "_id": sound_id, 
        "user_id": user_id, 
        "name": "Audio Without Format", 
        "audio_file_id": file_id, 
        }) 
    
    try: 
        response = client.get(f"/sounds/{sound_id}/audio") 
        
        assert response.status_code == 200 
        assert response.data == audio_data 
        assert response.mimetype == "application/octet-stream" 
    finally: 
        fs.delete(file_id) 
        app_module.fs = original_fs