#!/usr/bin/env python3
"""Unit tests for the Linux RockstarRetryFixed app (no X11 required).

Run with:  python3 linux/test_rockstar_retry.py
"""

import datetime
import json
import logging
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import RockstarRetryFixed as app_module  # noqa: E402

RetryApp = app_module.RetryApp
load_config = app_module.load_config
validate_config = app_module.validate_config
DEFAULT_CONFIG = app_module.DEFAULT_CONFIG
utcnow = app_module.utcnow


class FakeX11:
    """Minimal stand-in for X11: deterministic pointer, keys and pixels."""

    def __init__(self, title="Rockstar Games Launcher", ratio=0.0):
        self.title = title
        self.ratio = ratio
        self.keys = set()
        self.clicks = 0
        self.move = False
        self.sample_error = False
        self.pointer_calls = 0

    def key_pressed(self, name):
        return name in self.keys

    def pointer(self):
        self.pointer_calls += 1
        # When move is set, report a different position on each sample.
        x = 100 + (self.pointer_calls % 2) if self.move else 100
        return (x, 100, 9)

    def top_level(self, window):
        return 9

    def is_launcher(self, window, title="Rockstar Games Launcher"):
        return title.lower() in self.title.lower()

    def sample_yellow(self, x, y):
        if self.sample_error:
            raise RuntimeError("capture failed")
        return self.ratio

    def click(self):
        self.clicks += 1


