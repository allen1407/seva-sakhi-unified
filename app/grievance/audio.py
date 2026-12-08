"""WAV parsing, normalisation to 16 kHz mono PCM16, and chunking for speech recognition.

The browser already sends 16 kHz mono PCM16 WAV. Anything else is converted with ffmpeg
when it is installed.
"""
from __future__ import annotations

import shutil
import struct
import subprocess
import sys
from array import array
from dataclasses import dataclass
from typing import List, Optional

from .errors import fail

TARGET_RATE = 16000


@dataclass
class PcmAudio:
    samples: array  # signed 16-bit mono
    rate: int

    @property
    def duration(self) -> float:
        return len(self.samples) / float(self.rate)

    def to_wav(self) -> bytes:
        return encode_wav(self.samples, self.rate)


def encode_wav(samples: array, rate: int) -> bytes:
    data = _little_endian(samples).tobytes()
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + len(data), b"WAVE",
        b"fmt ", 16, 1, 1, rate, rate * 2, 2, 16,
        b"data", len(data),
    )
    return header + data


def _little_endian(samples: array) -> array:
    if sys.byteorder == "little":
        return samples
    swapped = array(samples.typecode, samples)
    swapped.byteswap()
    return swapped


def _parse_riff(data: bytes) -> Optional[tuple]:
    """Returns (format_tag, channels, rate, bits, pcm_bytes) or None if this is not a WAV file."""
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return None
    pos, fmt, pcm = 12, None, None
    while pos + 8 <= len(data):
        chunk_id, size = struct.unpack("<4sI", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + size]
        if chunk_id == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif chunk_id == b"data":
            pcm = body
        pos += 8 + size + (size & 1)
    if not fmt or pcm is None:
        return None
    tag, channels, rate, _, _, bits = fmt
    return tag, channels, rate, bits, pcm


def _decode_to_mono16(tag: int, channels: int, bits: int, pcm: bytes) -> Optional[array]:
    if tag == 1 and bits == 16:
        samples = array("h")
        samples.frombytes(pcm[: len(pcm) - len(pcm) % 2])
    elif tag == 3 and bits == 32:
        floats = array("f")
        floats.frombytes(pcm[: len(pcm) - len(pcm) % 4])
        samples = array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in floats))
    else:
        return None
    if sys.byteorder != "little":
        samples.byteswap()
    if channels > 1:
        samples = array("h", samples[::channels])
    return samples


def _ffmpeg_to_wav(data: bytes) -> Optional[bytes]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    try:
        result = subprocess.run(
            [ffmpeg, "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", str(TARGET_RATE),
             "-sample_fmt", "s16", "-f", "wav", "pipe:1"],
            input=data, capture_output=True, timeout=60, check=True,
        )
        return result.stdout
    except (subprocess.SubprocessError, OSError):
        return None


def load_audio(data: bytes) -> PcmAudio:
    """Decodes uploaded audio into 16 kHz mono PCM16, raising a customer-safe error if impossible."""
    parsed = _parse_riff(data)
    if parsed:
        tag, channels, rate, bits, pcm = parsed
        samples = _decode_to_mono16(tag, channels, bits, pcm)
        if samples is not None and rate == TARGET_RATE:
            return PcmAudio(samples, rate)
    converted = _ffmpeg_to_wav(data)
    parsed = _parse_riff(converted) if converted else None
    if parsed:
        tag, channels, rate, bits, pcm = parsed
        samples = _decode_to_mono16(tag, channels, bits, pcm)
        if samples is not None:
            return PcmAudio(samples, rate)
    raise fail("audio_invalid")


def to_pcm16_wav(data: bytes) -> bytes:
    """Re-encodes any WAV (e.g. 32-bit float speech synthesis output) as PCM16 for browser playback."""
    parsed = _parse_riff(data)
    if parsed:
        tag, channels, rate, bits, pcm = parsed
        samples = _decode_to_mono16(tag, channels, bits, pcm)
        if samples is not None:
            return encode_wav(samples, rate)
    return data


def peak_level(audio: PcmAudio) -> int:
    return max((abs(s) for s in audio.samples), default=0)


def split_for_asr(audio: PcmAudio, target_seconds: float = 25.0, search_seconds: float = 3.0) -> List[PcmAudio]:
    """Splits long audio into ~25 s chunks, cutting at the quietest point near each boundary
    so that words are not split in half."""
    rate, samples = audio.rate, audio.samples
    target, search, frame = int(target_seconds * rate), int(search_seconds * rate), rate // 20
    chunks, start = [], 0
    while len(samples) - start > target + search:
        best_cut, best_energy = start + target, None
        for cut in range(start + target - search, start + target + search, frame):
            window = samples[cut:cut + frame]
            energy = sum(abs(s) for s in window)
            if best_energy is None or energy < best_energy:
                best_cut, best_energy = cut, energy
        chunks.append(PcmAudio(samples[start:best_cut], rate))
        start = best_cut
    chunks.append(PcmAudio(samples[start:], rate))
    return chunks


def first_seconds(audio: PcmAudio, seconds: float) -> PcmAudio:
    return PcmAudio(audio.samples[: int(seconds * audio.rate)], audio.rate)

