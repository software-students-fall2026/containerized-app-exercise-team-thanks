"""Audio helpers for turning everyday sounds into musical compositions."""

import librosa
import numpy as np
from scipy import signal

SCALES = {
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "pentatonic": [0, 2, 4, 7, 9],
    "minor_pentatonic": [0, 3, 5, 7, 10],
}


def detect_sound_events(audio, sr=22050):
    """Detect individual sound events in the recording."""
    if len(audio) == 0:
        return []
    onset_frames = librosa.onset.onset_detect(
        y=audio,
        sr=sr,
        backtrack=True,
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr)
    return onset_times.tolist()


def analyze_resonance(audio, sr=22050, max_peaks=5):
    """Find the strongest resonant frequencies in a sound."""
    if len(audio) < 2:
        return []
    spectrum = np.abs(librosa.stft(audio))
    average_spectrum = np.mean(spectrum, axis=1)
    frequencies = librosa.fft_frequencies(sr=sr)
    valid = (frequencies >= 80) & (frequencies <= 4000)
    spectrum = average_spectrum[valid]
    frequencies = frequencies[valid]
    if len(spectrum) < 3:
        return []
    peak_indices = (
        np.where((spectrum[1:-1] > spectrum[:-2]) & (spectrum[1:-1] > spectrum[2:]))[0]
        + 1
    )
    if len(peak_indices) == 0:
        return []
    strongest = peak_indices[np.argsort(spectrum[peak_indices])[-max_peaks:]]
    strongest = strongest[np.argsort(spectrum[strongest])[::-1]]
    return [
        {
            "frequency": float(frequencies[index]),
            "strength": float(spectrum[index]),
        }
        for index in strongest
    ]


def frequency_to_note(frequency):
    """Convert a frequency into its nearest musical note."""
    if frequency <= 0:
        return None
    return librosa.hz_to_note(frequency)


def map_to_scale(frequency, scale="minor_pentatonic", root="C"):
    """Map a frequency to the nearest note in a musical scale."""
    if frequency <= 0:
        return None
    intervals = SCALES.get(scale, SCALES["minor_pentatonic"])
    source_midi = librosa.hz_to_midi(frequency)
    root_midi = librosa.note_to_midi(root + "4")
    possible_notes = [
        root_midi + interval + (12 * octave)
        for octave in range(-1, 3)
        for interval in intervals
    ]
    nearest_note = min(
        possible_notes,
        key=lambda note: abs(note - source_midi),
    )
    return librosa.midi_to_note(nearest_note)


def extract_event_sample(audio, event_time, sr=22050, duration=0.35):
    """Extract a short sample around a detected sound event."""
    sample_length = int(sr * duration)
    start = max(0, int((event_time - 0.02) * sr))
    end = min(len(audio), start + sample_length)
    return librosa.util.fix_length(
        audio[start:end],
        size=sample_length,
    )


# ---------------------------------------------------------
# MELODY
# ---------------------------------------------------------
def _get_melody_root(audio, sr, root):
    """Estimate the melody's root note from stable source pitches."""
    pitches, voiced_flags, voiced_probs = librosa.pyin(
        audio,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C6"),
        sr=sr,
    )
    stable_pitches = pitches[voiced_flags & (voiced_probs > 0.7)]
    if len(stable_pitches) > 0:
        return int(round(librosa.hz_to_midi(np.median(stable_pitches))))
    return librosa.note_to_midi(root + "4")


def _get_melody_features(audio, number_of_notes, note_length, sr):
    """Measure brightness and energy for each melody segment."""
    centroids = []
    energies = []
    for index in range(number_of_notes):
        start = index * note_length
        segment = audio[start : start + note_length]
        if len(segment) == 0:
            centroids.append(0.0)
            energies.append(0.0)
            continue
        centroid = librosa.feature.spectral_centroid(
            y=segment,
            sr=sr,
        )
        rms = librosa.feature.rms(y=segment)
        centroids.append(float(np.mean(centroid)))
        energies.append(float(np.mean(rms)))
    return centroids, energies


