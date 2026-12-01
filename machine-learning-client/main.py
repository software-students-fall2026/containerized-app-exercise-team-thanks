"""TACTILE machine learning client for retrieving and analyzing audio."""

import os
import io
import tempfile
import time

import gridfs
import librosa
import numpy as np
import pymongo
import soundfile as sf

from audio_helpers import (
    create_melody,
    create_bass,
    create_percussion,
    create_atmosphere,
)

PROCESSING_ERRORS = (
    ValueError,
    TypeError,
    KeyError,
    OSError,
    RuntimeError,
    pymongo.errors.PyMongoError,
    gridfs.errors.NoFile,
    sf.LibsndfileError,
)


def connect_to_database():
    """Connect to the TACTILE MongoDB database."""
    mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
    database_name = os.getenv("MONGO_DBNAME", "tactile")

    client = pymongo.MongoClient(mongo_uri)
    client.admin.command("ping")

    database = client[database_name]

    return client, database


def analyze_audio(audio, sample_rate):
    """Extract audio features using librosa."""

    tempo, _ = librosa.beat.beat_track(y=audio, sr=sample_rate)

    spectral_centroid = librosa.feature.spectral_centroid(y=audio, sr=sample_rate)

    spectral_bandwidth = librosa.feature.spectral_bandwidth(y=audio, sr=sample_rate)

    zero_crossing_rate = librosa.feature.zero_crossing_rate(y=audio)

    rms = librosa.feature.rms(y=audio)

    return {
        "tempo": float(np.asarray(tempo).mean()),
        "spectral_centroid": float(np.mean(spectral_centroid)),
        "spectral_bandwidth": float(np.mean(spectral_bandwidth)),
        "zero_crossing_rate": float(np.mean(zero_crossing_rate)),
        "rms_energy": float(np.mean(rms)),
    }


def detect_transients(audio, sample_rate):
    """Detect individual sound events in an audio recording."""

    hop_length = 512

    onset_frames = librosa.onset.onset_detect(
        y=audio, sr=sample_rate, hop_length=hop_length, backtrack=True
    )

    onset_times = librosa.frames_to_time(
        onset_frames, sr=sample_rate, hop_length=hop_length
    )

    return onset_times.tolist()


def extract_percussion_samples(audio, sample_rate, onset_times):
    """Extract short percussion samples around detected transients."""

    samples = []
    sample_length = int(sample_rate * 0.25)
    last_onset = -1

    for onset_time in onset_times:

        if onset_time - last_onset < 0.12:
            continue

        start = max(0, int((onset_time - 0.015) * sample_rate))
        end = min(len(audio), start + sample_length)

        sample = audio[start:end]

        sample = librosa.util.fix_length(sample, size=sample_length)

        envelope = np.ones(sample_length)
        fade_start = int(sample_length * 0.65)
        envelope[fade_start:] = np.linspace(1.0, 0.0, sample_length - fade_start)

        sample = sample * envelope
        samples.append((sample, onset_time))

        last_onset = onset_time

    return samples


def transform_audio(
    audio, sample_rate, instrument="atmosphere", onset_times=None, bpm=100
):
    """Transform everyday sounds into musical instrument sounds."""

    if instrument == "percussion":
        transformed_audio = create_percussion(
            audio,
            sample_rate,
            onset_times,
            bpm,
        )

    elif instrument == "bass":
        transformed_audio = create_bass(
            audio,
            sample_rate,
            bpm,
        )

    elif instrument == "melody":
        transformed_audio = create_melody(
            audio,
            onset_times or [],
            sr=sample_rate,
            bpm=bpm,
        )

    elif instrument == "atmosphere":
        transformed_audio = create_atmosphere(
            audio,
            sample_rate,
            onset_times,
        )

    else:
        transformed_audio = audio

    return transformed_audio


def apply_genre(audio, sample_rate, genre):
    """Apply genre-specific sound processing."""

    if genre == "ambient":
        # add space and slower atmospheric vibe
        audio = librosa.effects.time_stretch(audio, rate=0.9)

        delay_samples = int(sample_rate * 0.3)
        delayed = np.zeros_like(audio)
        delayed[delay_samples:] = audio[:-delay_samples]

        audio = audio + (0.35 * delayed)

    elif genre == "lofi":
        # reduce high frequencies and create warmer texture.
        audio = librosa.effects.preemphasis(audio, coef=0.5)

        levels = 64
        audio = np.round(audio * levels) / levels

    elif genre == "electronic":
        # add saturdation and a short rhythmic echo.
        audio = np.tanh(audio * 2)

        delay_samples = int(sample_rate * 0.15)
        delayed = np.zeros_like(audio)
        delayed[delay_samples:] = audio[:-delay_samples]

        audio = audio + (0.3 * delayed)

    elif genre == "experimental":
        # blend original sound with reversed version
        audio = (0.7 * audio) + (0.3 * audio[::-1])

    peak = np.max(np.abs(audio))

    if peak > 0:
        audio = audio / peak * 0.95

    return audio


