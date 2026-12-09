# M3U Playlist Generator

`m3u_gen.py` creates an M3U playlist from the audio files in a directory. It
uses Mutagen to read track durations and adds VLC-specific start/stop options
for optional preview segments.

The scan is not recursive. Files are sorted case-insensitively by name and
audio formats are determined by Mutagen support.

## Requirements

- Python 3.9 or later
- Mutagen 1.47 or later
- VLC for preview playback (optional if creating a full-track playlist)

Install the dependency:

```powershell
python -m pip install -r requirements.txt
```

## Usage

Run the script from the directory containing the audio files:

```powershell
python m3u_gen.py
```

By default, it scans the current directory and creates `playlist.m3u` in that
directory.

Specify an input directory:

```powershell
python m3u_gen.py --input_path "C:\Music"
```

The underscore spelling and hyphen spelling of the preview options are both
accepted.

## Preview options

Each preview option controls the length of a segment for every track:

| Option | Description |
|---|---|
| `--sec_head` / `--sec-head` | Seconds from the beginning |
| `--sec_tail` / `--sec-tail` | Seconds from the end |
| `--sec_mid` / `--sec-mid` | Seconds from the middle |
| `--sec_rnd` / `--sec-rnd` | Seconds from a random position |

Preview values must be finite numbers greater than zero.

For example:

```powershell
python m3u_gen.py --input_path "C:\Music" --sec_head 10 --sec_tail 15
```

This creates two VLC segments per track: 10 seconds from the start and 15
seconds from the end.

Options can be combined:

```powershell
python m3u_gen.py --input_path "C:\Music" --sec_head 10 --sec_mid 20 --sec_rnd 5 --sec_tail 15
```

The generated entries use the following VLC directives:

```m3u
#EXTVLCOPT:start-time=0
#EXTVLCOPT:stop-time=10
```

Preview segments are ordered as head, middle, random, then tail. If a track is
shorter than the requested preview duration, the duration is clamped to the
track length. If the head and tail ranges overlap or cover the whole track,
the track is played once as a single `preview` segment; other preview options
may still add separate segments.

## Custom output path

Use `--output` to choose the output file:

```powershell
python m3u_gen.py --input_path "C:\Music" --output "C:\Playlists\mix.m3u"
```

If `--output` is omitted, the output name includes the preview options:

```text
playlist_sec_head_10_sec_mid_20_sec_rnd_5_sec_tail_15.m3u
```

The file name omits preview suffixes that were not supplied. Options are
formatted to three decimal places at most.

## Playlist format

The generated file starts with `#EXTM3U`. Each track entry contains:

- An `#EXTINF:-1` title
- Optional VLC `start-time` and `stop-time` directives
- A relative path to the audio file, or a file URI when a relative path cannot
  be used

The script does not modify or copy the source audio files.

## Error handling

The script reports an error and exits with a non-zero status if:

- The input path is not a directory
- No supported audio files are found
- Mutagen cannot determine a track duration
- A preview option is not a finite number greater than zero
- The output path would overwrite an audio file

## Tests

Run the unit tests from this directory:

```powershell
python -m unittest -v
```