def _synthesize_melody_note(texture, note_midi, sr, note_length):
    """Synthesize one note while retaining part of the original sound."""
    frequency = librosa.midi_to_hz(note_midi)
    time_axis = np.arange(note_length) / sr
    tone = np.sin(2 * np.pi * frequency * time_axis)
    tone += 0.25 * np.sin(2 * np.pi * frequency * 2 * time_axis)
    tone += 0.10 * np.sin(2 * np.pi * frequency * 3 * time_axis)
    envelope = np.ones(note_length)
    attack_length = int(sr * 0.02)
    release_length = int(sr * 0.08)
    envelope[:attack_length] = np.linspace(0, 1, attack_length)
    envelope[-release_length:] = np.linspace(1, 0, release_length)
    return tone * envelope * 0.65 + texture * 0.25


def create_melody(
    audio,
    events,
    sr=22050,
    bpm=120,
    scale="minor_pentatonic",
    root="C",
):
    """Create a musical melody using the acoustic characteristics of a recording."""
    _ = events
    if len(audio) == 0:
        return audio
    bpm = float(np.clip(bpm, 60, 160))
    note_length = int(sr * (60 / bpm) / 2)
    number_of_notes = max(
        1,
        int(np.ceil(len(audio) / note_length)),
    )
    intervals = SCALES.get(
        scale,
        SCALES["minor_pentatonic"],
    )
    root_midi = _get_melody_root(audio, sr, root)
    centroids, energies = _get_melody_features(
        audio,
        number_of_notes,
        note_length,
        sr,
    )
    min_centroid = min(centroids)
    centroid_range = max(
        max(centroids) - min_centroid,
        1e-8,
    )
    max_energy = max(energies) + 1e-8
    phrase = [0, 2, 1, 3, 2, 4, 1, 0]
    notes = []
    for index, (centroid, energy) in enumerate(zip(centroids, energies)):
        brightness = (centroid - min_centroid) / centroid_range
        loudness = energy / max_energy
        score = (0.7 * brightness) + (0.3 * loudness)
        acoustic_index = int(round(score * (len(intervals) - 1)))
        scale_index = (acoustic_index + phrase[index % len(phrase)]) % len(intervals)
        notes.append(root_midi + intervals[scale_index])
    melody_parts = []
    for index, note_midi in enumerate(notes):
        start = index * note_length
        texture = librosa.util.fix_length(
            audio[start : start + note_length],
            size=note_length,
        )
        melody_parts.append(
            _synthesize_melody_note(
                texture,
                note_midi,
                sr,
                note_length,
            )
        )
    transformed_audio = np.concatenate(melody_parts)
    transformed_audio = librosa.util.fix_length(
        transformed_audio,
        size=len(audio),
    )
    peak = np.max(np.abs(transformed_audio))
    if peak > 0:
        transformed_audio = transformed_audio / peak * 0.95
    return transformed_audio


# ---------------------------------------------------------
# SHARED MATERIAL ANALYSIS
# ---------------------------------------------------------
def analyze_material(audio, sr=22050):
    """Analyze the changing acoustic character of a material."""
    hop_length = 512
    brightness = librosa.feature.spectral_centroid(
        y=audio,
        sr=sr,
        hop_length=hop_length,
    )[0]
    frequency_spread = librosa.feature.spectral_bandwidth(
        y=audio,
        sr=sr,
        hop_length=hop_length,
    )[0]
    energy = librosa.feature.rms(
        y=audio,
        hop_length=hop_length,
    )[0]
    noisiness = librosa.feature.spectral_flatness(
        y=audio,
        hop_length=hop_length,
    )[0]
    transient_strength = librosa.onset.onset_strength(
        y=audio,
        sr=sr,
        hop_length=hop_length,
    )
    return {
        "brightness": brightness,
        "frequency_spread": frequency_spread,
        "energy": energy,
        "noisiness": noisiness,
        "transient_strength": transient_strength,
        "hop_length": hop_length,
    }


def analyze_percussion_hit(sample, sr=22050):
    """Measure the acoustic character of an individual impact."""
    hop_length = 256
    n_fft = 1024
    brightness = librosa.feature.spectral_centroid(
        y=sample,
        sr=sr,
        n_fft=n_fft,
        hop_length=hop_length,
    )
    bandwidth = librosa.feature.spectral_bandwidth(
        y=sample,
        sr=sr,
        n_fft=n_fft,
        hop_length=hop_length,
    )
    noisiness = librosa.feature.spectral_flatness(
        y=sample,
        n_fft=n_fft,
        hop_length=hop_length,
    )
    energy = librosa.feature.rms(
        y=sample,
        frame_length=n_fft,
        hop_length=hop_length,
    )
    spectrum = np.abs(
        librosa.stft(
            sample,
            n_fft=n_fft,
            hop_length=hop_length,
        )
    )
    spectral_flux = (
        float(np.mean(np.maximum(np.diff(spectrum, axis=1), 0)))
        if spectrum.shape[1] > 1
        else 0.0
    )
    return {
        "brightness": float(np.mean(brightness)),
        "bandwidth": float(np.mean(bandwidth)),
        "noisiness": float(np.mean(noisiness)),
        "energy": float(np.mean(energy)),
        "spectral_flux": spectral_flux,
    }


