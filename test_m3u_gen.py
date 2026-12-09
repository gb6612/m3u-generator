import argparse
import unittest
from pathlib import Path
from unittest.mock import patch

from m3u_gen import (
    AudioTrack,
    create_playlist,
    default_output_path,
    positive_seconds,
    track_segments,
)


class PositiveSecondsTests(unittest.TestCase):
    def test_requires_finite_positive_number(self):
        for value in ("0", "-1", "nan", "inf", "not-a-number"):
            with self.subTest(value=value), self.assertRaises(
                argparse.ArgumentTypeError
            ):
                positive_seconds(value)

    def test_parses_positive_number(self):
        self.assertEqual(positive_seconds("2.5"), 2.5)


class TrackSegmentsTests(unittest.TestCase):
    def setUp(self):
        self.track = AudioTrack(Path("song.mp3"), 100)

    def test_full_track_is_default(self):
        self.assertEqual(track_segments(self.track, None, None), [(0, 100, None)])

    def test_head_and_tail_are_separate_vlc_segments(self):
        self.assertEqual(
            track_segments(self.track, 10, 15),
            [(0, 10, "head"), (85, 100, "tail")],
        )

    def test_overlapping_head_and_tail_play_track_once(self):
        self.assertEqual(
            track_segments(self.track, 60, 50),
            [(0, 100, "preview")],
        )

    def test_overlapping_head_and_tail_coexist_with_middle_segment(self):
        self.assertEqual(
            track_segments(self.track, 60, 50, sec_mid=10),
            [(0, 100, "preview"), (45, 55, "middle")],
        )

    def test_long_head_is_clamped_to_track_duration(self):
        self.assertEqual(
            track_segments(self.track, 120, None),
            [(0, 100, "head")],
        )

    def test_middle_segment_is_centered(self):
        self.assertEqual(
            track_segments(self.track, None, None, sec_mid=20),
            [(40, 60, "middle")],
        )

    def test_long_middle_segment_is_clamped_to_track_duration(self):
        self.assertEqual(
            track_segments(self.track, None, None, sec_mid=120),
            [(0, 100, "middle")],
        )

    def test_random_segment_uses_random_start_within_track(self):
        with patch("m3u_gen.random.uniform", return_value=25) as uniform:
            self.assertEqual(
                track_segments(self.track, None, None, sec_rnd=10),
                [(25, 35, "random")],
            )
        uniform.assert_called_once_with(0, 90)

    def test_long_random_segment_is_clamped_to_track_duration(self):
        with patch("m3u_gen.random.uniform", return_value=0):
            self.assertEqual(
                track_segments(self.track, None, None, sec_rnd=120),
                [(0, 100, "random")],
            )


class DefaultOutputPathTests(unittest.TestCase):
    def setUp(self):
        self.input_path = Path("C:/music")

    def test_keeps_existing_default_when_no_preview_options_are_passed(self):
        self.assertEqual(
            default_output_path(self.input_path, None, None),
            Path("C:/music/playlist.m3u"),
        )

    def test_appends_only_passed_preview_options(self):
        self.assertEqual(
            default_output_path(self.input_path, None, 15),
            Path("C:/music/playlist_sec_tail_15.m3u"),
        )
        self.assertEqual(
            default_output_path(self.input_path, 10.5, None),
            Path("C:/music/playlist_sec_head_10.5.m3u"),
        )

    def test_appends_tail_then_head_when_both_are_passed(self):
        self.assertEqual(
            default_output_path(self.input_path, 10, 15),
            Path("C:/music/playlist_sec_tail_15_sec_head_10.m3u"),
        )

    def test_appends_middle_and_random_options(self):
        self.assertEqual(
            default_output_path(self.input_path, 10, 15, 20, 30),
            Path(
                "C:/music/playlist_sec_tail_15_sec_head_10"
                "_sec_mid_20_sec_rnd_30.m3u"
            ),
        )


class PlaylistRenderingTests(unittest.TestCase):
    def test_renders_segments_in_head_middle_random_tail_order(self):
        track = AudioTrack(Path("C:/music/song.mp3"), 100)
        with patch("m3u_gen.random.uniform", return_value=20):
            playlist = create_playlist(
                [track],
                Path("C:/playlists/preview.m3u"),
                10,
                15,
                sec_mid=20,
                sec_rnd=5,
            )
        self.assertEqual(
            playlist,
            "#EXTM3U\n"
            "#EXTINF:-1,song (head)\n"
            "#EXTVLCOPT:start-time=0\n"
            "#EXTVLCOPT:stop-time=10\n"
            "../music/song.mp3\n"
            "#EXTINF:-1,song (middle)\n"
            "#EXTVLCOPT:start-time=40\n"
            "#EXTVLCOPT:stop-time=60\n"
            "../music/song.mp3\n"
            "#EXTINF:-1,song (random)\n"
            "#EXTVLCOPT:start-time=20\n"
            "#EXTVLCOPT:stop-time=25\n"
            "../music/song.mp3\n"
            "#EXTINF:-1,song (tail)\n"
            "#EXTVLCOPT:start-time=85\n"
            "#EXTVLCOPT:stop-time=100\n"
            "../music/song.mp3\n",
        )

    def test_uses_vlc_options_and_relative_media_path(self):
        track = AudioTrack(Path("C:/music/song.mp3"), 100)
        playlist = create_playlist(
            [track], Path("C:/playlists/preview.m3u"), 10, 15
        )
        self.assertEqual(
            playlist,
            "#EXTM3U\n"
            "#EXTINF:-1,song (head)\n"
            "#EXTVLCOPT:start-time=0\n"
            "#EXTVLCOPT:stop-time=10\n"
            "../music/song.mp3\n"
            "#EXTINF:-1,song (tail)\n"
            "#EXTVLCOPT:start-time=85\n"
            "#EXTVLCOPT:stop-time=100\n"
            "../music/song.mp3\n",
        )

    def test_renders_middle_and_random_segments_with_vlc_options(self):
        track = AudioTrack(Path("C:/music/song.mp3"), 100)
        with patch("m3u_gen.random.uniform", return_value=20):
            playlist = create_playlist(
                [track],
                Path("C:/playlists/preview.m3u"),
                None,
                None,
                sec_mid=10,
                sec_rnd=15,
            )
        self.assertEqual(
            playlist,
            "#EXTM3U\n"
            "#EXTINF:-1,song (middle)\n"
            "#EXTVLCOPT:start-time=45\n"
            "#EXTVLCOPT:stop-time=55\n"
            "../music/song.mp3\n"
            "#EXTINF:-1,song (random)\n"
            "#EXTVLCOPT:start-time=20\n"
            "#EXTVLCOPT:stop-time=35\n"
            "../music/song.mp3\n",
        )


if __name__ == "__main__":
    unittest.main()