def fresh(**kwargs):
    """Return (fake, app) with all cooldowns disabled unless overridden."""
    settings = dict(cooldown_seconds=180, ratio=0.60)
    settings.update(kwargs)
    ratio = settings.pop("ratio")
    fake = FakeX11(ratio=ratio, title=settings.pop("title", "Rockstar Games Launcher"))
    return fake, RetryApp(fake, **settings)


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="rr-tests-")

    def write(self, data):
        path = os.path.join(self.dir, "config.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return path

    def test_defaults_when_no_config_in_cwd(self):
        old = os.getcwd()
        try:
            os.chdir(self.dir)
            cfg = load_config()
            self.assertEqual(cfg, DEFAULT_CONFIG)
        finally:
            os.chdir(old)

    def test_explicit_missing_file_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            load_config(os.path.join(self.dir, "nope.json"), required=True)

    def test_json_merges_over_defaults(self):
        path = self.write({"cooldown_seconds": 30, "hotkey": "F8", "dry_run": True})
        cfg = load_config(path)
        self.assertEqual(cfg["cooldown_seconds"], 30)
        self.assertEqual(cfg["hotkey"], "F8")
        self.assertTrue(cfg["dry_run"])
        self.assertEqual(cfg["threshold"], DEFAULT_CONFIG["threshold"])

    def test_invalid_json_object_rejected(self):
        path = os.path.join(self.dir, "list.json")
        with open(path, "w") as handle:
            handle.write("[1, 2]")
        with self.assertRaises(ValueError):
            load_config(path)

    def test_unknown_key_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown config key"):
            load_config(self.write({"nope": 1}))

    def test_wrong_type_rejected(self):
        with self.assertRaisesRegex(ValueError, "must be int"):
            load_config(self.write({"cooldown_seconds": "soon"}))

    def test_bool_is_not_an_int(self):
        with self.assertRaisesRegex(ValueError, "must be int"):
            load_config(self.write({"interval": True}))

    def test_float_may_be_written_as_int(self):
        cfg = load_config(self.write({"threshold": 1}))
        self.assertEqual(cfg["threshold"], 1.0)
        self.assertIsInstance(cfg["threshold"], float)

    def test_threshold_range(self):
        for bad in (-0.1, 1.1):
            with self.assertRaises(ValueError):
                load_config(self.write({"threshold": bad}))

    def test_invalid_keys_rejected(self):
        with self.assertRaises(ValueError):
            load_config(self.write({"hotkey": "F13"}))
        with self.assertRaises(ValueError):
            load_config(self.write({"kill_key": "Ctrl"}))

    def test_negative_numbers_rejected(self):
        for key in ("interval", "cooldown_seconds", "hover_ticks", "max_clicks"):
            with self.assertRaises(ValueError):
                load_config(self.write({key: -1}))

    def test_cli_overrides_are_validated_too(self):
        cfg = dict(DEFAULT_CONFIG)
        cfg["hotkey"] = "F13"
        with self.assertRaises(ValueError):
            validate_config(cfg)
        cfg = dict(DEFAULT_CONFIG)
        cfg["interval"] = -5
        with self.assertRaises(ValueError):
            validate_config(cfg)


class StateMachineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        logging.disable(logging.CRITICAL)  # expected warnings stay quiet

    @classmethod
    def tearDownClass(cls):
        logging.disable(logging.NOTSET)

    def test_initial_state(self):
        _, a = fresh(ratio=0.0)
        self.assertTrue(a.enabled)
        self.assertEqual(a.clicks, 0)
        self.assertEqual(a.detail, "Hover over Rockstar RETRY")

    def test_clicks_on_yellow_and_starts_cooldown(self):
        fake, a = fresh()
        a.tick()
        self.assertEqual(fake.clicks, 1)
        self.assertEqual(a.clicks, 1)
        self.assertTrue(a.detail.startswith("Clicked - "))

    def test_no_click_without_yellow(self):
        fake, a = fresh(ratio=0.2)
        a.tick()
        self.assertEqual(fake.clicks, 0)
        self.assertIn("waiting", a.detail)

    def test_cooldown_blocks_second_click(self):
        fake, a = fresh()
        a.tick()
        a.tick()
        self.assertEqual(fake.clicks, 1)
        self.assertTrue(a.detail.startswith("Next click in "))

    def test_cooldown_expires(self):
        fake, a = fresh(cooldown_seconds=1)
        a.tick()
        a.next = utcnow() - datetime.timedelta(seconds=1)
        a.tick()
        self.assertEqual(fake.clicks, 2)

    def test_hotkey_toggles(self):
        _, a = fresh()
        a.tick()
        fake_keys = a.x11.keys
        fake_keys.add("F9")
        a.tick()
        self.assertFalse(a.enabled)
        self.assertEqual(a.detail, "Clicking stopped")
        fake_keys.discard("F9")
        a.tick()
        fake_keys.add("F9")
        a.tick()
        self.assertTrue(a.enabled)
        # The 180 s cooldown from the earlier click is still in effect.
        self.assertTrue(a.detail.startswith("Next click in "))

    def test_custom_hotkey(self):
        fake, a = fresh(hotkey="F8")
        fake.keys.add("F9")
        a.tick()
        self.assertTrue(a.enabled)
        fake.keys.discard("F9")
        fake.keys.add("F8")
        a.tick()
        self.assertFalse(a.enabled)

    def test_kill_key_stops_and_needs_release(self):
        fake, a = fresh()
        fake.keys.add("Esc")
        a.tick()
        self.assertFalse(a.enabled)
        self.assertEqual(a.detail, "Stopped by Esc")
        fake.ratio = 0.6
        a.tick()
        self.assertEqual(fake.clicks, 0)

    def test_reenable_clears_stopped_detail(self):
        fake, a = fresh()
        fake.keys.add("Esc")
        a.tick()
        fake.keys.discard("Esc")
        a.toggle()
        self.assertTrue(a.enabled)
        self.assertEqual(a.detail, "Hover over Rockstar RETRY")

    def test_custom_launcher_title(self):
        fake, a = fresh(title="Some Other Game", launcher_title="Some Other Game")
        a.tick()
        self.assertEqual(fake.clicks, 1)
        fake.title = "Rockstar Games Launcher"
        a.next = utcnow()
        a.tick()
        self.assertEqual(fake.clicks, 1)

    def test_hover_ticks_confirmation(self):
        fake, a = fresh(hover_ticks=3)
        a.tick()
        self.assertIn("confirming 1/3", a.detail)
        a.tick()
        self.assertIn("confirming 2/3", a.detail)
        a.tick()
        self.assertEqual(fake.clicks, 1)

    def test_hover_streak_resets_when_yellow_disappears(self):
        fake, a = fresh(hover_ticks=2, ratio=0.6)
        a.tick()
        fake.ratio = 0.0
        a.tick()
        fake.ratio = 0.6
        a.tick()
        self.assertEqual(fake.clicks, 0)
        self.assertIn("confirming 1/2", a.detail)

    def test_pointer_movement_blocks_click(self):
        fake, a = fresh()
        fake.move = True
        a.tick()
        self.assertEqual(fake.clicks, 0)

    def test_capture_error_keeps_app_alive(self):
        fake, a = fresh()
        fake.sample_error = True
        a.tick()
        self.assertTrue(a.enabled)
        self.assertIn("Screen error", a.detail)

    def test_dry_run_never_clicks(self):
        fake, a = fresh(dry_run=True)
        a.tick()
        self.assertEqual(fake.clicks, 0)
        self.assertEqual(a.clicks, 1)
        self.assertIn("Dry run", a.detail)

    def test_max_clicks_stops_app(self):
        fake, a = fresh(max_clicks=1)
        a.tick()
        a.next = utcnow()
        a.tick()
        self.assertEqual(fake.clicks, 1)
        self.assertFalse(a.enabled)
        self.assertEqual(a.detail, "Limit reached - 1 clicks")

    def test_version_and_selftest_entrypoints(self):
        self.assertEqual(app_module.main(["--version"]), 0)
        self.assertEqual(app_module.main(["--selftest"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