def extract_percussion_samples(audio, sr, onset_times):
    """Extract short percussion samples around detected impacts."""
    samples = []
    sample_length = int(sr * 0.25)
    last_onset = -1.0
    for onset_time in onset_times:
        if onset_time - last_onset < 0.12:
            continue
        start = max(0, int((onset_time - 0.015) * sr))
        end = min(len(audio), start + sample_length)
        sample = librosa.util.fix_length(
            audio[start:end],
            size=sample_length,
        )
        envelope = np.ones(sample_length)
        fade_start = int(sample_length * 0.65)
        envelope[fade_start:] = np.linspace(
            1.0,
            0.0,
            sample_length - fade_start,
        )
        sample *= envelope
        samples.append((sample, onset_time))
        last_onset = onset_time
    return samples


# ---------------------------------------------------------
# PERCUSSION
# ---------------------------------------------------------
def _percussion_resonances(sample, sr, features):
    """Add resonant modes based on the impact's acoustic features."""
    brightness = features["brightness"]
    bandwidth = features["bandwidth"]
    noisiness = features["noisiness"]
    center_frequency = np.clip(brightness, 100, sr * 0.35)
    spread = np.clip(bandwidth / (sr / 2), 0, 1)
    mode_frequencies = [
        center_frequency * (1 - 0.25 * spread),
        center_frequency,
        center_frequency * (1 + 0.25 * spread),
    ]
    quality = 2 + (8 * (1 - noisiness))
    tail_length = int(sr * (0.12 + (1 - noisiness) * 0.35))
    excitation = np.pad(sample, (0, tail_length))
    resonant_sound = np.zeros_like(excitation)
    for frequency, gain in zip(mode_frequencies, [1.0, 0.6, 0.3]):
        frequency = np.clip(frequency, 80, sr * 0.42)
        numerator, denominator = signal.iirpeak(
            frequency,
            quality,
            fs=sr,
        )
        mode = signal.lfilter(
            numerator,
            denominator,
            excitation,
        )
        resonant_sound += gain * mode
    return excitation, resonant_sound


def synthesize_percussion_hit(sample, sr, features):
    """Give an impact material-responsive resonances and decay."""
    excitation, resonant_sound = _percussion_resonances(
        sample,
        sr,
        features,
    )
    noisiness = features["noisiness"]
    # Noisy materials retain more of their original sound.
    texture_mix = 0.25 + (0.55 * noisiness)
    transformed = texture_mix * excitation + (1 - texture_mix) * resonant_sound
    original_peak = np.max(np.abs(excitation))
    transformed_peak = np.max(np.abs(transformed))
    if transformed_peak > 1e-8:
        transformed *= original_peak / transformed_peak
    return transformed


def _quantize_percussion_onsets(samples, step_duration):
    """Quantize impacts while retaining some of their original timing."""
    return [
        0.65 * onset_time + 0.35 * (round(onset_time / step_duration) * step_duration)
        for _, onset_time in samples
    ]