def save_transformed_audio(database, sound_id, audio, sample_rate):
    """Save transformed audio to MongoDB using GridFS."""

    fs = gridfs.GridFS(database)

    audio_buffer = io.BytesIO()

    sf.write(audio_buffer, audio, sample_rate, format="WAV")

    audio_buffer.seek(0)

    file_id = fs.put(
        audio_buffer, filename=f"{sound_id}_transformed.wav", content_type="audio/wav"
    )

    database.sounds.update_one(
        {"_id": sound_id}, {"$set": {"transformed_audio_file_id": file_id}}
    )

    return file_id


def get_audio_analysis(database, sound_id):
    """Retrieve audio analysis from MongoDB."""
    sound = database.sounds.find_one({"_id": sound_id}, {"analysis": 1})

    if sound:
        return sound.get("analysis")

    return None


def process_sound(database, fs, sound):
    """Analyze and transform one uploaded sound."""
    audio_file_id = sound.get("audio_file_id")

    if not audio_file_id:
        print("No audio file associated with this sound.")
        return

    audio_file = fs.get(audio_file_id)
    audio_data = audio_file.read()

    with tempfile.NamedTemporaryFile(suffix=".m4a") as temp_audio:
        temp_audio.write(audio_data)
        temp_audio.flush()

        audio, sample_rate = librosa.load(temp_audio.name, sr=None, mono=True)

    features = analyze_audio(audio, sample_rate)

    transient_times = detect_transients(audio, sample_rate)

    features["transient_count"] = len(transient_times)
    features["transient_times"] = transient_times
    instrument = sound.get("instrument", "atmosphere")
    transformed_audio = transform_audio(
        audio,
        sample_rate,
        instrument,
        transient_times,
        bpm=features["tempo"],
    )

    genre = sound.get("genre", "ambient")
    transformed_audio = apply_genre(transformed_audio, sample_rate, genre)

    transformed_file_id = save_transformed_audio(
        database, sound["_id"], transformed_audio, sample_rate
    )

    database.sounds.update_one({"_id": sound["_id"]}, {"$set": {"analysis": features}})

    print("Transformed audio saved:", transformed_file_id)
    print("Audio analysis saved to MongoDB.")


def process_composition(database, fs, composition):
    """Combine transformed sounds into one composition."""

    audio_tracks = []

    for sound_id in composition["sound_ids"]:
        sound = database.sounds.find_one(
            {"_id": sound_id, "user_id": composition["user_id"]}
        )

        if not sound or not sound.get("transformed_audio_file_id"):
            raise ValueError("A selected sound has not been transformed.")

        audio_file = fs.get(sound["transformed_audio_file_id"])

        audio, _ = librosa.load(io.BytesIO(audio_file.read()), sr=22050, mono=True)

        audio_tracks.append(audio)

    # Make all tracks the same length
    max_length = max(len(track) for track in audio_tracks)
    composition_audio = np.zeros(max_length)

    # Mix the tracks together
    for track in audio_tracks:
        composition_audio[: len(track)] += track / len(audio_tracks)

    # Prevent clipping
    peak = np.max(np.abs(composition_audio))
    if peak > 0:
        composition_audio = composition_audio / peak * 0.95

    # Save the composition as a WAV file
    audio_buffer = io.BytesIO()
    sf.write(audio_buffer, composition_audio, 22050, format="WAV")
    audio_buffer.seek(0)

    file_id = fs.put(
        audio_buffer,
        filename=f"{composition['_id']}_composition.wav",
        content_type="audio/wav",
    )

    database.compositions.update_one(
        {"_id": composition["_id"]},
        {
            "$set": {
                "composition_audio_file_id": file_id,
                "processing_status": "completed",
            }
        },
    )


def main():
    """Continuously check MongoDB for sounds waiting to be processed."""
    client, database = connect_to_database()
    fs = gridfs.GridFS(database)

    try:
        while True:
            sounds = database.sounds.find(
                {"audio_file_id": {"$exists": True}, "processing_status": "pending"}
            )

            for sound in sounds:
                print(f"Found pending sound: {sound['name']}")

                database.sounds.update_one(
                    {"_id": sound["_id"]}, {"$set": {"processing_status": "processing"}}
                )

                try:
                    process_sound(database, fs, sound)

                    database.sounds.update_one(
                        {"_id": sound["_id"]},
                        {"$set": {"processing_status": "completed"}},
                    )
                except PROCESSING_ERRORS as error:
                    print(f"Error processing {sound['name']}: {error}")

                    database.sounds.update_one(
                        {"_id": sound["_id"]}, {"$set": {"processing_status": "failed"}}
                    )

            compositions = database.compositions.find({"processing_status": "pending"})

            for composition in compositions:
                print(f"Processing composition: {composition['name']}")

                database.compositions.update_one(
                    {"_id": composition["_id"]},
                    {"$set": {"processing_status": "processing"}},
                )

                try:
                    process_composition(database, fs, composition)

                except PROCESSING_ERRORS as error:
                    print(f"Error processing composition: {error}")

                    database.compositions.update_one(
                        {"_id": composition["_id"]},
                        {"$set": {"processing_status": "failed"}},
                    )
            time.sleep(5)

    except KeyboardInterrupt:
        print("ML client shutting down.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
