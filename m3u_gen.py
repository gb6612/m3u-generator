"""
Filename: m3u_gen.py
Author: Gab & Duck
License: CC-BY-NC 4.0

Generate an M3U playlist from audio files in a directory.

VLC-specific options are used to play requested portions of each track.
Install dependencies with ``python -m pip install -r requirements.txt``.
Parameters:

    --input_path: directory containing audio files (default: current directory)
    --output: output playlist path (default: playlist.m3u in the input directory,
        with passed preview options appended)
    --sec_head: play this many seconds from the start of each track
    --sec_tail: play this many seconds from the end of each track
    --sec_mid: play this many seconds from the middle of each track
    --sec_rnd: play this many seconds from a random position in each track
"""

import argparse
import math
import os
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AudioTrack:
    path: Path
    duration: float


def positive_seconds(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number of seconds") from exc
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return seconds


def read_audio_tracks(input_path: Path) -> list[AudioTrack]:
    try:
        from mutagen import File as mutagen_file
        from mutagen import MutagenError
    except ImportError as exc:
        raise RuntimeError(
            "Mutagen is required; install it with "
            "'python -m pip install -r requirements.txt'."
        ) from exc

    if not input_path.is_dir():
        raise ValueError(f"Input path is not a directory: {input_path}")

    tracks = []
    for path in sorted(input_path.iterdir(), key=lambda item: item.name.casefold()):
        if not path.is_file():
            continue
        try:
            audio = mutagen_file(path)
        except (MutagenError, OSError) as exc:
            raise ValueError(f"Could not read audio metadata for {path.name}: {exc}") from exc
        if audio is None:
            continue

        duration = getattr(getattr(audio, "info", None), "length", None)
        if duration is None or not math.isfinite(duration) or duration <= 0:
            raise ValueError(f"Could not determine a valid duration for {path.name}")
        tracks.append(AudioTrack(path=path, duration=duration))

    if not tracks:
        raise ValueError(f"No supported audio files found in {input_path}")
    return tracks


def format_seconds(seconds: float) -> str:
    return f"{seconds:.3f}".rstrip("0").rstrip(".")


def default_output_path(
    input_path: Path,
    sec_head: float | None,
    sec_tail: float | None,
    sec_mid: float | None = None,
    sec_rnd: float | None = None,
) -> Path:
    suffix = ""
    if sec_head is not None:
        suffix += f"_sec_head_{format_seconds(sec_head)}"
    if sec_mid is not None:
        suffix += f"_sec_mid_{format_seconds(sec_mid)}"
    if sec_rnd is not None:
        suffix += f"_sec_rnd_{format_seconds(sec_rnd)}"
    if sec_tail is not None:
        suffix += f"_sec_tail_{format_seconds(sec_tail)}"
    return input_path / f"playlist{suffix}.m3u"


def track_segments(
    track: AudioTrack,
    sec_head: float | None,
    sec_tail: float | None,
    sec_mid: float | None = None,
    sec_rnd: float | None = None,
) -> list[tuple[float, float, str | None]]:
    if all(value is None for value in (sec_head, sec_tail, sec_mid, sec_rnd)):
        return [(0, track.duration, None)]

    segments = []
    head_tail_overlap = (
        sec_head is not None
        and sec_tail is not None
        and sec_head + sec_tail >= track.duration
    )
    if head_tail_overlap:
        segments.append((0, track.duration, "preview"))
    else:
        if sec_head is not None:
            segments.append((0, min(sec_head, track.duration), "head"))
    if sec_mid is not None:
        duration = min(sec_mid, track.duration)
        start = (track.duration - duration) / 2
        segments.append((start, start + duration, "middle"))
    if sec_rnd is not None:
        duration = min(sec_rnd, track.duration)
        start = random.uniform(0, track.duration - duration)
        segments.append((start, start + duration, "random"))
    if not head_tail_overlap and sec_tail is not None:
        segments.append((max(0, track.duration - sec_tail), track.duration, "tail"))
    return segments


def playlist_location(track_path: Path, playlist_path: Path) -> str:
    try:
        return Path(os.path.relpath(track_path, playlist_path.parent)).as_posix()
    except ValueError:
        return track_path.as_uri()


def create_playlist(
    tracks: list[AudioTrack],
    playlist_path: Path,
    sec_head: float | None,
    sec_tail: float | None,
    sec_mid: float | None = None,
    sec_rnd: float | None = None,
) -> str:
    lines = ["#EXTM3U"]
    for track in tracks:
        for start, stop, segment_name in track_segments(
            track, sec_head, sec_tail, sec_mid, sec_rnd
        ):
            title = track.path.stem
            if segment_name is not None:
                title = f"{title} ({segment_name})"
            lines.append(f"#EXTINF:-1,{title}")
            if segment_name is not None:
                lines.append(f"#EXTVLCOPT:start-time={format_seconds(start)}")
                lines.append(f"#EXTVLCOPT:stop-time={format_seconds(stop)}")
            lines.append(playlist_location(track.path, playlist_path))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate an M3U playlist from audio files in one directory.",
        epilog=(
            "Scanning is not recursive. Preview options use VLC-specific "
            "#EXTVLCOPT directives; Mutagen reads track durations."
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "output playlist path (default: playlist.m3u in the input directory, "
            "with preview options appended)"
        ),
    )
    parser.add_argument(
        "--input_path",
        "--input-path",
        dest="input_path",
        type=Path,
        default=Path.cwd(),
        help="directory containing audio files (default: current directory)",
    )
    parser.add_argument(
        "--sec_head",
        "--sec-head",
        type=positive_seconds,
        help="play this many seconds from the start of each track",
    )
    parser.add_argument(
        "--sec_tail",
        "--sec-tail",
        type=positive_seconds,
        help="play this many seconds from the end of each track",
    )
    parser.add_argument(
        "--sec_mid",
        "--sec-mid",
        type=positive_seconds,
        help="play this many seconds from the middle of each track",
    )
    parser.add_argument(
        "--sec_rnd",
        "--sec-rnd",
        type=positive_seconds,
        help="play this many seconds from a random position in each track",
    )
    args = parser.parse_args(argv)

    try:
        input_path = args.input_path.expanduser().resolve()
        output_path = (
            args.output.expanduser().resolve()
            if args.output is not None
            else default_output_path(
                input_path,
                args.sec_head,
                args.sec_tail,
                args.sec_mid,
                args.sec_rnd,
            )
        )
        tracks = read_audio_tracks(input_path)
        if any(track.path.resolve() == output_path for track in tracks):
            raise ValueError("The output playlist path must not overwrite an audio file")
        output_path.write_text(
            create_playlist(
                tracks,
                output_path,
                args.sec_head,
                args.sec_tail,
                args.sec_mid,
                args.sec_rnd,
            ),
            encoding="utf-8",
            newline="\n",
        )
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))

    print(f"M3U playlist saved to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