def _percussion_velocity(features, max_energy, step_index):
    """Calculate hit velocity from source energy and rhythmic position."""
    beat_in_bar = (step_index // 4) % 4
    subdivision = step_index % 4
    energy_level = np.sqrt(features["energy"] / (max_energy + 1e-8))
    if subdivision == 0:
        rhythmic_accent = 1.0 if beat_in_bar in (0, 2) else 0.82
    elif subdivision == 2:
        rhythmic_accent = 0.58
    else:
        rhythmic_accent = 0.42
    return (0.45 + 0.55 * energy_level) * rhythmic_accent


def _mix_percussion_hit(composition, hit, position):
    """Mix a percussion hit into the composition at its arranged position."""
    end = min(position + len(hit), len(composition))
    if end > position:
        composition[position:end] += hit[: end - position]


def create_percussion(audio, sr=22050, onset_times=None, bpm=100):
    """Create a rhythmic percussion track from material impacts."""
    if len(audio) == 0:
        return audio
    if onset_times is None:
        onset_times = detect_sound_events(audio, sr)
    samples = extract_percussion_samples(audio, sr, onset_times)
    if not samples:
        return audio.copy()
    beat_duration = 60 / max(float(bpm), 1)
    step_duration = beat_duration / 4
    quantized_times = _quantize_percussion_onsets(
        samples,
        step_duration,
    )
    hit_features = [analyze_percussion_hit(sample, sr) for sample, _ in samples]
    max_energy = max(
        (hit["energy"] for hit in hit_features),
        default=1e-8,
    )
    tail_length = int(sr * 0.5)
    composition_length = max(
        len(audio),
        int(max(quantized_times) * sr) + tail_length,
    )
    composition = np.zeros(composition_length)
    for index, ((sample, _), features) in enumerate(zip(samples, hit_features)):
        hit = synthesize_percussion_hit(sample, sr, features)
        step_index = int(round(quantized_times[index] / step_duration))
        velocity = _percussion_velocity(
            features,
            max_energy,
            step_index,
        )
        hit *= velocity
        position = int(quantized_times[index] * sr)
        _mix_percussion_hit(composition, hit, position)
    peak = np.max(np.abs(composition))
    if peak > 0:
        composition = composition / peak * 0.95
    return composition


# ---------------------------------------------------------
# BASS
# ---------------------------------------------------------
def _bass_harmonic_amplitudes(frequency_spread):
    """Calculate harmonic amplitudes from the source's frequency spread."""
    spread_ratio = np.clip(frequency_spread / 4000, 0, 1)
    return [
        1.0,
        0.35 + spread_ratio * 0.15,
        0.18 + spread_ratio * 0.18,
        0.08 + spread_ratio * 0.12,
        0.03 + spread_ratio * 0.08,
    ]


def _apply_bass_envelope(note, sr, duration, energy):
    """Apply the attack and decay envelope to a bass note."""
    sample_count = len(note)
    time_axis = np.arange(sample_count) / sr
    attack_length = min(
        max(1, int(sr * 0.025)),
        sample_count,
    )
    envelope = np.ones(sample_count)
    envelope[:attack_length] = np.linspace(0, 1, attack_length)
    decay_rate = 2.5 + (1 - np.clip(energy, 0, 1)) * 2
    decay = np.exp(-decay_rate * time_axis / max(duration, 0.01))
    note *= envelope * decay
    peak = np.max(np.abs(note))
    if peak > 0:
        note /= peak
    return note


def synthesize_bass_note(
    sr,
    duration,
    midi_note,
    frequency_spread,
    energy,
):
    """Generate a bass note with material-responsive harmonics."""
    sample_count = max(1, int(sr * duration))
    time_axis = np.arange(sample_count) / sr
    fundamental = librosa.midi_to_hz(midi_note)
    amplitudes = _bass_harmonic_amplitudes(frequency_spread)
    note = np.zeros(sample_count)
    for harmonic, amplitude in zip(range(1, 6), amplitudes):
        frequency = fundamental * harmonic
        if frequency < sr / 2:
            note += amplitude * np.sin(2 * np.pi * frequency * time_axis)
    return _apply_bass_envelope(note, sr, duration, energy)


def _add_bass_texture(bass, audio, sr):
    """Add a quieter, octave-lowered version of the original sound."""
    harmonic_audio = librosa.effects.harmonic(audio)
    pitched_texture = librosa.effects.pitch_shift(
        harmonic_audio,
        sr=sr,
        n_steps=-12,
    )
    bass += pitched_texture[: len(audio)] * 0.25
    return bass


def create_bass(audio, sr=22050, bpm=100):
    """Generate a bass line influenced by the source recording."""
    if len(audio) == 0:
        return audio
    features = analyze_material(audio, sr)
    brightness = features["brightness"]
    frequency_spread = features["frequency_spread"]
    energy = features["energy"]
    hop_length = features["hop_length"]
    duration = len(audio) / sr
    beat_duration = 60 / max(float(bpm), 40)
    beat_times = np.arange(0, duration, beat_duration)
    bass = np.zeros(len(audio))
    # Pentatonic notes in a low register.
    bass_scale = [36, 39, 41, 43, 46, 48]
    for beat_index, beat_time in enumerate(beat_times):
        frame_index = int(beat_time * sr / hop_length)
        frame_index = min(frame_index, len(brightness) - 1)
        brightness_ratio = np.clip(
            (brightness[frame_index] - 150) / 4500,
            0,
            1,
        )
        scale_index = int(round(brightness_ratio * (len(bass_scale) - 1)))
        midi_note = bass_scale[scale_index]
        note_duration = min(
            beat_duration * 0.9,
            duration - beat_time,
        )
        note = synthesize_bass_note(
            sr,
            note_duration,
            midi_note,
            frequency_spread[frame_index],
            energy[frame_index],
        )
        energy_ratio = energy[frame_index] / (np.max(energy) + 1e-8)
        velocity = 0.55 + 0.45 * np.clip(
            energy_ratio,
            0,
            1,
        )
        # Accent the first beat of each bar.
        if beat_index % 4 == 0:
            velocity *= 1.2
        start = int(beat_time * sr)
        end = min(start + len(note), len(bass))
        bass[start:end] += note[: end - start] * velocity
    bass = _add_bass_texture(bass, audio, sr)
    peak = np.max(np.abs(bass))
    if peak > 0:
        bass = bass / peak * 0.95
    return bass


# ---------------------------------------------------------
# ATMOSPHERE
# ---------------------------------------------------------
def _synthesize_minor_chord(midi_note, time_axis):
    """Build the sustained minor chord used by the atmosphere layer."""
    chord_notes = [midi_note, midi_note + 3, midi_note + 7]
    tone = np.zeros(len(time_axis))
    for note in chord_notes:
        frequency = librosa.midi_to_hz(note)
        tone += (
            0.55 * np.sin(2 * np.pi * frequency * time_axis)
            + 0.18 * np.sin(2 * np.pi * frequency * 2 * time_axis)
            + 0.07 * np.sin(2 * np.pi * frequency * 3 * time_axis)
        )
    return tone / len(chord_notes)


def _apply_atmosphere_envelope(tone, sr):
    """Give an atmosphere note its gradual attack and release."""
    sample_count = len(tone)
    envelope = np.ones(sample_count)
    attack_length = int(sr * 0.18)
    release_length = int(sr * 0.4)
    envelope[:attack_length] = np.linspace(
        0,
        1,
        attack_length,
    )
    envelope[-release_length:] = np.linspace(
        1,
        0,
        release_length,
    )
    return tone * envelope


def _filter_material_texture(sample, sr, brightness, noisiness):
    """Filter the original sample to retain its resonant character."""
    frequency = 120 + (np.clip(brightness, 0, 1) * 780)
    noisiness = np.clip(noisiness, 0, 1)
    quality = 2 + (6 * (1 - noisiness))
    frequency = np.clip(frequency, 80, sr * 0.4)
    numerator, denominator = signal.iirpeak(
        frequency,
        quality,
        fs=sr,
    )
    return signal.lfilter(numerator, denominator, sample)


def synthesize_material_note(
    sample,
    sr,
    brightness,
    noisiness,
    midi_note=60,
    duration=1.6,
):
    """Create a sustained musical note with material-responsive texture."""
    if len(sample) == 0:
        return sample
    sample_length = int(sr * duration)
    time_axis = np.arange(sample_length) / sr
    tone = _synthesize_minor_chord(midi_note, time_axis)
    tone = _apply_atmosphere_envelope(tone, sr)
    sample = librosa.util.fix_length(
        sample,
        size=sample_length,
    )
    texture = _filter_material_texture(
        sample,
        sr,
        brightness,
        noisiness,
    )
    texture_mix = 0.2 + (0.3 * np.clip(noisiness, 0, 1))
    return tone * (1 - texture_mix) + texture * texture_mix


def _fingerprint_arrays(fingerprint):
    """Convert material fingerprint features into numeric arrays."""
    return {
        key: np.asarray(fingerprint.get(key, []), dtype=float)
        for key in (
            "brightness",
            "frequency_spread",
            "noisiness",
            "energy",
        )
    }


def _frame_value(values, frame_index, default):
    """Return a safely indexed feature value or its fallback."""
    if len(values) == 0:
        return default
    index = min(frame_index, len(values) - 1)
    return values[index]


def _atmosphere_root(audio, sr):
    """Choose the atmosphere's musical root from source resonances."""
    resonances = analyze_resonance(audio, sr)
    if not resonances:
        return librosa.note_to_midi("C4")
    base_note = map_to_scale(
        resonances[0]["frequency"],
        scale="minor_pentatonic",
        root="C",
    )
    return librosa.note_to_midi(base_note)


def _atmosphere_note_features(arrays, frame_index, sr, max_energy):
    """Read and normalize the source features for one atmosphere event."""
    brightness = np.clip(
        _frame_value(arrays["brightness"], frame_index, 0.4) / (sr / 2),
        0,
        1,
    )
    noisiness = np.clip(
        _frame_value(arrays["noisiness"], frame_index, 0.3),
        0,
        1,
    )
    energy_level = np.clip(
        _frame_value(arrays["energy"], frame_index, 0.5) / max_energy,
        0,
        1,
    )
    spread = _frame_value(
        arrays["frequency_spread"],
        frame_index,
        1000,
    )
    return brightness, noisiness, energy_level, spread


def _create_atmosphere_event(
    sample,
    onset_time,
    event_index,
    arrays,
    sr,
    hop_length,
    root_midi,
    max_energy,
    atmosphere,
):
    """Synthesize and mix one event into the atmosphere layer."""
    frame_index = int(onset_time * sr / hop_length)
    brightness, noisiness, energy_level, spread = _atmosphere_note_features(
        arrays,
        frame_index,
        sr,
        max_energy,
    )
    phrase = [0, 3, 5, 7, 10, 7, 5, 3]
    semitones = phrase[event_index % len(phrase)]
    midi_note = int(np.clip(root_midi + semitones, 48, 79))
    note_duration = np.clip(
        1.4 + 0.5 * (spread / 4000),
        1.4,
        2.0,
    )
    stretched_sample = librosa.effects.time_stretch(
        sample.astype(float),
        rate=0.5,
    )
    note = synthesize_material_note(
        stretched_sample,
        sr,
        brightness,
        noisiness,
        midi_note=midi_note,
        duration=note_duration,
    )
    velocity = 0.3 + (0.4 * energy_level)
    position = int(onset_time * sr)
    end = min(position + len(note), len(atmosphere))
    note_length = end - position
    if note_length > 0:
        atmosphere[position:end] += note[:note_length] * velocity


def create_atmosphere(
    audio,
    sr=22050,
    onset_times=None,
    material_fingerprint=None,
):
    """Create pitched notes and sustained material-responsive harmonies."""
    if len(audio) == 0:
        return audio
    if onset_times is None:
        onset_times = detect_sound_events(audio, sr)
    if not onset_times:
        onset_times = np.arange(
            0,
            len(audio) / sr,
            0.5,
        ).tolist()
    samples = extract_percussion_samples(audio, sr, onset_times)
    if not samples:
        return audio.copy()
    fingerprint = (
        material_fingerprint
        if material_fingerprint is not None
        else analyze_material(audio, sr)
    )
    arrays = _fingerprint_arrays(fingerprint)
    hop_length = fingerprint.get("hop_length", 512)
    root_midi = _atmosphere_root(audio, sr)
    max_energy = (np.max(arrays["energy"]) if len(arrays["energy"]) else 1.0) + 1e-8
    atmosphere = np.zeros(len(audio) + int(sr * 2.5))
    for event_index, (sample, onset_time) in enumerate(samples):
        _create_atmosphere_event(
            sample,
            onset_time,
            event_index,
            arrays,
            sr,
            hop_length,
            root_midi,
            max_energy,
            atmosphere,
        )
    # Retain the original material sound underneath the musical layers.
    atmosphere[: len(audio)] += audio * 0.18
    peak = np.max(np.abs(atmosphere))
    input_peak = np.max(np.abs(audio))
    if peak > 0:
        atmosphere = atmosphere / peak * input_peak
    return atmosphere[: len(audio)]


# ---------------------------------------------------------
# LAYERING
# ---------------------------------------------------------
def layer_sounds(layers):
    """Combine multiple audio layers into one composition."""
    if not layers:
        return np.array([])
    max_length = max(len(layer) for layer in layers)
    composition = np.zeros(max_length)
    for layer in layers:
        padded = librosa.util.fix_length(
            layer,
            size=max_length,
        )
        composition += padded / np.sqrt(len(layers))
    peak = np.max(np.abs(composition))
    if peak > 0:
        composition = composition / peak * 0.95
    return composition
