"""Unit tests for gamesync. Run: python3 -m unittest discover -s tests"""

import base64
import contextlib
import importlib.machinery
import importlib.util
import http.client
import io
import datetime as _dt
import json
import re
import os
import threading
import time
import shlex
import shutil
import signal
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("gamesync", str(HERE.parent / "gamesync"))
spec = importlib.util.spec_from_loader("gamesync", loader)
gs = importlib.util.module_from_spec(spec)
loader.exec_module(gs)
# the tests never touch this PC's own settings
_CONFIG = tempfile.TemporaryDirectory(prefix="gamesync-tests-")
gs.CONFIG_DIR = Path(_CONFIG.name)
gs.CONFIG_FILE = gs.CONFIG_DIR / "config.json"

# never touch the real log/state while testing
_TEST_STATE = Path(tempfile.mkdtemp(prefix="gamesync-test-"))
gs.STATE_DIR, gs.LOG_FILE = _TEST_STATE, _TEST_STATE / "gamesync.log"
gs.SERVICE_FILE = _TEST_STATE / "service.json"
gs._RC.update(client=None, checked=True)    # never talk to a real running service
gs.CACHE_DIR = _TEST_STATE / "cache"         # never write into the real cache


def _offline(app):
    raise OSError("tests never go online")
for _src in gs.INFO_FETCH:                    # game info: no Steam/ProtonDB requests in tests
    gs.INFO_FETCH[_src] = _offline
_real_latest_release = gs.latest_release
gs.latest_release = lambda: _offline(None)    # update checks: never ask GitHub in tests


def _rel(version):
    return {"version": version, "notes": "- **Faster** sync\n- `gamesync resolve`\n\nmore",
            "url": gs.RELEASES_URL + "/tag/v" + version}

T0, T1, T2, T24, T27 = 1795737625, 1795796971, 1795798169, 1795793719, 1795795397

LOCALCONFIG = '''"UserLocalConfigStore"
{
	"Software"
	{
		"Valve"
		{
			"Steam"
			{
				"apps"
				{
					"111"
					{
						"LastPlayed"		"1700000000"
						"LaunchOptions"		"MANGOHUD=1 %command%"
						"Playtime2wks"		"30"
						"Playtime"		"165"
					}
					"222"
					{
						"LastPlayed"		"1700000001"
					}
				}
			}
		}
	}
}
'''


class StatsBinTests(unittest.TestCase):
    def one_unlock(self):
        return {1: {"type": gs.KV_INT, "data": 1, "times": {0: T0}}}

    def test_crc_matches_known_values(self):
        # Values observed in real Steam/CloudRedirect files.
        self.assertEqual(gs.stats_crc(self.one_unlock()), 3529155722)
        five = {1: {"type": gs.KV_INT, "data": 150994951,
                    "times": {0: T0, 1: T1, 2: T2, 24: T24, 27: T27}}}
        self.assertEqual(gs.stats_crc(five), 2090454770)

    def test_bin_roundtrip(self):
        data = gs.stats_to_bin(self.one_unlock())
        self.assertEqual(gs.stats_from_bin(data), self.one_unlock())
        self.assertEqual(gs.kv_dump(gs.kv_load(data)), data)

    def test_merge_is_union_with_earliest_time(self):
        a = {1: {"type": gs.KV_INT, "data": 0b011, "times": {0: 100, 1: 300}}}
        b = {1: {"type": gs.KV_INT, "data": 0b110, "times": {1: 200, 2: 400}},
             5: {"type": gs.KV_INT, "data": 7}}
        m = gs.merge_stats(a, b)
        self.assertEqual(m[1]["times"], {0: 100, 1: 200, 2: 400})
        self.assertEqual(m[1]["data"], 0b111)
        self.assertEqual(m[5]["data"], 7)
        self.assertEqual(gs.count_unlocked(m), 3)

    def test_merge_plain_stat_keeps_higher(self):
        a = {3: {"type": gs.KV_INT, "data": 10}}
        b = {3: {"type": gs.KV_INT, "data": 4}}
        self.assertEqual(gs.merge_stats(a, b)[3]["data"], 10)
        self.assertEqual(gs.merge_stats(b, a)[3]["data"], 10)

    def test_merge_does_not_alias_inputs(self):
        a = {1: {"type": gs.KV_INT, "data": 1, "times": {0: 100}}}
        m = gs.merge_stats(a, {})
        m[1]["times"][5] = 1
        self.assertNotIn(5, a[1]["times"])


class VdfTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "localconfig.vdf"
        self.path.write_text(LOCALCONFIG, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_read_playtime(self):
        self.assertEqual(gs.read_playtime(self.path, "111"), {"minutes": 165, "last_played": 1700000000})
        self.assertEqual(gs.read_playtime(self.path, "222"), {"minutes": 0, "last_played": 1700000001})
        self.assertEqual(gs.read_playtime(self.path, "999"), {"minutes": 0, "last_played": 0})

    def test_write_changes_only_playtime_lines(self):
        gs.write_playtime(self.path, "111", 300, 1700000500)
        new = self.path.read_text(encoding="utf-8")
        changed = [(a, b) for a, b in zip(LOCALCONFIG.splitlines(), new.splitlines()) if a != b]
        self.assertEqual(len(changed), 2)
        self.assertIn('"Playtime"\t\t"300"', new)
        self.assertIn('"LastPlayed"\t\t"1700000500"', new)
        self.assertIn('"Playtime2wks"\t\t"30"', new)

    def test_adds_missing_key(self):
        gs.write_playtime(self.path, "222", 60, 0)
        self.assertEqual(gs.read_playtime(self.path, "222"), {"minutes": 60, "last_played": 1700000001})

    def test_adds_missing_app_block(self):
        gs.write_playtime(self.path, "333", 45, 1700000999)
        self.assertEqual(gs.read_playtime(self.path, "333"), {"minutes": 45, "last_played": 1700000999})
        self.assertEqual(gs.read_playtime(self.path, "111")["minutes"], 165)
        gs.vdf_parse(self.path.read_text(encoding="utf-8"))  # still valid

    def test_vdf_to_dict(self):
        d = gs.vdf_to_dict(LOCALCONFIG)
        self.assertEqual(d["Software"]["Valve"]["Steam"]["apps"]["111"]["Playtime"], "165")


class CloudRedirectTests(unittest.TestCase):
    def test_apply_adds_unlocks_and_fixes_crc(self):
        d = {"crc_stats": 3529155722, "stats": [{"id": 1, "value": 1}],
             "achievements": [{"stat_id": 1, "bits": 1, "unlock_times": [T0] + [0] * 31}]}
        self.assertEqual(gs.cr_crc(d), 3529155722)
        stats = {1: {"type": gs.KV_INT, "data": 150994951,
                     "times": {0: T0, 1: T1, 2: T2, 24: T24, 27: T27}}}
        self.assertTrue(gs._cr_apply(d, stats))
        self.assertEqual(d["achievements"][0]["bits"], 150994951)
        self.assertEqual(d["stats"][0]["value"], 150994951)
        self.assertEqual(d["crc_stats"], 2090454770)
        self.assertFalse(gs._cr_apply(d, stats))  # second time: nothing to do

    def test_copy_without_achievement_blocks_gets_them_from_the_schema(self):
        """Assassin's Creed Black Flag Resynced: CloudRedirect's copy had "achievements": [], so an
        unlock put into Steam's file never reached it and could be wiped at the next Steam start."""
        d = {"playtime": {"linux": 2}, "achievements": [], "stats": [], "crc_stats": 0}
        names = {1: ["A"] * 32, 2: ["B"] + [""] * 31}
        stats = {1: {"type": gs.KV_INT, "data": 1 << 22, "times": {22: T0}}}
        p = Path(tempfile.mkdtemp()) / "x.json"
        p.write_text(json.dumps(d))
        self.assertEqual(gs.cr_missing(p, stats), 1)
        self.assertFalse(gs._cr_apply(json.loads(json.dumps(d)), stats))   # no schema: left alone
        self.assertTrue(gs._cr_apply(d, stats, names))
        self.assertEqual([(b["stat_id"], b["bits"], b["unlock_times"][22]) for b in d["achievements"]],
                         [(1, 1 << 22, T0), (2, 0, 0)])
        self.assertEqual(d["achievements"][1]["names"][0], "B")
        self.assertEqual(sorted((s["id"], s["value"]) for s in d["stats"]), [(1, 1 << 22), (2, 0)])
        self.assertEqual(d["crc_stats"], gs.cr_crc(d))
        self.assertEqual(d["playtime"], {"linux": 2})
        self.assertFalse(gs._cr_apply(d, stats, names))   # second time: nothing to do
        self.assertFalse(gs._cr_apply({"achievements": [], "stats": []}, {}, names))  # nothing unlocked

    def test_releasing_a_lock_that_is_already_gone_is_fine(self):
        """Assassin's Creed: saves went up, then "deletefile failed: object not found" on the lock
        marked the whole upload as failed."""
        r = gs.Remote("/nonexistent-gamesync-test")
        gone = gs.GameSyncError("rclone operations/deletefile failed: object not found")
        with mock.patch.object(r, "_rc", side_effect=gone):
            r.delete("42", "lock.json", missing_ok=True)
            with self.assertRaises(gs.GameSyncError):
                r.delete("42", "saves", "x")          # anything else still fails loudly
        with mock.patch.object(r, "_rc", side_effect=gs.GameSyncError("permission denied")):
            with self.assertRaises(gs.GameSyncError):
                r.delete("42", "lock.json", missing_ok=True)


class DetectAppTests(unittest.TestCase):
    def test_from_env_and_args(self):
        old = {k: os.environ.pop(k, None) for k in ("SteamAppId", "SteamGameId", "STEAM_COMPAT_APP_ID")}
        try:
            self.assertEqual(gs.detect_app(["reaper", "SteamLaunch", "AppId=42", "--", "game"]), "42")
            os.environ["SteamAppId"] = "7"
            self.assertEqual(gs.detect_app(["game"]), "7")
        finally:
            for k, v in old.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v


class FakeRemote:
    """In-memory stand-in for Remote, enough for the playtime and backup helpers."""
    def __init__(self, dirs=()):
        self.files, self.dirs, self.calls = {}, list(dirs), []

    def write_json(self, obj, *parts):
        self.files["/".join(parts)] = json.loads(json.dumps(obj))

    def read_json(self, *parts):
        return self.files.get("/".join(parts))

    def list_dirs(self, *parts):
        if len(parts) == 1:            # the game's own folder in the cloud
            return ["saves", "backups"]
        return list(self.dirs)

    def server_copy(self, src, dst):
        self.calls.append(("copy", "/".join(dst)))
        self.dirs.append(dst[-2])

    def purge(self, *parts):
        self.calls.append(("purge", "/".join(parts)))
        self.dirs.remove(parts[-1])


class FakeGame:
    def __init__(self, remote):
        self.app, self.name, self.remote, self.cfg = "42", "Test", remote, {"keep_backups": 2}

    def r(self, *parts):
        return [self.app, *parts]


class HelperTests(unittest.TestCase):
    def test_parallel_keeps_order_and_raises(self):
        self.assertEqual(gs.parallel(lambda: 1, lambda: 2, lambda: 3), [1, 2, 3])
        def boom():
            raise gs.GameSyncError("x")
        with self.assertRaises(gs.GameSyncError):
            gs.parallel(lambda: 1, boom)

    def test_parallel_runs_at_most_8_at_once(self):
        lock, now_, peak = threading.Lock(), [0], [0]
        def step():
            with lock:
                now_[0] += 1
                peak[0] = max(peak[0], now_[0])
            time.sleep(0.05)
            with lock:
                now_[0] -= 1
        gs.parallel(*[step] * 30)
        self.assertLessEqual(peak[0], 8)

    def test_cache_shares_one_read_between_callers(self):
        """issue #1: dashboard + Steam panel refreshing together must not each read the cloud."""
        cache, calls = gs.CloudCache(), []
        def slow():
            calls.append(1)
            time.sleep(0.2)
            return "v"
        out = gs.parallel(*[lambda: cache.get("k", slow)] * 6)
        self.assertEqual(out, ["v"] * 6)
        self.assertEqual(len(calls), 1)

    def test_cache_shares_errors_and_retries_later(self):
        cache, calls = gs.CloudCache(), []
        def bad():
            calls.append(1)
            time.sleep(0.1)
            raise gs.GameSyncError("offline")
        with self.assertRaises(gs.GameSyncError):
            gs.parallel(*[lambda: cache.get("k", bad)] * 4)
        self.assertEqual(len(calls), 1)
        self.assertEqual(cache.get("k", lambda: "ok"), "ok")   # errors aren't cached

    def test_cache_keeps_values_longer_while_playing(self):
        cache = gs.CloudCache(ttl=0)
        cache.get("k", lambda: 1)
        with mock.patch.object(gs, "games_running", return_value=["42"]):
            self.assertEqual(cache.get("k", lambda: 2), 1)
        with mock.patch.object(gs, "games_running", return_value=[]):
            self.assertEqual(cache.get("k", lambda: 3), 3)

    def test_running_marker(self):
        gs.mark_running("42", True)
        self.assertEqual(gs.games_running(), ["42"])
        gs.mark_running("42", False)
        self.assertEqual(gs.games_running(), [])
        (gs.STATE_DIR / "running").mkdir(exist_ok=True)
        (gs.STATE_DIR / "running" / "43").write_text("999999999")   # crashed wrapper
        self.assertEqual(gs.games_running(), [])
        self.assertFalse((gs.STATE_DIR / "running" / "43").exists())

    def test_rclone_server_hiccup_is_retried_later(self):
        """issue #1: one failed call used to switch to slow rclone processes for good."""
        class DownRc:
            def get(self, *a):
                raise gs.RcDown("refused")
        saved = dict(gs._RC)
        try:
            gs._RC.update(client=DownRc(), checked=True, retry_at=0.0)
            r = gs.Remote("/nonexistent-gamesync-test")
            with mock.patch.object(r, "_run", return_value=b"x") as run:
                self.assertEqual(r.cat("a"), b"x")      # fell back to plain rclone
                run.assert_called_once()
            self.assertIsNone(gs._RC["client"])
            self.assertGreater(gs._RC["retry_at"], 0)
            info = {"rc_url": "http://127.0.0.1:1", "rc_user": "u", "rc_pass": "p"}
            with mock.patch.object(gs, "service_info", return_value=info):
                self.assertIsNone(gs.rc_client())       # still waiting
                gs._RC["retry_at"] = time.monotonic() - 1
                self.assertIsInstance(gs.rc_client(), gs.Rc)   # tries the server again
        finally:
            gs._RC.clear()
            gs._RC.update(saved)

    def test_session_playtime_adds_measured_minutes(self):
        g = FakeGame(FakeRemote())
        gs.push_session_playtime(g, base=165, start=1000, end=1000 + 120 * 60 + 59, cld={"minutes": 165})
        self.assertEqual(g.remote.files["42/playtime.json"]["minutes"], 285)
        self.assertEqual(g.remote.files["42/playtime.json"]["last_played"], 1000)

    def test_session_playtime_never_lowers_cloud(self):
        g = FakeGame(FakeRemote())
        gs.push_session_playtime(g, base=100, start=0, end=600, cld={"minutes": 500})
        pt = g.remote.files["42/playtime.json"]
        self.assertEqual(pt["minutes"], 500)
        self.assertEqual(pt["pcs"][gs.this_pc()["id"]]["seconds"], 600)   # but the PC's session counts

    def test_playtime_per_pc(self):
        g = FakeGame(FakeRemote())
        other = {"name": "steamdeck", "os": "SteamOS", "device": "Steam Deck", "seconds": 7200,
                 "sessions": 2, "last_played": 50}
        g.remote.write_json({"minutes": 300, "last_played": 50, "pcs": {"deck0000": other}}, "42", "playtime.json")
        # cld read when the game started is old; the fresh cloud copy (with the Deck) must win
        gs.push_session_playtime(g, base=300, start=1000, end=1000 + 3600 + 30, cld={"minutes": 0})
        gs.push_session_playtime(g, base=360, start=9000, end=9000 + 1800, cld={})
        pt = g.remote.files["42/playtime.json"]
        me = pt["pcs"][gs.this_pc()["id"]]
        self.assertEqual((me["seconds"], me["sessions"], me["last_played"]), (5430, 2, 9000))
        self.assertEqual(pt["pcs"]["deck0000"], other)
        self.assertEqual(pt["minutes"], 390)
        by = gs.playtime_by_pc(pt, 600)
        self.assertEqual([(p["name"], p["minutes"], p["this_pc"]) for p in by["pcs"]],   # most played first
                         [("steamdeck", 120, False), (gs.this_pc()["name"], 90, True)])
        self.assertEqual(by["untracked"], 600 - 210)
        self.assertEqual(gs.playtime_by_pc({}, 100), {"pcs": [], "untracked": 100})
        self.assertEqual(gs.playtime_by_pc({"pcs": {"x": "junk"}}, 5)["pcs"], [])

    def test_steam_exit_upload_keeps_pcs(self):
        g = FakeGame(FakeRemote())
        g.localconfig, g.name = Path("/nonexistent"), "Test"
        g.remote.write_json({"minutes": 10, "last_played": 1, "pcs": {"a": {"seconds": 600}}}, "42", "playtime.json")
        with mock.patch.object(gs, "read_playtime", return_value={"minutes": 99, "last_played": 5}):
            gs.push_playtime(g)
        pt = g.remote.files["42/playtime.json"]
        self.assertEqual((pt["minutes"], pt["pcs"]), (99, {"a": {"seconds": 600}}))

    def test_os_name_and_device(self):
        d = Path(tempfile.mkdtemp())
        (d / "os-release").write_text('NAME="Omarchy"\nPRETTY_NAME="Omarchy"\nID=omarchy\n')
        self.assertEqual(gs.os_name(str(d / "os-release")), "Omarchy")
        (d / "os-release").write_text("PRETTY_NAME='SteamOS'\n")
        self.assertEqual(gs.os_name(str(d / "os-release")), "SteamOS")
        self.assertEqual(gs.os_name(str(d / "missing")), "Linux")
        dmi = d / "dmi"
        dmi.mkdir()
        self.assertEqual(gs.device_kind(str(dmi)), "")
        (dmi / "chassis_type").write_text("3\n")
        self.assertEqual(gs.device_kind(str(dmi)), "Desktop")
        (dmi / "chassis_type").write_text("10\n")
        self.assertEqual(gs.device_kind(str(dmi)), "Laptop")
        (dmi / "product_name").write_text("ROG Ally RC71L_RC71L\n")
        self.assertEqual(gs.device_kind(str(dmi)), "Handheld")
        (dmi / "board_vendor").write_text("Valve\n")
        (dmi / "board_name").write_text("Galileo\n")
        self.assertEqual(gs.device_kind(str(dmi)), "Steam Deck")
        shutil.rmtree(d)

    def test_pc_id_is_a_hash_not_the_machine_id(self):
        pc = gs.this_pc()
        self.assertEqual(len(pc["id"]), 16)
        mid = gs._read("/etc/machine-id")
        if mid:
            self.assertNotIn(pc["id"], mid)

    def test_backup_once_per_revision_and_prune(self):
        rem = FakeRemote(["20260101-000000", "20260102-000000-rev1"])
        g = FakeGame(rem)
        gs.backup_cloud_saves(g, 1)          # rev 1 already backed up
        self.assertEqual(rem.calls, [])
        gs.backup_cloud_saves(g, 2)
        self.assertEqual(rem.calls[0][0], "copy")
        self.assertTrue(rem.calls[0][1].endswith("-rev2/saves"))
        self.assertEqual(rem.calls[1], ("purge", "42/backups/20260101-000000"))
        self.assertEqual(len(rem.dirs), 2)

    def test_backup_that_cant_be_deleted_doesnt_stop_the_others(self):
        olds = ["20260101-000000-rev1", "20260102-000000-rev2", "20260103-000000-rev3", "20260104-000000-rev4"]
        for error, left in (("googleapi: Error 403: appNotAuthorizedToChild", [olds[0], olds[3]]),
                            ("no route to host", olds)):          # offline: no more tries now
            rem = FakeRemote(olds)
            real, tried = rem.purge, []

            def purge(*parts):
                tried.append(parts[-1])
                if parts[-1] == olds[0]:
                    raise gs.GameSyncError(error)
                real(*parts)
            def move_dir(src, dst):
                raise gs.GameSyncError(error)
            rem.purge, rem.move_dir = purge, move_dir
            gs.backup_cloud_saves(FakeGame(rem), 5)                 # must not raise
            self.assertEqual(rem.dirs[:-1], left)
            self.assertTrue(rem.dirs[-1].endswith("-rev5"))
            self.assertEqual(len(tried), 3 if "403" in error else 1)


class SafetyHelperTests(unittest.TestCase):
    """v0.18: both PCs changed the saves / an upload that deletes most cloud files."""

    def test_kept_copies_are_never_pruned_with_backups(self):
        rem = FakeRemote(["20260101-000000-rev1-kept-deck", "20260102-000000-rev1",
                          "20260103-000000-rev2"])
        gs.backup_cloud_saves(FakeGame(rem), 3)
        self.assertIn(("purge", "42/backups/20260102-000000-rev1"), rem.calls)
        self.assertIn("20260101-000000-rev1-kept-deck", rem.dirs)

    def test_backup_names(self):
        b = gs.parse_backup("20260101-120000-rev7-kept-living-room")
        self.assertEqual((b["rev"], b["kept"], b["host"]), (7, True, "living-room"))
        b = gs.parse_backup("20260101-120000-kept-steamdeck")
        self.assertEqual((b["rev"], b["kept"], b["host"]), (None, True, "steamdeck"))
        b = gs.parse_backup("20260101-120000-rev3")
        self.assertEqual((b["rev"], b["kept"]), (3, False))
        self.assertIsNone(gs.parse_backup("20260101-120000-kept-"))

    def test_finds_processes_steam_started_for_a_game(self):
        proc = Path(tempfile.mkdtemp())
        def fake(pid, comm, args, env):
            d = proc / str(pid)
            d.mkdir()
            (d / "comm").write_text(comm + "\n")
            (d / "cmdline").write_bytes(b"\0".join(a.encode() for a in args) + b"\0")
            (d / "environ").write_bytes(b"\0".join(f"{k}={v}".encode() for k, v in env.items()) + b"\0")
        fake(10, "Game.exe", ["Z:\\Game.exe"], {"HOME": "/h", "SteamAppId": "42"})
        fake(11, "fossilize_repla", ["fossilize_replay"], {"SteamAppId": "42"})
        fake(12, "fossilize_replay", ["fossilize_replay"], {"SteamAppId": "42"})
        fake(13, "bash", ["bash"], {"HOME": "/h"})
        fake(14, "wineserver", ["wineserver"], {"STEAM_COMPAT_APP_ID": "99", "SteamAppId": "0"})
        (proc / "self").mkdir()
        found = gs.steam_game_procs(proc)
        shutil.rmtree(proc)
        self.assertEqual(sorted(found), ["42", "99"])
        self.assertEqual(found["99"], [["wineserver"]])
        self.assertNotIn(["fossilize_replay"], found["42"])
        self.assertFalse(gs.launched_by_gamesync(found["42"]))
        self.assertTrue(gs.launched_by_gamesync([["python3", "/x/gamesync", "run", "%command%"]]))
        self.assertFalse(gs.launched_by_gamesync([["python3", "/x/gamesync", "serve"]]))

    def test_bell_items(self):
        old = gs.STATE_DIR
        gs.STATE_DIR = Path(tempfile.mkdtemp())
        try:
            game = mock.MagicMock(app="7", name="Seven")
            game.name = "Seven"
            gs.record(game, "outside", "Started without gamesync", "warn", cloud=False)
            gs.record(game, "failed", "Upload failed: x", "err", cloud=False)
            base = {"installed": True, "configured": False, "lock": None, "saves": {"cloud_rev": 3,
                    "cloud_host": "laptop", "files": 1, "cloud_files": 12}}
            games = [{**base, "app": "7", "name": "Seven", "state": "not-setup"},
                     {**base, "app": "8", "name": "Eight", "state": "conflict", "configured": True},
                     {**base, "app": "9", "name": "Nine", "state": "held", "configured": True},
                     {**base, "app": "10", "name": "Ten", "state": "elsewhere", "configured": True,
                      "lock": {"host": "laptop", "time": gs.now() - 8 * 3600}}]
            checks = [{"id": "cloud", "level": "error", "title": "Can't reach the cloud", "detail": "x"},
                      {"id": "engine", "level": "info", "title": "Fast", "detail": ""}]
            needs = gs.needs_you(games, checks)
            self.assertEqual([n["key"].split(":")[0] for n in needs],
                             ["outside", "failed", "conflict", "held", "lock", "check"])
            self.assertFalse(next(n for n in needs if n["key"].startswith("conflict"))["can_dismiss"])
            # an upload after the failure clears it; setting the game up clears "outside"
            gs.record(game, "upload", "Uploaded saves (rev 4)", cloud=False)
            games[0]["configured"] = True
            self.assertEqual([n["key"].split(":")[0] for n in gs.needs_you(games, [])], ["conflict", "held", "lock"])
            gs.dismiss_need(next(n["key"] for n in gs.needs_you(games, []) if n["key"].startswith("lock")))
            self.assertEqual([n["key"].split(":")[0] for n in gs.needs_you(games, [])], ["conflict", "held"])
            with self.assertRaises(gs.GameSyncError):
                gs.dismiss_need("held:9:3")
        finally:
            shutil.rmtree(gs.STATE_DIR, ignore_errors=True)
            gs.STATE_DIR = old

    def test_events_are_written_once_per_batch(self):
        rem = FakeRemote()
        rem.cat_calls = 0
        game = FakeGame(rem)
        old = gs.STATE_DIR
        gs.STATE_DIR = Path(tempfile.mkdtemp())
        try:
            with mock.patch.object(gs, "_cloud_append") as append:
                with gs.batched_events(game):
                    gs.record(game, "upload", "Uploaded saves (rev 1)")
                    gs.record(game, "achievements", "+1 achievement (1 unlocked)")
                    gs.record(game, "held", "Upload held", "warn", cloud=False)
                    append.assert_not_called()
                self.assertEqual(append.call_count, 1)
                self.assertEqual([e["kind"] for e in append.call_args[0][1]], ["upload", "achievements"])
            self.assertEqual([e["kind"] for e in gs.local_events()], ["upload", "achievements", "held"])
            gs._cloud_append(game, [{"t": 1, "kind": "x"}] * (gs.ACTIVITY_KEEP + 5))
            self.assertEqual(len(rem.files["42/activity.json"]["events"]), gs.ACTIVITY_KEEP)
        finally:
            shutil.rmtree(gs.STATE_DIR, ignore_errors=True)
            gs.STATE_DIR = old

    def test_named_backups_are_never_pruned(self):
        b = gs.parse_backup("20260101-120000-named")
        self.assertEqual((b["named"], b["kept"], b["rev"]), (True, False, None))
        rem = FakeRemote(["20260101-000000-named", "20260102-000000-rev1", "20260103-000000-rev2"])
        gs.backup_cloud_saves(FakeGame(rem), 3)
        self.assertIn("20260101-000000-named", rem.dirs)
        self.assertEqual(gs.clean_label("  before\tthe\n boss \x07 "), "before the boss")
        self.assertEqual(len(gs.clean_label("x" * 200)), 60)

    def test_game_mode_systems(self):
        tmp = Path(tempfile.mkdtemp())
        dmi = tmp / "dmi"
        dmi.mkdir()
        osr = tmp / "os-release"
        cases = [('ID=steamos\nID_LIKE=arch\n', "", True), ('ID=bazzite\nVARIANT_ID=bazzite-deck\n', "", True),
                 ('ID=arch\n', "Jupiter", True), ('ID=arch\n', "", False), ('ID=ubuntu\nID_LIKE=debian\n', "", False)]
        for text, board, want in cases:
            osr.write_text(text)
            (dmi / "board_name").write_text(board)
            (dmi / "board_vendor").write_text("Valve" if board else "")
            self.assertEqual(gs.game_mode_system(str(osr), str(dmi)), want, (text, board))
        shutil.rmtree(tmp)
        with mock.patch.object(gs, "game_mode_system", return_value=True):
            with mock.patch.object(gs, "linger_on", return_value=False):
                c = gs.game_mode_check()
                self.assertEqual((c["level"], c["fix"]["id"]), ("warn", "linger"))
            with mock.patch.object(gs, "linger_on", return_value=True):
                self.assertEqual(gs.game_mode_check()["level"], "ok")
            with mock.patch.object(gs, "linger_on", return_value=None):
                self.assertIsNone(gs.game_mode_check())
        with mock.patch.object(gs, "game_mode_system", return_value=False):
            self.assertIsNone(gs.game_mode_check())                 # a desktop: nothing to say

    def test_linger_fix(self):
        ok = mock.MagicMock(returncode=0, stdout="", stderr="")
        with mock.patch.object(gs.subprocess, "run", return_value=ok) as run, \
             mock.patch.object(gs, "linger_on", return_value=True):
            self.assertIn("keeps running", gs.do_fix("linger", {}))
        self.assertEqual(run.call_args[0][0], ["loginctl", "enable-linger"])
        bad = mock.MagicMock(returncode=1, stdout="", stderr="denied")
        with mock.patch.object(gs.subprocess, "run", return_value=bad), self.assertRaises(gs.GameSyncError):
            gs.do_fix("linger", {})

    def test_shrinks(self):
        meta = {"files": 12, "bytes": 16000}
        self.assertTrue(gs.shrinks(meta, 0, 0))
        self.assertTrue(gs.shrinks(meta, 5, 7000))
        self.assertFalse(gs.shrinks(meta, 5, 15000))    # files merged: same size
        self.assertFalse(gs.shrinks(meta, 10, 1000))    # one save slot deleted
        self.assertFalse(gs.shrinks({"files": 3, "bytes": 300}, 2, 100))   # only 1 file fewer
        one = {"files": 2, "bytes": 3317101}            # one real save + a 1-byte playtime.txt
        self.assertTrue(gs.shrinks(one, 1, 1))          # the real save is gone
        self.assertFalse(gs.shrinks(one, 1, 3317100))   # the small file is gone
        self.assertFalse(gs.shrinks(one, 2, 1000))      # same files, smaller: a new game
        self.assertFalse(gs.shrinks({"files": 1, "bytes": 0}, 1, 0))
        self.assertFalse(gs.shrinks({"rev": 4}, 0, 0))  # uploaded before v0.18: unknown


@unittest.skipUnless(shutil.which("rclone"), "needs rclone")
class RunEndToEndTests(unittest.TestCase):
    """Two fake PCs share a local folder as the 'cloud' (rclone accepts local paths)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cloud = self.tmp / "cloud"
        self.old = {k: os.environ.get(k) for k in ("GAMESYNC_STEAM_ROOT", "GAMESYNC_ACCOUNT_ID")}
        self.old_state = (gs.STATE_DIR, gs.LOG_FILE, gs.notify, gs.CONFIG_FILE)
        self.old_sig = {s: signal.getsignal(s) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
        self.notes = []
        gs.notify = lambda title, body, urgent=False: self.notes.append(title)
        os.environ["GAMESYNC_ACCOUNT_ID"] = "1"

    def tearDown(self):
        gs.STATE_DIR, gs.LOG_FILE, gs.notify, gs.CONFIG_FILE = self.old_state
        for s, h in self.old_sig.items():
            signal.signal(s, h)
        for k, v in self.old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def use_pc(self, name):
        root = self.tmp / name / "Steam"
        (root / "userdata/1/42/remote").mkdir(parents=True, exist_ok=True)
        (root / "userdata/1/config").mkdir(parents=True, exist_ok=True)
        (root / "userdata/1/config/localconfig.vdf").write_text(LOCALCONFIG.replace('"111"', '"42"'))
        os.environ["GAMESYNC_STEAM_ROOT"] = str(root)
        gs.STATE_DIR = self.tmp / name / "state"
        gs.LOG_FILE = gs.STATE_DIR / "gamesync.log"
        return root / "userdata/1/42/remote"

    def run_game(self, code):
        cfg = self.tmp / "config.json"
        cfg.write_text(json.dumps({"remote": str(self.cloud)}))
        gs.CONFIG_FILE = cfg
        return gs.main(["run", "--app", "42", "--", sys.executable, "-c", code])

    def test_save_on_one_pc_continue_on_other(self):
        saves_a = self.use_pc("pc-a")
        write = "import sys,pathlib; pathlib.Path(sys.argv[1], 'slot.save').write_text(sys.argv[2])"
        self.assertEqual(self.run_game(write.replace("sys.argv[1]", repr(str(saves_a)))
                                       .replace("sys.argv[2]", "'level 1'")), 0)
        self.assertEqual(self.run_game(write.replace("sys.argv[1]", repr(str(saves_a)))
                                       .replace("sys.argv[2]", "'level 2'")), 0)
        meta = json.loads((self.cloud / "42/meta.json").read_text())
        self.assertEqual(meta["rev"], 2)
        self.assertFalse((self.cloud / "42/lock.json").exists())
        backups = sorted(d.name for d in (self.cloud / "42/backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].endswith("-rev1"))
        self.assertEqual((self.cloud / "42/backups" / backups[0] / "saves/slot.save").read_text(), "level 1")
        self.assertEqual(json.loads((self.cloud / "42/playtime.json").read_text())["minutes"], 165)
        follow = json.loads((gs.STATE_DIR / "playtime-follow/42").read_text())
        self.assertEqual(follow["minutes"], 165)   # the service will upload Steam's number later

        saves_b = self.use_pc("pc-b")
        check = f"import pathlib,sys; sys.exit(0 if pathlib.Path({str(saves_b)!r}, 'slot.save').read_text() == 'level 2' else 3)"
        self.assertEqual(self.run_game(check), 0)
        self.assertEqual(self.notes, [])

    # ---- v0.18: both PCs changed the saves
    def _two_pcs_changed(self):
        """pc-a saves 'level 1'; pc-b continues to 'b progress'; pc-a played offline meanwhile."""
        write = "import pathlib; pathlib.Path({!r}, 'slot.save').write_text({!r})"
        saves_a = self.use_pc("pc-a")
        self.assertEqual(self.run_game(write.format(str(saves_a), "level 1")), 0)
        saves_b = self.use_pc("pc-b")
        self.assertEqual(self.run_game(write.format(str(saves_b), "b progress")), 0)
        saves_a = self.use_pc("pc-a")
        (saves_a / "slot.save").write_text("a offline")   # never uploaded
        return saves_a

    def test_both_changed_nothing_is_overwritten_without_a_choice(self):
        saves_a = self._two_pcs_changed()
        check = f"import pathlib,sys; sys.exit(0 if pathlib.Path({str(saves_a)!r}, 'slot.save').read_text() == 'a offline' else 3)"
        with mock.patch.object(gs, "CHOICE_WAIT", 1):
            self.assertEqual(self.run_game(check), 0)   # no choice: plays this PC's saves
        self.assertIn("Test: which saves do you want?".replace("Test", gs.Game("42", {"remote": str(self.cloud)}).name),
                      self.notes)
        self.assertTrue(any("saves changed on two PCs" in n for n in self.notes))
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "b progress")
        self.assertFalse((self.cloud / "42/lock.json").exists())
        self.assertFalse(any((gs.STATE_DIR / "conflicts").glob("*")))

        # the dashboard shows it, and the choice keeps the other side as a backup
        game = gs.Game("42", {"remote": str(self.cloud)})
        meta = gs.cloud_meta(game)
        self.assertTrue(gs.both_changed(game, meta, []))
        self.assertEqual(gs.main(["resolve", "42", "cloud"]), 0)
        self.assertEqual((saves_a / "slot.save").read_text(), "b progress")
        kept = [d for d in (self.cloud / "42/backups").iterdir() if "-kept-" in d.name]
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0] / "saves/slot.save").read_text(), "a offline")
        self.assertFalse(gs.both_changed(game, gs.cloud_meta(game), []))

    def test_both_changed_keep_this_pc_during_launch(self):
        saves_a = self._two_pcs_changed()
        check = f"import pathlib,sys; sys.exit(0 if pathlib.Path({str(saves_a)!r}, 'slot.save').read_text() == 'a offline' else 3)"
        with mock.patch.object(gs, "wait_for_choice", lambda game, meta: "local"):
            self.assertEqual(self.run_game(check), 0)
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "a offline")
        kept = [d for d in (self.cloud / "42/backups").iterdir() if "-kept-" in d.name]
        self.assertEqual(len(kept), 1)
        self.assertRegex(kept[0].name, r"-rev2-kept-")
        self.assertEqual((kept[0] / "saves/slot.save").read_text(), "b progress")
        self.assertFalse(any("two PCs" in n for n in self.notes))

    def test_only_cloud_changed_still_downloads_quietly(self):
        write = "import pathlib; pathlib.Path({!r}, 'slot.save').write_text({!r})"
        saves_a = self.use_pc("pc-a")
        self.run_game(write.format(str(saves_a), "level 1"))
        saves_b = self.use_pc("pc-b")
        self.run_game(write.format(str(saves_b), "b progress"))
        saves_a = self.use_pc("pc-a")
        check = f"import pathlib,sys; sys.exit(0 if pathlib.Path({str(saves_a)!r}, 'slot.save').read_text() == 'b progress' else 3)"
        self.assertEqual(self.run_game(check), 0)
        self.assertEqual(self.notes, [])

    def test_choice_from_the_dashboard_reaches_the_waiting_launch(self):
        self.use_pc("pc-a")
        game = gs.Game("42", {"remote": str(self.cloud)})
        ask, ans = gs._conflict_files("42")
        gs.write_atomic(ask, json.dumps({"pid": os.getpid(), "until": gs.now() + 60}).encode())
        self.assertTrue(gs.launch_waiting("42"))
        gs.choose_saves(game, "cloud")
        self.assertEqual(ans.read_text(), "cloud")
        ask.unlink()
        self.assertIsNone(gs.launch_waiting("42"))

    def test_older_gamesync_state_learns_the_common_saves(self):
        saves_a = self.use_pc("pc-a")
        self.run_game("import pathlib; pathlib.Path({!r}, 'slot.save').write_text('x')".format(str(saves_a)))
        game = gs.Game("42", {"remote": str(self.cloud)})
        st = game.state()
        st.pop("agreed")
        game.state_file.write_text(json.dumps(st))     # as gamesync 0.17 left it
        gs.pull_saves(game)                             # up to date: learns it from the cloud
        self.assertEqual(game.state()["agreed"], gs.cloud_meta(game)["digest"])

    # ---- v0.19: a game started without gamesync
    def test_game_started_without_gamesync_is_uploaded_when_it_closes(self):
        saves_a = self.use_pc("pc-a")
        (saves_a / "slot.save").write_text("played without the wrapper")
        cfg = {"remote": str(self.cloud)}
        procs = {"42": [["/usr/bin/wine", "Game.exe"]], "777": [["other.exe"]]}
        clock = [gs.now()]
        watch = gs.OutsideSessions(cfg, lambda: ["42"], procs=lambda: procs)
        with mock.patch.object(gs, "now", lambda: clock[0]):
            self.assertEqual(watch.tick(), ["42"])                     # 777 isn't a gamesync game
            self.assertTrue(any("started without gamesync" in n for n in self.notes))
            self.assertEqual(json.loads((self.cloud / "42/lock.json").read_text())["host"],
                             gs.socket.gethostname())
            self.assertIn("42", gs.games_running())
            procs.clear()
            clock[0] += 5
            self.assertEqual(watch.tick(), [])                         # a short gap isn't the end
            clock[0] += gs.OUTSIDE_GRACE
            self.assertEqual(watch.tick(), ["42"])
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "played without the wrapper")
        self.assertFalse((self.cloud / "42/lock.json").exists())
        self.assertNotIn("42", gs.games_running())

    def _outside_session(self, clock):
        """A game started without gamesync that already saved. Returns (saves, procs, watch)."""
        saves = self.use_pc("pc-a")
        write = "import pathlib; pathlib.Path({!r}, 'slot.save').write_text('level 1')"
        self.assertEqual(self.run_game(write.format(str(saves))), 0)         # rev 1
        procs = {"42": [["/usr/bin/wine", "Game.exe"]]}
        watch = gs.OutsideSessions({"remote": str(self.cloud)}, lambda: ["42"], procs=lambda: procs)
        self.assertEqual(watch.tick(), ["42"])
        (saves / "slot.save").write_text("level 2")
        clock[0] += 600
        self.assertEqual(watch.tick(), [])
        return saves, procs, watch

    def test_reopened_with_gamesync_the_new_session_uploads(self):
        clock = [gs.now()]
        with mock.patch.object(gs, "now", lambda: clock[0]):
            saves, procs, watch = self._outside_session(clock)
            procs["42"] = [["/usr/bin/python3", "/x/gamesync", "run", "%command%"], ["Game.exe"]]
            note = gs.STATE_DIR / "running/42"
            note.write_text("1")                                        # the new launch's own pid
            clock[0] += 5                                               # sooner than OUTSIDE_GRACE
            self.assertEqual(watch.tick(), ["42"])
            self.assertEqual(note.read_text(), "1")
            self.assertTrue((self.cloud / "42/lock.json").exists())     # the new session's lock stays
            self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "level 1")
            sessions = json.loads((self.cloud / "42/playtime.json").read_text())["sessions"]
            self.assertEqual(sessions[-1]["seconds"], 600)              # the time played still counts
            note.unlink()
            self.assertEqual(self.run_game("pass"), 0)
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "level 2")
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["rev"], 2)
        self.assertFalse((self.cloud / "42/lock.json").exists())

    def test_reopened_while_the_service_is_about_to_upload(self):
        clock = [gs.now()]
        with mock.patch.object(gs, "now", lambda: clock[0]):
            saves, procs, watch = self._outside_session(clock)
            procs.clear()
            clock[0] += gs.OUTSIDE_GRACE
            with gs.syncing_here("42") as ours:                         # `gamesync run` is starting
                self.assertTrue(ours)
                self.assertEqual(watch.tick(), ["42"])
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["rev"], 1)
        self.assertTrue((self.cloud / "42/lock.json").exists())

    def test_run_waits_for_the_upload_of_the_last_session(self):
        clock = [gs.now()]
        with mock.patch.object(gs, "now", lambda: clock[0]):
            saves, procs, watch = self._outside_session(clock)
            procs.clear()
            clock[0] += gs.OUTSIDE_GRACE
            started, real = threading.Event(), gs.after_game

            def slow(*a, **kw):
                started.set()
                gs.time.sleep(0.5)
                return real(*a, **kw)
            with mock.patch.object(gs, "after_game", slow):
                service = threading.Thread(target=watch.tick)
                service.start()
                self.assertTrue(started.wait(10))
                code = f"import pathlib; pathlib.Path({str(saves)!r}, 'slot.save').write_text('level 3')"
                self.assertEqual(self.run_game(code), 0)
                service.join(20)
        self.assertIn("waiting for the last session's upload", gs.LOG_FILE.read_text())
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "level 3")
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["rev"], 3)   # 2 = service
        self.assertFalse((self.cloud / "42/lock.json").exists())

    def test_syncing_here(self):
        self.use_pc("pc-a")
        with gs.syncing_here("42") as a, gs.syncing_here("42") as b, gs.syncing_here("43") as other:
            self.assertEqual((a, b, other), (True, False, True))
        with gs.syncing_here("42") as again:
            self.assertTrue(again)

    def test_launches_through_gamesync_are_left_alone(self):
        self.use_pc("pc-a")
        procs = {"42": [["/usr/bin/python3", "/home/me/.local/bin/gamesync", "run", "gamemoderun", "x"],
                        ["Game.exe"]]}
        watch = gs.OutsideSessions({"remote": str(self.cloud)}, lambda: ["42"], procs=lambda: procs)
        self.assertEqual(watch.tick(), [])
        self.assertEqual(self.notes, [])

    def test_steams_install_script_before_the_game_is_left_alone(self):
        self.use_pc("pc-a")
        script = {"42": [["/steam/steamrt64/reaper", "SteamLaunch", "AppId=42", "Install=1", "--",
                          "/proton", "run", "/steam/legacycompat/iscriptevaluator.exe", "x.vdf"],
                         ["C:\\Program Files (x86)\\Steam\\legacycompat\\iscriptevaluator.exe"]]}
        procs = dict(script)
        clock = [gs.now()]
        watch = gs.OutsideSessions({"remote": str(self.cloud)}, lambda: ["42"], procs=lambda: procs)
        with mock.patch.object(gs, "now", lambda: clock[0]):
            self.assertEqual(watch.tick(), [])                         # install script: not the game
            procs.clear()
            procs["42"] = [["wineserver"]]                            # left over for a moment
            clock[0] += 5
            self.assertEqual(watch.tick(), [])
            procs["42"] = [["/usr/bin/python3", "/x/gamesync", "run", "%command%"], ["Game.exe"]]
            clock[0] += 3
            self.assertEqual(watch.tick(), [])                         # then the real launch
            procs.clear()
            procs["42"] = [["/usr/bin/wine", "Game.exe"]]             # much later, really outside
            clock[0] += gs.INSTALL_GRACE
            self.assertEqual(watch.tick(), ["42"])
        self.assertTrue(gs.install_script(script["42"][1:]))
        self.assertFalse(gs.install_script([["reaper", "SteamLaunch", "AppId=42", "--", "Game.exe"]]))
        gs.mark_running("42", False)

    # ---- v0.21: activity from both PCs
    def test_activity_shows_both_pcs(self):
        write = "import pathlib; pathlib.Path({!r}, 'slot.save').write_text({!r})"
        cfg = {"remote": str(self.cloud)}
        saves_a = self.use_pc("pc-a")
        with mock.patch.dict(gs._PC, {"id": "aaaa", "name": "pc-a", "os": "Omarchy", "device": "Desktop"}):
            self.assertEqual(self.run_game(write.format(str(saves_a), "a")), 0)
        saves_b = self.use_pc("pc-b")
        with mock.patch.dict(gs._PC, {"id": "bbbb", "name": "pc-b", "os": "SteamOS", "device": "Steam Deck"}):
            self.assertEqual(self.run_game(write.format(str(saves_b), "b")), 0)
            feed = gs.activity_feed(cfg, gs.CloudCache())
        seen = [(e["kind"], e["pc_name"], e["mine"]) for e in feed["events"] if e["kind"] != "session"]
        self.assertIn(("upload", "pc-b", True), seen)
        self.assertIn(("download", "pc-b", True), seen)
        self.assertIn(("upload", "pc-a", False), seen)          # from the cloud: the other PC's
        self.assertEqual(sum(1 for k, pc, _ in seen if k == "upload" and pc == "pc-b"), 1)   # not doubled
        cloud = json.loads((self.cloud / "42/activity.json").read_text())["events"]
        self.assertEqual([(e["kind"], e["pc_name"]) for e in cloud],
                         [("upload", "pc-a"), ("download", "pc-b"), ("upload", "pc-b")])

    # ---- v0.20: named backups
    def test_named_backup_restore_and_delete(self):
        saves_a = self.use_pc("pc-a")
        write = "import pathlib; pathlib.Path({!r}, 'slot.save').write_text({!r})"
        self.assertEqual(self.run_game(write.format(str(saves_a), "before boss")), 0)
        self.assertEqual(gs.main(["backup", "42", "before", "the", "boss"]), 0)
        cfg = {"remote": str(self.cloud)}
        game = gs.Game("42", cfg)
        named = [d.name for d in (self.cloud / "42/backups").iterdir() if d.name.endswith("-named")]
        self.assertEqual(len(named), 1)
        self.assertEqual((self.cloud / "42/backups" / named[0] / "saves/slot.save").read_text(), "before boss")
        label = gs.named_labels(game)[named[0]]
        self.assertEqual((label["label"], label["from"], label["rev"]), ("before the boss", "pc", 1))
        # played on, many times: the named one stays, the normal ones get pruned
        for i in range(7):
            self.assertEqual(self.run_game(write.format(str(saves_a), f"after {i}")), 0)
        self.assertTrue((self.cloud / "42/backups" / named[0]).is_dir())
        # restore it, then delete it
        gs.do_action("42", "restore", {"backup": named[0]}, cfg)
        self.assertEqual((saves_a / "slot.save").read_text(), "before boss")
        self.assertEqual((self.cloud / "42/saves/slot.save").read_text(), "before boss")
        normal = next(d.name for d in (self.cloud / "42/backups").iterdir() if d.name.endswith(tuple("0123456789")))
        with self.assertRaises(gs.GameSyncError):
            gs.delete_backup(game, normal)                            # gamesync cleans those up itself
        gs.do_action("42", "delete-backup", {"backup": named[0]}, cfg)
        self.assertFalse((self.cloud / "42/backups" / named[0]).exists())
        self.assertEqual(gs.named_labels(game), {})
        with self.assertRaises(gs.GameSyncError):
            gs.backup_now(game, "   ")                                # needs a name
        gs.write_lock(game)
        with self.assertRaises(gs.GameSyncError):
            gs.backup_now(game, "mid-game")                           # the game is open here

    # ---- v0.18: an upload that would delete most of the cloud saves
    def test_upload_held_when_save_files_vanish(self):
        saves_a = self.use_pc("pc-a")
        make = "import pathlib\nfor i in range(4): pathlib.Path({!r}, f's{{i}}.save').write_text('x' * 500)"
        self.assertEqual(self.run_game(make.format(str(saves_a))), 0)
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["files"], 4)
        wipe = "import pathlib\nfor i in range(1, 4): pathlib.Path({!r}, f's{{i}}.save').unlink()"
        self.assertEqual(self.run_game(wipe.format(str(saves_a))), 0)
        self.assertIn("{}: upload held".format(gs.Game("42", {"remote": str(self.cloud)}).name), self.notes)
        self.assertEqual(len(list((self.cloud / "42/saves").iterdir())), 4)
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["rev"], 1)
        self.assertEqual(gs.main(["push", "--force", "42"]), 0)   # "Upload anyway"
        self.assertEqual(len(list((self.cloud / "42/saves").iterdir())), 1)

    def test_upload_held_when_the_only_real_save_vanishes(self):
        saves_a = self.use_pc("pc-a")
        make = "import pathlib; d = pathlib.Path({!r}); (d / 'slot.bin').write_text('x' * 5000); (d / 'time.txt').write_text('1')"
        self.assertEqual(self.run_game(make.format(str(saves_a))), 0)
        wipe = "import pathlib; pathlib.Path({!r}, 'slot.bin').unlink()"
        self.assertEqual(self.run_game(wipe.format(str(saves_a))), 0)
        self.assertTrue(any("upload held" in n for n in self.notes))
        self.assertEqual((self.cloud / "42/saves/slot.bin").read_text(), "x" * 5000)
        self.assertEqual(json.loads((self.cloud / "42/meta.json").read_text())["rev"], 1)


def make_steam(root: Path, launch="MANGOHUD=1 %command%"):
    """A tiny fake Steam folder: one installed game (42) with saves, art and achievements."""
    (root / "userdata/1/42/remote").mkdir(parents=True)
    (root / "userdata/1/42/remote/slot.save").write_text("level 1")
    (root / "userdata/1/config").mkdir(parents=True)
    (root / "userdata/1/config/localconfig.vdf").write_text(
        LOCALCONFIG.replace('"111"', '"42"').replace("MANGOHUD=1 %command%", launch))
    (root / "steamapps").mkdir()
    (root / "steamapps/appmanifest_42.acf").write_text('"AppState"\n{\n\t"appid"\t\t"42"\n\t"name"\t\t"Test Game"\n}\n')
    (root / "steamapps/appmanifest_7.acf").write_text('"AppState"\n{\n\t"appid"\t\t"7"\n\t"name"\t\t"Proton 9.0"\n}\n')
    art = root / "appcache/librarycache/42/abc"
    art.mkdir(parents=True)
    (art / "library_header.jpg").write_bytes(b"\xff\xd8fakejpeg")
    K = gs
    def ach(bit, name, hidden="0"):
        return (str(bit), K.KV_NONE, [("bit", K.KV_INT, bit), ("name", K.KV_STRING, f"ACH_{bit}"), ("display", K.KV_NONE, [
            ("name", K.KV_NONE, [("english", K.KV_STRING, name)]), ("hidden", K.KV_STRING, hidden),
            ("icon", K.KV_STRING, "a" * 40 + ".jpg")])])
    schema = [("42", K.KV_NONE, [("stats", K.KV_NONE, [("1", K.KV_NONE, [
        ("id", K.KV_INT, 1), ("bits", K.KV_NONE, [ach(0, "First"), ach(1, "Second", "1"), ach(2, "Third")])])])])]
    (root / "appcache/stats").mkdir(parents=True)
    (root / "appcache/stats/UserGameStatsSchema_42.bin").write_bytes(K.kv_dump(schema))
    (root / "appcache/stats/UserGameStats_1_42.bin").write_bytes(
        K.stats_to_bin({1: {"type": K.KV_INT, "data": 0b101, "times": {0: T0, 2: T1}}}))


class FakeSteamCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        make_steam(self.tmp / "Steam")
        self.old_env = {k: os.environ.get(k) for k in ("GAMESYNC_STEAM_ROOT", "GAMESYNC_ACCOUNT_ID")}
        os.environ.update(GAMESYNC_STEAM_ROOT=str(self.tmp / "Steam"), GAMESYNC_ACCOUNT_ID="1")
        self.cfg = {"remote": str(self.tmp / "cloud"), "keep_backups": 5, "cloudredirect": "off"}

    def tearDown(self):
        for k, v in self.old_env.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)


class UbisoftEmulatorTests(FakeSteamCase):
    """Assassin's Creed Black Flag Resynced: the game unlocks through Ubisoft's API; the Goldberg
    UplayEmu keeps them in its own achievements.json, by Ubisoft id, with Steam's API name."""

    def setUp(self):
        super().setUp()
        steam = self.tmp / "Steam"
        acf = steam / "steamapps/appmanifest_42.acf"
        acf.write_text(acf.read_text().replace("}", '\t"installdir"\t\t"TestGame"\n}'))
        self.emu = steam / "steamapps/compatdata/42/pfx/drive_c/users/steamuser/AppData/Roaming/Goldberg UplayEmu Saves/66088"
        self.emu.mkdir(parents=True)
        (self.emu / "achievements.json").write_text(json.dumps({
            "1": {"name": "ACH_0", "displayName": "First", "earned": False},
            "2": {"name": "ACH_1", "displayName": "Second", "earned": True, "earned_time": T2},
            "9": {"name": "NOT_IN_STEAM", "earned": 1, "earned_time": T2},   # the real files say 1
            "3": {"name": "ACH_2", "earned": 0},
        }))

    def test_emulator_unlocks_count_as_this_pcs_achievements(self):
        g = gs.Game("42", self.cfg)
        self.assertEqual(gs.upc_unlocks(g), {"ACH_1": T2, "NOT_IN_STEAM": T2})
        self.assertEqual(gs.local_stats(g)[1]["times"], {0: T0, 1: T2, 2: T1})
        self.assertEqual(gs.steam_stats(g)[1]["times"], {0: T0, 2: T1})   # Steam's file untouched
        gs.restore_stats(g)                                                 # Steam closed: written
        self.assertEqual(gs.steam_stats(g)[1]["times"], {0: T0, 1: T2, 2: T1})

    def test_no_emulator_or_broken_file_changes_nothing(self):
        g = gs.Game("42", self.cfg)
        (self.emu / "achievements.json").write_text("{not json")
        self.assertEqual(gs.upc_unlocks(g), {})
        self.assertEqual(gs.local_stats(g), gs.steam_stats(g))


class SteamEmulatorTests(FakeSteamCase):
    """Onimusha: Way of the Sword: the Goldberg Steam emulator keeps the unlocks in its own
    folder, by Steam's API name, and Steam never hears about them."""

    def setUp(self):
        super().setUp()
        steam = self.tmp / "Steam"
        acf = steam / "steamapps/appmanifest_42.acf"
        acf.write_text(acf.read_text().replace("}", '\t"installdir"\t\t"TestGame"\n}'))
        self.appdata = steam / "steamapps/compatdata/42/pfx/drive_c/users/steamuser/AppData/Roaming"
        self.write("GSE Saves", "42", {"ACH_0": {"earned": False, "earned_time": 0},
                                       "ACH_1": {"earned": True, "earned_time": T2},
                                       "NOT_IN_STEAM": {"earned": True, "earned_time": T2}})

    def write(self, folder, app, data):
        f = self.appdata / folder / app / "achievements.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(data if isinstance(data, str) else json.dumps(data))

    def test_unlocks_reach_steams_file(self):
        g = gs.Game("42", self.cfg)
        self.assertEqual(gs.gse_unlocks(g), {"ACH_1": T2, "NOT_IN_STEAM": T2})
        self.assertEqual(gs.local_stats(g)[1]["times"], {0: T0, 1: T2, 2: T1})
        self.assertEqual(gs.steam_stats(g)[1]["times"], {0: T0, 2: T1})   # Steam's file untouched
        gs.restore_stats(g)                                                 # Steam closed: written
        self.assertEqual(gs.steam_stats(g)[1]["times"], {0: T0, 1: T2, 2: T1})

    def test_game_steam_has_no_unlocks_for(self):
        g = gs.Game("42", self.cfg)
        g.stats_bin.unlink()
        self.assertEqual(gs.local_stats(g)[1]["times"], {1: T2})

    def test_older_folder_and_other_games(self):
        g = gs.Game("42", self.cfg)
        self.write("Goldberg SteamEmu Saves", "42", {"ACH_1": {"earned": True, "earned_time": T1}})
        self.write("GSE Saves", "43", {"ACH_0": {"earned": True, "earned_time": T1}})
        self.assertEqual(gs.gse_unlocks(g), {"ACH_1": min(T1, T2), "NOT_IN_STEAM": T2})

    def test_broken_file_changes_nothing(self):
        g = gs.Game("42", self.cfg)
        for bad in ("{not json", "[]", '{"ACH_1": 1}'):
            self.write("GSE Saves", "42", bad)
            self.assertEqual(gs.gse_unlocks(g), {})
            self.assertEqual(gs.local_stats(g), gs.steam_stats(g))


# A small database written by rusty-leveldb 4.0.2 (the library Hydra uses): games 100-130 in a
# table, then a newer value for 130 in the log.
HYDRA_DB_TGZ = (
    "H4sIAAAAAAAAA+2YTUwTQRiGZ7YFBJQC/rRUwXZjolFsdma328INCJAewNhiPG/pQkq2XdIuIsEa72jiRU+YGONJOeDPQU08GONB"
    "PXjgYmK8ePLqmcS4LRVDnfBNoi2azJtsN9OZfWaSybMzs4riRotY9iyqW8pd6JpWubupvbuVMUSiKlFj0ZiqUqQQohAdhZT6DelX"
    "FoqOUQiFUMG2nd3aQfX/aRKll2kFYblaxOWrMzxr5MxiuOiYRm6QqErXsuxkHcuUB+W8uWgW5NJeDlnkL6biXzRiZdL17WMX/3Wq"
    "Rn/zX6HC/4akQwobhhG+jMNb5eUS9qd2+K8oGFfrZDs9Z047iYz7JnD/l/u33wvj7hOhmp+tFvOWsTSVzZmJ/ETWsrJFc9rOZ4ry"
    "oF6e+5KvNUWwxMQTEE948BR7mHgK4ikPXsVeJl4F8SoPXsNNTLwG4jUefBQ3M/FREB/lweu4hYnXQbzOg4/hfUx8DMTHePBx3MrE"
    "x0F8nAc/gNuY+AEQPwDiO9pSRMHtLD4BtSWc2u5n4kFtCae2B5h4UFvCqW0HEw9qSzi19THxoLYE1hYFUjs3aCSKO5m9gRYTTou7"
    "mHjQYsJpcTcTD1pMOC0+yMSDFhNOiw8x8aDFhMtiquDDLD4FLaacFh9h4kGLKafFfiYetJhyWhxg4kGLKafFPUw8aDHlXHyDTDyo"
    "LeXU9igTD2pLObU9xsSD2lJObXuZeFBbyqltHxMPaku5tFUVfJzFV0FtVVhb5JPKC8CMu2kPVTupHMifuFvFp+6aX9nvrn3YuP51"
    "6FnwVXfQs54Mn34s3Z27OXwO3zvdJT1Mfs88Ov8u9eLk2/SDjS/xpubKLvCMe7WjmdW+diR7ZrKWYxYilnnJdA+HkeEFt5zND1u2"
    "nRurVNHPfq38VOVscP/U1TXk82wNa+nnsNBH/3aLzRvrr28HlPeB6rTuloub11ZOLIx/gluK/GFGLiSTo5NTde0D/P5HlZrzv6JT"
    "cf5vSCaGJhNjo6mps5WJIG17PR6RxqZm/uvSB+Q/UbXa73+aKvxvSG5def5GRhgHtxf6JcdcdHccI3Zu3igYjl2QkEfyopVvq739"
    "CEveVuRp9oZbpKY7PR07Px36anYlIiIiIiIiIiIiIiIiIv9OfgCjx1JjACgAAA==")


class HydraTests(FakeSteamCase):
    """Steam's playtime and achievements -> Hydra Launcher's library, one way."""

    def setUp(self):
        super().setUp()
        self.old = gs.HYDRA_DIR, gs.STATE_DIR
        gs.HYDRA_DIR, gs.STATE_DIR = self.tmp / "hydra", self.tmp / "state"
        self.db = gs.HYDRA_DIR / "hydra-db"
        self.db.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(HYDRA_DB_TGZ))) as tar:
            tar.extractall(self.db, filter="data")
        steam = self.tmp / "Steam"
        acf = steam / "steamapps/appmanifest_42.acf"
        acf.write_text(acf.read_text().replace("}", '\t"installdir"\t\t"TestGame"\n}'))
        self.pfx = steam / "steamapps/compatdata/42/pfx"
        self.home = self.pfx / "drive_c/users/steamuser"
        self.home.mkdir(parents=True)
        self.lc = steam / "userdata/1/config/localconfig.vdf"
        self.steam_time("42", 600)

    def tearDown(self):
        gs.HYDRA_DIR, gs.STATE_DIR = self.old
        super().tearDown()

    def steam_time(self, app, minutes, last=1798146316):
        gs.write_playtime(self.lc, app, minutes, last)

    def put(self, app, **g):
        gs.ldb_write(self.db, {gs.HYDRA_GAMES + app.encode(): json.dumps({"objectId": app, "title": "Game " + app, **g}).encode()},
                     gs.HYDRA_GAMES)

    def game(self, app="42"):
        return gs.hydra_games()[app]

    # ---- the Hub's Play button through Hydra
    def test_play_through_hydra_only_for_the_steam_copy(self):
        root = gs.find_steam_root()
        steam = self.tmp / "Steam/steamapps/common/TestGame"
        other = self.tmp / "Games/TestGame"
        for folder in (steam, other, steam.parent / "TestGame 2"):
            folder.mkdir(parents=True)
            (folder / "game.exe").write_text("x")
        on = {"play_via_hydra": True}
        for exe, works in ((steam / "game.exe", True), (other / "game.exe", False), (steam / "gone.exe", False),
                           (steam.parent / "TestGame 2/game.exe", False), (None, False)):
            self.put("42", executablePath=str(exe) if exe else None)
            self.assertEqual(gs.hydra_playable(root, on), {"42"} if works else set(), exe)
        self.put("42", executablePath=str(steam / "game.exe"))
        self.assertEqual(gs.hydra_playable(root, {}), set())   # off by default
        for options, works in (("MANGOHUD=1 %command%", True), ("", True), ("%command% --steamless", False), ("-windowed", False)):
            self.put("42", executablePath=str(steam / "game.exe"), launchOptions=options)
            self.assertEqual(gs.hydra_playable(root, on), {"42"} if works else set(), options)
        self.put("42", executablePath=str(steam / "game.exe"), launchOptions=None)

        spawned = []
        with mock.patch.object(gs, "_spawn_desktop", lambda argv, what, stays=False: spawned.append((argv, stays))), \
                mock.patch.object(gs, "link_command", lambda link, *a: ["hydra", link]), \
                mock.patch.object(gs, "open_steam_link") as steam_link:
            self.assertEqual(gs.play_game("42", on), "Starting Test Game through Hydra…")
            self.assertEqual(spawned, [(["hydra", "hydralauncher://run?shop=steam&objectId=42"], True)])
            steam_link.assert_not_called()
            gs.play_game("42", {})
            steam_link.assert_called_once_with("steam://rungameid/42")
            with mock.patch.object(gs, "link_command", lambda *a: None):   # no program for the link
                gs.play_game("42", on)
            with mock.patch.object(gs, "hydra_games", side_effect=gs.GameSyncError("busy")):
                gs.play_game("42", on)
            self.assertEqual((len(spawned), steam_link.call_count), (1, 3))

    # ---- the database
    def test_reads_tables_and_the_log(self):
        games = gs.hydra_games()
        self.assertEqual(sorted(games, key=int), [str(n) for n in range(100, 131)])
        self.assertEqual(games["100"]["playTimeInMilliseconds"], 60000)
        self.assertEqual(games["130"], {"title": "newer"})              # the log wins over the table

    def test_snappy(self):
        # literal "abcd", copy 1-byte offset (overlapping), copy 2-byte offset
        self.assertEqual(gs.snappy_unpack(bytes([16, 3 << 2]) + b"abcd" + bytes([(8 - 4) << 2 | 1, 4]) +
                                          bytes([3 << 2 | 2, 12, 0])), b"abcd" * 4)
        for bad in (b"\x04\x01\x09", b"\x08\x0cabcd"):
            with self.assertRaises(ValueError):
                gs.snappy_unpack(bad)

    def test_writes_that_cross_log_blocks_read_back(self):
        for n in (1, 32700, 5, 32768 * 2, 40000, 3):
            self.put("900", x="y" * n)
            self.assertEqual(len(self.game("900")["x"]), n)
        for gap in range(0, 9):   # end a record 0-8 bytes before a block's end
            log = gs.ldb_read(self.db, gs.HYDRA_GAMES)["log"]
            left = gs.LDB_BLOCK - log.stat().st_size % gs.LDB_BLOCK
            key = gs.HYDRA_GAMES + b"901"
            head = 7 + 12 + 1 + 1 + len(key) + 3
            value = b"z" * (left - head - gap)
            gs.ldb_write(self.db, {key: value}, gs.HYDRA_GAMES)
            self.assertEqual(gs.ldb_read(self.db, gs.HYDRA_GAMES)["values"][key], value)

    def test_damaged_log_is_refused_and_left_alone(self):
        self.put("42", playTimeInMilliseconds=0)
        log = gs.ldb_read(self.db, gs.HYDRA_GAMES)["log"]
        os.truncate(log, log.stat().st_size - 2)
        before = log.read_bytes()
        with mock.patch.object(gs.time, "sleep"), self.assertRaises(gs.GameSyncError) as e:
            gs.hydra_send(self.cfg)
        self.assertEqual(str(e.exception), gs.HYDRA_BROKEN)
        self.assertEqual(log.read_bytes(), before)

    def test_failed_write_is_undone(self):
        log = gs.ldb_read(self.db, gs.HYDRA_GAMES)["log"]
        before = log.read_bytes()
        with mock.patch.object(gs, "ldb_frame", return_value=b"garbage"), self.assertRaises(ValueError):
            self.put("42")
        self.assertEqual(log.read_bytes(), before)

    # ---- what is sent
    def test_steams_playtime_wins_both_ways(self):
        for old in (0, 20 * 3600000):
            self.put("42", playTimeInMilliseconds=old, lastTimePlayed=None, other="kept")
            [p] = gs.hydra_send(self.cfg)
            self.assertEqual(p["hours"], [old // 60000, 600])
            g = self.game()
            self.assertEqual((g["playTimeInMilliseconds"], g["other"]), (600 * 60000, "kept"))
            self.assertEqual(g["lastTimePlayed"], "2026-12-24T21:05:16.000Z")
        self.assertTrue(list((gs.STATE_DIR / "backups/hydra-db").glob("*/hydra-db/CURRENT")))
        self.put("42", playTimeInMilliseconds=60 * 60000, steamPlayTimeInMilliseconds=90 * 60000)
        gs.hydra_send(self.cfg)                                          # Hydra shows the sum
        self.assertEqual(self.game()["playTimeInMilliseconds"], 510 * 60000)

    def test_games_left_alone(self):
        self.put("42", hasActiveSteamImport=True)                         # Hydra imports it itself
        self.steam_time("43", 0)
        self.put("43", playTimeInMilliseconds=5)                          # only played in Hydra
        self.steam_time("44", 60)
        self.put("44", isDeleted=True)
        before = gs.hydra_games()
        self.assertEqual(gs.hydra_send(self.cfg), [])
        self.assertEqual(gs.hydra_games(), before)
        self.assertFalse((gs.STATE_DIR / "backups/hydra-db").exists())

    def test_older_achievements(self):
        self.put("42", playTimeInMilliseconds=600 * 60000, unlockedAchievementCount=1)
        [p] = gs.hydra_send(self.cfg)
        self.assertEqual(p["achievements"], [1, 2])
        self.assertEqual(self.game()["winePrefixPath"], str(self.pfx))
        f = self.home / gs.HYDRA_UNLOCKS / "42/achievements.json"
        self.assertEqual(json.loads(f.read_text()), {"ACH_0": {"earned": True, "earned_time": T0},
                                                     "ACH_2": {"earned": True, "earned_time": T1}})
        self.put("42", playTimeInMilliseconds=600 * 60000, unlockedAchievementCount=2)
        self.assertEqual(gs.hydra_plan(self.cfg), [])                     # Hydra has them all now

    def test_emulators_own_file_is_enough(self):
        emu = self.home / "AppData/Roaming/GSE Saves/42/achievements.json"
        emu.parent.mkdir(parents=True)
        emu.write_text(json.dumps({f"ACH_{n}": {"earned": True, "earned_time": T1} for n in range(3)}))
        before = emu.read_bytes()
        self.put("42", unlockedAchievementCount=0)
        [p] = gs.hydra_send(self.cfg)
        self.assertEqual(p["achievements"], [0, 3])
        self.assertEqual(self.game()["winePrefixPath"], str(self.pfx))
        self.assertFalse((self.home / gs.HYDRA_UNLOCKS).exists())
        self.assertEqual(emu.read_bytes(), before)

    def test_hydra_open_or_missing(self):
        self.put("42", playTimeInMilliseconds=0)
        with open(self.db / "LOCK", "ab") as fh:
            gs.fcntl.flock(fh, gs.fcntl.LOCK_EX)
            view = gs.hydra_view(self.cfg)                                # the preview still works
            self.assertEqual((view["open"], view["games"][0]["hours"]), (True, [0, 600]))
            with self.assertRaises(gs.GameSyncError) as e:
                gs.hydra_send(self.cfg)
            self.assertEqual(str(e.exception), gs.HYDRA_OPEN)
        self.assertEqual(self.game()["playTimeInMilliseconds"], 0)
        shutil.rmtree(self.db)
        self.assertFalse(gs.hydra_installed())
        with self.assertRaises(gs.GameSyncError):
            gs.hydra_send(self.cfg)

    def test_dry_run_changes_nothing(self):
        self.put("42", playTimeInMilliseconds=0)
        with mock.patch.object(gs, "DRY_RUN", True):
            self.assertEqual(len(gs.hydra_send(self.cfg)), 1)
        self.assertEqual(self.game()["playTimeInMilliseconds"], 0)

    # ---- the online profile
    def online(self, games, expires=3600, **answers):
        """A fake Hydra server; returns the requests it got."""
        calls = []

        class Handler(gs.http.server.BaseHTTPRequestHandler):
            def reply(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n)) if n else None
                calls.append((self.command, self.path, body, self.headers.get("Authorization")))
                app = self.path.split("/")[4] if self.path.startswith("/profile/") else ""
                code, out = answers.get(self.command, 200), {}
                if self.path == "/auth/refresh":
                    code, out = answers.get("refresh", 200), {"accessToken": "new", "expiresIn": 3600}
                elif app not in games:
                    code = 404
                elif self.command == "PUT" and code == 200:
                    games[app]["runtimeByPlatform"]["hydra"] = body["playTimeInSeconds"]
                else:
                    out = games[app]
                self.send_response(code)
                if code == 302:
                    self.send_header("Location", "/elsewhere")
                self.end_headers()
                self.wfile.write(json.dumps(out).encode())
            do_GET = do_PUT = do_POST = reply

            def log_message(self, *_):
                pass
        srv = gs.http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        for name, value in (("HYDRA_API", f"http://127.0.0.1:{srv.server_port}"), ("_HYDRA_TOKEN", {})):
            p = mock.patch.object(gs, name, value)
            p.start()
            self.addCleanup(p.stop)
        for name in ("games_running", "notify"):
            p = mock.patch.object(gs, name, return_value=set())
            setattr(self, name, p.start())
            self.addCleanup(p.stop)
        gs.ldb_write(self.db, {b"auth": json.dumps({
            "accessToken": "old", "refreshToken": "again",
            "tokenExpirationTimestamp": (gs.time.time() + expires) * 1000}).encode()}, b"auth")
        self.cfg["hydra_profile"] = True
        return calls

    @staticmethod
    def server_game(hydra, steam=0, **more):
        return {"runtimeByPlatform": {"hydra": hydra, "steam": steam, "epic": 0}, **more}

    def test_profile_gets_steams_playtime(self):
        games = {"42": self.server_game(8457), "43": self.server_game(5, 1200, hasActiveSteamImport=True),
                 "44": self.server_game(7)}
        calls = self.online(games)
        self.put("42", remoteId="a")
        self.put("43", remoteId="b", hasActiveSteamImport=True)
        self.put("44", remoteId="c")                                      # never played in Steam
        self.put("45", remoteId=None)                                     # not in the account
        for app in ("43", "45"):
            self.steam_time(app, 60)
        seen = {}
        self.assertEqual(gs.hydra_profile_tick(self.cfg, seen), [])       # waits a minute first
        self.assertEqual(calls, [])
        self.games_running.return_value = {"42"}
        self.assertEqual(gs.hydra_profile_tick(self.cfg, seen), [])       # not during a game
        self.games_running.return_value = set()
        self.assertEqual(gs.hydra_profile_tick(self.cfg, seen), ["42"])
        path = "/profile/games/steam/42"
        self.assertEqual(calls, [("GET", path, None, "Bearer old"),
                                 ("PUT", path + "/playtime", {"playTimeInSeconds": 36000}, "Bearer old")])
        for s in (seen, {}):                                              # also after a restart
            for _ in range(2):
                self.assertEqual(gs.hydra_profile_tick(self.cfg, s), [])
        self.assertEqual(len(calls), 2)
        self.steam_time("42", 630)                                        # another session
        gs.hydra_profile_tick(self.cfg, seen)
        self.assertEqual(gs.hydra_profile_tick(self.cfg, seen), ["42"])
        self.assertEqual(games["42"]["runtimeByPlatform"]["hydra"], 630 * 60)
        for f in gs.STATE_DIR.rglob("*"):                                 # the sign-in is never kept
            if f.is_file():
                self.assertNotIn(b"Bearer", f.read_bytes())
                self.assertNotIn(b"accessToken", f.read_bytes())

    def profile_tick(self, seen=None):
        seen = {} if seen is None else seen
        gs.hydra_profile_tick(self.cfg, seen)
        return gs.hydra_profile_tick(self.cfg, seen)

    def test_profile_is_off_by_default(self):
        calls = self.online({"42": self.server_game(0)})
        self.put("42", remoteId="a")
        del self.cfg["hydra_profile"]
        self.assertEqual(self.profile_tick(), [])
        self.cfg["hydra_profile"] = True
        with mock.patch.object(gs, "DRY_RUN", True):
            self.assertEqual(self.profile_tick(), [])
        self.assertEqual(calls, [])

    def test_profile_counts_the_other_sources(self):
        games = {"42": self.server_game(0, 6000)}
        self.online(games)
        self.put("42", remoteId="a")
        self.assertEqual(self.profile_tick(), ["42"])
        self.assertEqual(games["42"]["runtimeByPlatform"]["hydra"], 30000)

    def test_profile_keeps_many_more_hours(self):
        self.put("42", remoteId="a")
        for hydra, after in ((100 * 3600, 100 * 3600), (36000 + 900, 36000)):   # small excess: corrected
            games = {"42": self.server_game(hydra)}
            self.online(games)
            gs.hydra_profile_switch(True, self.cfg)
            self.profile_tick()
            self.assertEqual(games["42"]["runtimeByPlatform"]["hydra"], after)

    def test_profile_renews_an_expired_sign_in(self):
        calls = self.online({"42": self.server_game(0)}, expires=-10)
        self.put("42", remoteId="a")
        before = gs.ldb_read(self.db, b"auth")["values"]
        self.assertEqual(self.profile_tick(), ["42"])
        self.assertEqual(calls[0], ("POST", "/auth/refresh", {"refreshToken": "again"}, None))
        self.assertEqual({c[3] for c in calls[1:]}, {"Bearer new"})
        self.assertEqual(gs.ldb_read(self.db, b"auth")["values"], before)

    def test_profile_errors(self):
        self.put("42", remoteId="a")
        for answers, expires, text, n in (
                ({"refresh": 401}, -10, gs.HYDRA_SIGNED_OUT, 1),
                ({"PUT": 500}, 60, "Hydra's server refused the playtime (error 500)", 2),
                ({"GET": 302}, 60, "Hydra's server refused the playtime (error 302)", 1)):   # not followed
            with self.subTest(text):
                calls = self.online({"42": self.server_game(0)}, expires, **answers)
                gs.hydra_profile_switch(True, self.cfg)
                seen = {}
                self.assertEqual(self.profile_tick(seen), [])
                self.assertEqual(gs._read_hydra_profile()["error"], text)
                self.assertEqual((len(calls), self.notify.call_count), (n, 1))
                self.assertEqual(self.profile_tick(seen), [])             # waits before it tries again
                self.assertEqual(len(calls), n)
                later = gs.now() + 4000
                with mock.patch.object(gs, "now", return_value=later):
                    self.profile_tick(seen)
                self.assertEqual((len(calls), self.notify.call_count), (2 * n, 1))   # told only once

    def test_profile_offline(self):
        self.online({"42": self.server_game(0)})
        self.put("42", remoteId="a")
        with mock.patch.object(gs, "HYDRA_API", "http://127.0.0.1:9"):
            self.assertEqual(self.profile_tick(), [])
        st = gs._read_hydra_profile()
        self.assertEqual((st["error"], st["games"]), ("", {}))
        self.assertGreater(st["retry"], gs.now())
        self.notify.assert_not_called()

    def test_messages_are_translated(self):
        src = (HERE.parent / "ui/i18n.js").read_text(encoding="utf-8")
        for text in (gs.HYDRA_OPEN, gs.HYDRA_SIGNED_OUT, gs.HYDRA_BROKEN, "Hydra Launcher 5 wasn't found on this PC"):
            self.assertIn(json.dumps(text) + ":", src)


class PlaytimeCase(FakeSteamCase):
    """A fake Steam with game 42 and 100 minutes of playtime in the cloud."""

    def setUp(self):
        super().setUp()
        self.old_state = gs.STATE_DIR
        gs.STATE_DIR = self.tmp / "state"
        self.lc = self.tmp / "Steam/userdata/1/config/localconfig.vdf"
        self.remote = gs.Remote(self.cfg["remote"])
        self.remote.write_json({"minutes": 100, "last_played": 5, "pcs": {"a": {"seconds": 60}}},
                               "42", "playtime.json")

    def tearDown(self):
        gs.STATE_DIR = self.old_state
        super().tearDown()

    def steam_saves(self, minutes, bump):
        gs.write_playtime(self.lc, "42", minutes, 5)
        t = self.lc.stat().st_mtime_ns + bump * 10**9
        os.utime(self.lc, ns=(t, t))


class PlaytimeFollowTests(PlaytimeCase):
    """After a game, the service uploads Steam's own playtime once Steam saves it."""

    def test_uploads_steams_number_when_it_appears(self):
        self.steam_saves(100, 1)
        gs.follow_playtime("42", 100)
        note = gs.STATE_DIR / "playtime-follow/42"
        self.assertEqual(gs.playtime_follow_tick(self.cfg), [])      # Steam not done yet
        self.assertTrue(note.exists())
        self.steam_saves(103, 2)                                     # Steam adds the session
        with mock.patch.object(gs, "games_running", return_value=["42"]):
            self.assertEqual(gs.playtime_follow_tick(self.cfg), [])  # playing again: leave it
        self.assertEqual(gs.playtime_follow_tick(self.cfg), ["42"])
        pt = self.remote.read_json("42", "playtime.json")
        self.assertEqual((pt["minutes"], pt["pcs"]), (103, {"a": {"seconds": 60}}))
        self.assertFalse(note.exists())
        self.assertEqual(gs.playtime_follow_tick(self.cfg), [])

    def test_old_or_broken_notes_are_removed(self):
        gs.follow_playtime("42", 100)
        note = gs.STATE_DIR / "playtime-follow/42"
        self.steam_saves(150, 1)
        with mock.patch.object(gs, "now", return_value=gs.now() + gs.PLAYTIME_FOLLOW + 1):
            self.assertEqual(gs.playtime_follow_tick(self.cfg), [])
        self.assertFalse(note.exists())
        self.assertEqual(self.remote.read_json("42", "playtime.json")["minutes"], 100)
        note.write_text("junk")
        gs.playtime_follow_tick(self.cfg)
        self.assertFalse(note.exists())

    def test_failed_upload_waits_before_retrying(self):
        gs.follow_playtime("42", 100)
        self.steam_saves(103, 1)
        with mock.patch.object(gs, "push_playtime", side_effect=gs.GameSyncError("offline")) as push:
            self.assertEqual(gs.playtime_follow_tick(self.cfg), [])
            self.assertEqual(gs.playtime_follow_tick(self.cfg), [])
        self.assertEqual(push.call_count, 1)
        self.assertTrue((gs.STATE_DIR / "playtime-follow/42").exists())


class SteamPlaytimeBehindTests(PlaytimeCase):
    """Steam can miss a session: the dashboard offers to write the cloud's number into Steam."""

    def test_when_steam_is_behind(self):
        behind = gs.steam_playtime_behind
        self.assertTrue(behind("42", 90, 100, "synced", True))
        self.assertFalse(behind("42", 96, 100, "synced", True))       # a few minutes is rounding
        self.assertFalse(behind("42", 100, 90, "synced", True))       # Steam ahead: uploaded later
        self.assertFalse(behind("42", 0, 100, "synced", False))       # not installed here
        for state in ("playing", "elsewhere", "error"):
            self.assertFalse(behind("42", 0, 100, state, True))
        gs.follow_playtime("42", 100)                                  # just closed: Steam catches up
        self.assertFalse(behind("42", 0, 100, "synced", True))

    def test_bell_item_and_text(self):
        g = {"app": "42", "name": "Answer", "state": "synced", "installed": True, "configured": True,
             "lock": None, "saves": {}, "playtime": {"local": 960, "cloud": 1077, "steam_behind": True}}
        [n] = gs.needs_you([g], [])
        self.assertEqual((n["key"], n["action"], n["can_dismiss"]), ("playtime:42:1077", "fix-playtime", True))
        self.assertEqual(n["text"], "Answer: Steam shows 16 h, the cloud has 18 h")
        self.assertEqual(gs.hours_text(563), "9.4 h")

    def test_fix_closes_steam_writes_and_reopens(self):
        self.steam_saves(60, 1)
        events = []

        @contextlib.contextmanager
        def closed(restart, why):
            events.append(("close", restart))
            yield True
            events.append(("open",))
        with mock.patch.object(gs, "steam_closed", closed), mock.patch.object(gs, "games_running", return_value=[]):
            gs.fix_steam_playtime(gs.Game("42", self.cfg))
            self.assertEqual(events, [("close", True), ("open",)])
            self.assertEqual(gs.read_playtime(self.lc, "42")["minutes"], 100)
            gs.fix_steam_playtime(gs.Game("42", self.cfg))             # nothing to do: Steam left alone
            self.assertEqual(len(events), 2)
        with mock.patch.object(gs, "games_running", return_value=["42"]):
            with self.assertRaises(gs.GameSyncError):
                gs.fix_steam_playtime(gs.Game("42", self.cfg))


class PlayHistoryTests(unittest.TestCase):
    """Each gamesync session is kept in playtime.json and summed per day in local time."""

    @staticmethod
    def at(days_ago, hour, minute=0, today=None):
        today = today or _dt.date(2026, 11, 30)
        d = today - _dt.timedelta(days=days_ago)
        return int(_dt.datetime(d.year, d.month, d.day, hour, minute).timestamp())

    def test_sessions_are_logged(self):
        g = FakeGame(FakeRemote())
        me = gs.this_pc()["id"]
        old = {"minutes": 600, "pcs": {"deck": {"name": "deck", "seconds": 3292, "sessions": 1, "last_played": 500},
                                       "lap": {"name": "lap", "seconds": 9000, "sessions": 3, "last_played": 700}}}
        g.remote.write_json(old, "42", "playtime.json")
        gs.push_session_playtime(g, base=600, start=1000, end=1000 + 1800, cld={})
        gs.push_session_playtime(g, base=630, start=5000, end=5000 + 20, cld={})     # a 20 s crash: not listed
        log = g.remote.files["42/playtime.json"]["sessions"]
        # the old file's one-session PC is kept as a session; the 3-session one can't be split
        self.assertEqual(log, [{"start": 500, "seconds": 3292, "pc": "deck"},
                               {"start": 1000, "seconds": 1800, "pc": me}])
        self.assertEqual(g.remote.files["42/playtime.json"]["pcs"][me]["sessions"], 2)   # still counted per PC
        with mock.patch.object(gs, "SESSIONS_KEEP", 2):
            gs.push_session_playtime(g, base=700, start=9000, end=9000 + 600, cld={})
        self.assertEqual([x["start"] for x in g.remote.files["42/playtime.json"]["sessions"]], [1000, 9000])
        self.assertEqual(gs.game_sessions({"sessions": [{"start": "x"}, {"start": 5, "seconds": -1}, "junk"]}), [])

    def test_history_totals(self):
        t = self.at(0, 20)
        game_a = {"pcs": {"p1": {"name": "desk", "device": "Desktop"}}, "sessions": [
            {"start": self.at(0, 18), "seconds": 3600, "pc": "p1"},            # today 1 h
            {"start": self.at(1, 23, 30), "seconds": 3600, "pc": "p1"},        # yesterday 23:30 -> 30 + 30 min
            {"start": self.at(3, 10), "seconds": 1200, "pc": "p1"},            # 3 days ago (breaks the streak)
            {"start": self.at(9, 10), "seconds": 7200, "pc": "p1"},            # last week
            {"start": self.at(40, 10), "seconds": 9000, "pc": "p1"}]}          # outside the 30 days
        game_b = {"sessions": [{"start": self.at(0, 12), "seconds": 1800, "pc": "gone"}]}
        h = gs.play_history([("1", "Alpha", game_a), ("2", "Beta", game_b)], t=t)
        self.assertEqual(len(h["days"]), 30)
        self.assertEqual(h["days"][-1]["date"], "2026-11-30")
        self.assertEqual(h["days"][-1]["minutes"], 60 + 30 + 30)               # incl. the half after midnight
        self.assertEqual([g["name"] for g in h["days"][-1]["games"]], ["Alpha", "Beta"])
        self.assertEqual(h["days"][-2]["minutes"], 30)
        self.assertEqual(h["week"], 60 + 30 + 30 + 30 + 20)
        self.assertEqual(h["prev_week"], 120)
        self.assertEqual(h["week_sessions"], 4)
        self.assertEqual((h["streak"], h["played_today"]), (2, True))
        self.assertEqual(h["top"], {"app": "1", "name": "Alpha", "minutes": 140})
        self.assertEqual((h["longest"]["seconds"], h["longest"]["pc"]), (7200, "desk"))
        self.assertEqual(h["recent"][0]["name"], "Alpha")                      # newest first
        self.assertEqual(h["recent"][1]["pc"], "")                             # unknown PC: no name
        self.assertEqual(h["since"], self.at(40, 10))
        # a day without play keeps yesterday's streak alive until tomorrow
        h2 = gs.play_history([("1", "Alpha", game_a)], t=self.at(-1, 20))
        self.assertEqual((h2["streak"], h2["played_today"]), (2, False))
        self.assertEqual((h["best_day"]["date"], h["best_day"]["minutes"]), ("2026-11-30", 120))
        empty = gs.play_history([])
        self.assertEqual((empty["since"], empty["week"], empty["longest"], empty["top"], empty["best_day"]),
                         (0, 0, None, None, None))

    def test_history_joins_restarts_into_one_session(self):
        t = self.at(0, 23)
        cld = {"pcs": {"p1": {"name": "desk"}}, "sessions": [
            {"start": self.at(0, 10), "seconds": 2 * 3600, "pc": "p1"},        # 10:00-12:00
            {"start": self.at(0, 12, 5), "seconds": 3600, "pc": "p1"},         # restarted 5 min later
            {"start": self.at(0, 18), "seconds": 3600, "pc": "p1"}]}           # evening: a new session
        h = gs.play_history([("1", "Alpha", cld)], t=t)
        self.assertEqual([(r["seconds"], r["parts"]) for r in h["recent"]], [(3600, 1), (3 * 3600, 2)])
        self.assertEqual(h["longest"]["seconds"], 3 * 3600)                    # the break isn't counted
        self.assertEqual(h["week_sessions"], 2)
        self.assertEqual(h["best_day"]["minutes"], 4 * 60)                     # whole day, both sessions
        other_pc = {"sessions": [{"start": self.at(0, 10), "seconds": 600, "pc": "a"},
                                 {"start": self.at(0, 10, 12), "seconds": 600, "pc": "b"}]}
        self.assertEqual(len(gs.play_history([("1", "A", other_pc)], t=t)["recent"]), 2)


MANIFEST_SAMPLE = """---
"Test Game":
  files:
    "<winAppData>/TestGame/Saves":
      tags:
        - save
      when:
        - os: windows
    "<winAppData>/TestGame/settings.ini":
      tags:
        - config
    "<winDocuments>/My Games":
      tags:
        - save
    "<base>/SAVE":
      tags:
        - save
    "<home>/.testgame/*.sav":
      when:
        - os: linux
    "<root>/userdata/<storeUserId>/42/remote":
      tags:
        - save
    "<winAppData>/TestGame/MacOnly":
      when:
        - os: mac
  id:
    steamExtra:
      - 4242
  installDir:
    TestGame: {}
  registry:
    HKEY_CURRENT_USER/Software/Test:
      tags:
        - config
  steam:
    id: 42
"Epic Only":
  files:
    "<winAppData>/Epic":
      when:
        - os: windows
          store: epic
  steam:
    id: 43
"No Files":
  steam:
    id: 44
"""


class SaveFinderTests(FakeSteamCase):
    """Other save folders from the Ludusavi manifest: found, checked, synced only when chosen."""

    def setUp(self):
        super().setUp()
        self.old = (gs.CACHE_DIR, gs.STATE_DIR)
        gs.CACHE_DIR, gs.STATE_DIR = self.tmp / "cache", self.tmp / "state"
        index = gs.manifest_index(gs.parse_manifest_yaml(MANIFEST_SAMPLE))
        gs._manifest_file().parent.mkdir(parents=True)
        gs._manifest_file().write_text(json.dumps(index))
        gs._MANIFEST["index"] = None
        steam = self.tmp / "Steam"
        acf = steam / "steamapps/appmanifest_42.acf"
        acf.write_text(acf.read_text().replace("}", '\t"installdir"\t\t"TestGame"\n}'))
        self.user = steam / "steamapps/compatdata/42/pfx/drive_c/users/steamuser"
        self.saves = self.user / "AppData/Roaming/TestGame/Saves"
        self.saves.mkdir(parents=True)
        (self.saves / "slot1.sav").write_text("level 3")
        (self.user / "AppData/Roaming/TestGame/settings.ini").write_text("[video]")
        (self.user / "Documents/My Games").mkdir(parents=True)
        (self.user / "Documents/My Games/other.sav").write_text("x")
        (steam / "steamapps/common/TestGame/SAVE").mkdir(parents=True)
        self.home = self.tmp / "home"
        (self.home / ".testgame").mkdir(parents=True)
        (self.home / ".testgame/a.sav").write_text("linux save")
        self.patch_home = mock.patch.object(gs.Path, "home", return_value=self.home)
        self.patch_home.start()

    def tearDown(self):
        self.patch_home.stop()
        gs.CACHE_DIR, gs.STATE_DIR = self.old
        gs._MANIFEST["index"] = None
        super().tearDown()

    def test_manifest_reader_and_index(self):
        m = gs.parse_manifest_yaml(MANIFEST_SAMPLE)
        self.assertEqual(m["Test Game"]["installDir"], {"TestGame": {}})
        self.assertEqual(m["Test Game"]["id"]["steamExtra"], [4242])
        self.assertEqual(m["Epic Only"]["files"]["<winAppData>/Epic"]["when"], [{"os": "windows", "store": "epic"}])
        index = gs.manifest_index(m)
        self.assertEqual(sorted(index), ["42", "4242"])           # Epic-only and no-files games left out
        files = index["42"]["files"]
        self.assertNotIn("<winAppData>/TestGame/settings.ini", files)   # settings stay per PC
        self.assertNotIn("<winAppData>/TestGame/MacOnly", files)
        self.assertEqual(files["<winAppData>/TestGame/Saves"], ["windows"])
        self.assertFalse(index["42"]["registry"])                 # its registry key is only settings
        self.assertEqual(gs.parse_manifest_yaml(""), {})

    def test_finds_save_folders_safely(self):
        game = gs.Game("42", self.cfg)
        found = {f["key"]: f for f in gs.find_extra_saves(game)["found"]}
        self.assertTrue(found["winAppData/TestGame/Saves"]["ok"])
        self.assertEqual((found["winAppData/TestGame/Saves"]["files"], found["winAppData/TestGame/Saves"]["kind"]), (1, "dir"))
        self.assertEqual(found["winDocuments/My Games"]["why"], "too broad to sync safely")
        self.assertEqual(found["base/SAVE"]["why"], "empty")
        self.assertTrue(found["home/.testgame"]["ok"])             # "*.sav" -> the folder holding them
        self.assertFalse(any(k.startswith("winAppData/Epic") for k in found))
        self.assertFalse(any("userdata" in k for k in found))       # Steam's cloud folder is synced anyway
        # a link that points outside its place is never used
        (self.user / "AppData/Roaming/TestGame/Saves").rename(self.tmp / "elsewhere")
        (self.user / "AppData/Roaming/TestGame/Saves").symlink_to(self.tmp / "elsewhere")
        self.assertNotIn("winAppData/TestGame/Saves", {f["key"] for f in gs.find_extra_saves(game)["found"]})
        roots = gs.extra_roots(game)
        for bad in ("winAppData/", "winDocuments/My Games", "home/.config", "home/Documents", "winAppData/../x",
                    "nowhere/x", "home/onefolder", "home/.ssh", "home/.gnupg/x", "home/Work/game"):
            self.assertIsNone(gs.extra_local(roots, bad), bad)
        self.assertEqual(gs.extra_label("winAppData/TestGame/Saves"), "AppData/Roaming/TestGame/Saves")

    def test_nothing_is_synced_until_chosen_then_round_trip(self):
        game = gs.Game("42", self.cfg)
        shutil.rmtree(game.saves)                                   # only the Proton save folder
        self.assertFalse(gs.push_saves(game))                       # not chosen yet: nothing to upload
        with self.assertRaises(gs.GameSyncError):
            gs.set_extra(game, ["winDocuments/My Games"])          # refused: too broad
        gs.set_extra(game, ["winAppData/TestGame/Saves", "home/.testgame"])
        extra = gs.cloud_extra(game)
        self.assertEqual(extra, [{"key": "winAppData/TestGame/Saves", "kind": "dir"},
                                 {"key": "home/.testgame", "kind": "dir"}])
        self.assertTrue(gs.push_saves(game, extra=extra))
        cloud = Path(self.cfg["remote"]) / "42"
        self.assertEqual((cloud / "extra/winAppData/TestGame/Saves/slot1.sav").read_text(), "level 3")
        self.assertFalse((cloud / "extra/winAppData/TestGame/settings.ini").exists())
        meta = json.loads((cloud / "meta.json").read_text())
        self.assertIs(meta["steam_saves"], False)
        # another session on this PC changes the save; the cloud backup keeps the old one
        (self.saves / "slot1.sav").write_text("level 4")
        self.assertTrue(gs.push_saves(game, extra=extra))
        backup = next((cloud / "backups").iterdir())
        self.assertEqual((backup / "extra/winAppData/TestGame/Saves/slot1.sav").read_text(), "level 3")
        # a PC without the files gets them back where they belong
        shutil.rmtree(self.saves)
        game.save_state(rev=0, agreed=None)                         # as a PC that never synced it
        self.assertTrue(gs.pull_saves(game, extra=extra))
        self.assertEqual((self.saves / "slot1.sav").read_text(), "level 4")
        # a folder chosen elsewhere but never uploaded doesn't break the download or touch this PC
        (self.user / "AppData/Roaming/Never").mkdir(parents=True)
        (self.user / "AppData/Roaming/Never/keep.sav").write_text("mine")
        game.save_state(rev=0)
        self.assertTrue(gs.pull_saves(game, extra=extra + [{"key": "winAppData/Never", "kind": "dir"}]))
        self.assertEqual((self.user / "AppData/Roaming/Never/keep.sav").read_text(), "mine")
        gs.set_extra(game, [])
        self.assertEqual(gs.cloud_extra(game), [])

    def test_games_without_extras_keep_their_fingerprint(self):
        game = gs.Game("42", self.cfg)
        self.assertEqual(gs.saves_fingerprint(game, []), gs.saves_digest(game.saves))
        self.assertNotEqual(gs.saves_fingerprint(game, [{"key": "winAppData/TestGame/Saves", "kind": "dir"}]),
                            gs.saves_digest(game.saves))

    def test_finds_folders_the_game_wrote_while_it_ran(self):
        game = gs.Game("42", self.cfg)
        t0 = 1_800_000_000
        docs = self.user / "Documents/Studio/My Game"
        wrote = {docs / "games/career.fm": t0 + 100,                      # a save: suggested first
                 docs / "settings/prefs.xml": t0 + 200,                   # settings: shown, not ticked
                 self.user / "AppData/Local/My Game/Logs/run.txt": t0 + 50,   # logs: never looked at
                 self.user / "AppData/Local/Temp/x.sav": t0 + 50,         # temp: never looked at
                 self.user / "Documents/loose.sav": t0 + 50,              # right in Documents: too broad
                 docs / "old/before.sav": t0 - 5000}                      # outside the session
        for path, t in wrote.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")
            os.utime(path, (t, t))
        found = gs.scan_written(game, [[t0, t0 + 600]])
        self.assertEqual([(f["key"], f["likely"]) for f in found],
                         [("winDocuments/Studio/My Game/games", True),
                          ("winDocuments/Studio/My Game/settings", False)])
        # the service writes it down once per new session; nothing is synced by itself
        gs.note_session("42", t0, t0 + 600)
        self.assertEqual(gs.seen_tick(self.cfg, ["42"]), ["42"])
        self.assertEqual(gs.seen_tick(self.cfg, ["42"]), [])            # same sessions: no new look
        self.assertEqual(gs.seen_unsynced("42", []), ["winDocuments/Studio/My Game/games"])
        self.assertEqual(gs.cloud_extra(game), [])
        view = gs.extra_saves_view(game, self.cfg, [])
        self.assertEqual([(f["key"], f["ok"], f["likely"]) for f in view["seen"]],
                         [("winDocuments/Studio/My Game/games", True, True),
                          ("winDocuments/Studio/My Game/settings", True, False)])
        # the bell asks; once chosen the question goes away
        g = {"app": "42", "name": "Test Game", "state": "not-uploaded", "installed": True, "configured": True,
             "saves": {"files": 0, "unsynced": [{"key": k, "label": gs.extra_label(k)}
                                                for k in gs.seen_unsynced("42", [])], "played_here": True}}
        with mock.patch.object(gs, "local_events", return_value=[]):
            items = gs.needs_you([g], [])
        self.assertEqual(items[0]["title"], "Saves not synced?")
        self.assertIn("Documents/Studio/My Game/games", items[0]["text"])
        gs.set_extra(game, ["winDocuments/Studio/My Game/games"])        # not from Ludusavi's list: fine
        self.assertEqual(gs.seen_unsynced("42", gs.cloud_extra(game)), [])
        row = {f["key"]: f for f in gs.extra_saves_view(game, self.cfg, gs.cloud_extra(game))["found"]}[
            "winDocuments/Studio/My Game/games"]
        self.assertEqual((row["synced"], row.get("missing"), row["files"]), (True, None, 1))   # it's here
        g["saves"].update(unsynced=[], files=0, cloud_rev=0, other_folders=0)
        with mock.patch.object(gs, "local_events", return_value=[]):
            self.assertEqual(gs.needs_you([g], [])[0]["title"], "No saves synced")
        # off: no look at all
        self.assertEqual(gs.seen_tick({**self.cfg, "watch_saves": False}, ["42"]), [])

    def test_first_look_uses_this_pcs_sessions_from_the_cloud(self):
        game = gs.Game("42", self.cfg)
        me = gs.this_pc()["id"]
        gs.Remote(self.cfg["remote"]).write_json(
            {"minutes": 5, "sessions": [{"start": 100, "seconds": 60, "pc": me},
                                        {"start": 500, "seconds": 60, "pc": "other-pc"}]}, "42", "playtime.json")
        self.assertIsNone(gs.local_sessions("42"))
        self.assertEqual(gs.seed_sessions(game), [[100, 160]])
        self.assertEqual(gs.local_sessions("42"), [[100, 160]])
        for i in range(15):
            gs.note_session("42", 1000 + i * 100, 1050 + i * 100)
        gs.note_session("42", 5000, 5005)                                  # a few seconds: not a session
        self.assertEqual(len(gs.local_sessions("42")), gs.SESSIONS_LOCAL_KEEP)
        self.assertEqual(gs.local_sessions("42")[-1], [2400, 2450])

    def test_folder_typed_by_the_player(self):
        game = gs.Game("42", self.cfg)
        (self.user / "Documents/Studio/My Game/games").mkdir(parents=True)
        (self.user / "Documents/Studio/My Game/games/a.fm").write_text("x")
        want = "winDocuments/Studio/My Game/games"
        for text in (r"C:\Users\steamuser\Documents\Studio\My Game\games",
                     "c:\\users\\SomeOne\\documents\\studio\\my game\\games\\",   # Windows: any case, any user
                     str(self.user / "Documents/Studio/My Game/games"),
                     f'"{self.user}/Documents/Studio/My Game/games"'):
            self.assertEqual(gs.path_to_key(game, text), want, text)
        self.assertEqual(gs.path_to_key(game, str(self.home / ".testgame")), "home/.testgame")
        for bad in ("", "relative/path", r"C:\Users\steamuser\Documents", r"D:\Games\x",
                    str(self.home / "Documents"), str(self.tmp / "nowhere"), "/etc"):
            with self.assertRaises(gs.GameSyncError, msg=bad):
                gs.path_to_key(game, bad)
        gs.set_extra(game, [want + "/a.fm"])                               # a file found by itself first
        self.assertEqual(gs.cloud_extra(game), [{"key": want + "/a.fm", "kind": "file"}])
        gs.do_action("42", "extra", {"add": str(self.user / "Documents/Studio/My Game/games")}, self.cfg)
        self.assertEqual(gs.cloud_extra(game), [{"key": want, "kind": "dir"}])   # the folder covers it
        gs.set_extra(game, ["winDocuments/Studio/My Game", want])               # one inside the other
        self.assertEqual(gs.cloud_extra(game), [{"key": "winDocuments/Studio/My Game", "kind": "dir"}])
        gs.set_extra(game, [want])
        self.assertEqual(gs.cloud_extra(game), [{"key": want, "kind": "dir"}])

    def test_messages_keep_names_with_colons_whole(self):
        """"Mafia: The Old Country: now also syncing…" lost only "Mafia: " and kept the rest."""
        acf = self.tmp / "Steam/steamapps/appmanifest_42.acf"
        acf.write_text(acf.read_text().replace('"Test Game"', '"Test: The Game"'))
        msg = gs.do_action("42", "extra", {"add": str(self.saves)}, self.cfg)
        self.assertTrue(msg.startswith("now also syncing"), msg)

    def test_big_saves_keep_fewer_cloud_backups(self):
        self.assertEqual(gs.backups_to_keep({"keep_backups": 5}, 10_000), 5)
        self.assertEqual(gs.backups_to_keep({"keep_backups": 5}, gs.BIG_SAVES + 1), 2)
        self.assertEqual(gs.backups_to_keep({"keep_backups": 1}, gs.BIG_SAVES + 1), 1)
        self.assertEqual(gs.backups_to_keep({"keep_backups": 5, "keep_backups_big": 3}, gs.BIG_SAVES + 1), 3)

    def test_file_hashes_are_remembered_until_the_file_changes(self):
        f = self.saves / "slot1.sav"
        first = gs.file_sha1(f)
        with mock.patch("builtins.open", side_effect=AssertionError("read again")):
            self.assertEqual(gs.file_sha1(f), first)
        f.write_text("level 99")
        self.assertNotEqual(gs.file_sha1(f), first)

    def test_details_list_what_was_found(self):
        game = gs.Game("42", self.cfg)
        v = gs.extra_saves_view(game, self.cfg, [{"key": "winAppData/Other/Gone", "kind": "dir"}])
        keys = {f["key"]: f for f in v["found"]}
        self.assertTrue(v["known"] and v["ready"] and v["enabled"])
        self.assertTrue(keys["winAppData/Other/Gone"]["missing"])  # chosen on another PC
        self.assertFalse(keys["winAppData/TestGame/Saves"]["synced"])
        off = gs.extra_saves_view(game, {**self.cfg, "save_finder": False}, [])
        self.assertEqual((off["enabled"], off["found"]), (False, []))


class TranslationTests(unittest.TestCase):
    """The Portuguese list must keep up with the English text the service sends to the page."""

    @classmethod
    def setUpClass(cls):
        src = (HERE.parent / "ui/i18n.js").read_text(encoding="utf-8")
        cls.keys = {json.loads('"' + k + '"') for k in re.findall(r'^\s*"((?:[^"\\]|\\.)*)":', src, re.M)}

    def test_states_and_checks_are_translated(self):
        for text in gs.STATE_TEXT.values():
            self.assertIn(text, self.keys)
        for text in ("gamesync keeps running in Game Mode", "gamesync may stop in Game Mode", "Keep it running",
                     "No cloud connected", "Cloud connected", "Steam found", "Fast sync engine",
                     "Steam can find gamesync", "\"Steam (gamesync)\" launcher installed",
                     "Steam's playtime is behind", "{name}: Steam shows {a}, the cloud has {b}"):
            self.assertIn(text, self.keys)

    def test_steam_panel_gets_the_translations(self):
        script, _ = gs.steam_js()
        self.assertIn("root.gsI18n", script)
        self.assertLess(script.index("root.gsI18n"), script.index("__gamesyncSteam ==="))


class UpdateTests(unittest.TestCase):
    """Once-a-day check for a new version on GitHub, and updating from the dashboard."""

    def setUp(self):
        self.old_state = gs.STATE_DIR
        gs.STATE_DIR = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(gs.STATE_DIR, ignore_errors=True)
        gs.STATE_DIR = self.old_state

    def fake_get(self, data):
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = data
        return mock.patch.object(gs.urllib.request, "urlopen", return_value=r)

    def test_versions(self):
        self.assertGreater(gs.version_tuple("0.10.0"), gs.version_tuple("0.9.9"))
        self.assertEqual(gs.version_tuple("junk"), ())
        self.assertEqual(gs.version_tuple(gs.VERSION) > (), True)
        rel = {"tag_name": "v1.2.3", "body": "- **New** thing\n- `x`\n", "draft": False,
               "prerelease": False, "html_url": gs.RELEASES_URL + "/tag/v1.2.3"}
        with self.fake_get(json.dumps(rel).encode()) as get:
            self.assertEqual(_real_latest_release(),
                             {"version": "1.2.3", "notes": rel["body"], "url": rel["html_url"]})
            self.assertEqual(get.call_args[0][0].full_url, gs.RELEASE_API)
        with self.fake_get(json.dumps({**rel, "html_url": "https://evil.example/x"}).encode()):
            self.assertEqual(_real_latest_release()["url"], gs.RELEASES_URL)
        for bad in (b"<html>rate limited</html>", json.dumps({**rel, "prerelease": True}).encode(),
                    json.dumps({**rel, "tag_name": "nightly"}).encode()):
            with self.fake_get(bad), self.assertRaises(ValueError):
                _real_latest_release()
        self.assertEqual(gs.release_notes("intro\n- **New** thing\n* `x` y\n- \n"), ["New", "x y"])
        self.assertEqual(gs.release_notes((HERE.parent / "CHANGELOG.md").read_text().split("## 0.18.0")[0]
                                          .split("## 0.19.0 ")[1])[0], "Games started without gamesync are caught.")
        self.assertEqual(gs.release_notes("- One. Two\n  wrapped.\n- Plain item\n  goes on"),
                         ["One.", "Plain item goes on"])
        # the real file keeps VERSION near the top, where the update check of a release reads it
        head = (HERE.parent / "gamesync").read_bytes()[:8192]
        self.assertRegex(head.decode("utf-8", "replace"), r'(?m)^VERSION = "\d+\.\d+\.\d+"$')
        # every version has its section in the changelog (the release workflow refuses otherwise)
        self.assertIn(f"## {gs.VERSION} ", (HERE.parent / "CHANGELOG.md").read_text())

    def test_checks_once_a_day(self):
        cfg = {}
        with mock.patch.object(gs, "latest_release", return_value=_rel("99.0.0")) as latest, \
             mock.patch.object(gs, "games_running", return_value=[]):
            self.assertTrue(gs.update_check_tick(cfg))
            self.assertFalse(gs.update_check_tick(cfg))           # not again today
            self.assertEqual(latest.call_count, 1)
            u = gs.update_status(cfg)
            self.assertEqual((u["latest"], u["available"], u["how"]), ("99.0.0", True, "git"))
            self.assertEqual(u["notes"], ["Faster", "gamesync resolve"])
            self.assertEqual(u["changes"], gs.RELEASES_URL + "/tag/v99.0.0")
            with mock.patch.object(gs, "now", return_value=gs.now() + gs.UPDATE_EVERY + 1):
                self.assertTrue(gs.update_check_tick(cfg))
            self.assertFalse(gs.update_check_tick({"update_check": False}, force=True))
            self.assertFalse(gs.update_status({"update_check": False})["available"])
        with mock.patch.object(gs, "latest_release", return_value=_rel(gs.VERSION)):
            gs.update_check_tick(cfg, force=True)
            self.assertFalse(gs.update_status(cfg)["available"])  # same version: nothing to do

    def test_no_check_while_playing_and_retry_after_failure(self):
        with mock.patch.object(gs, "games_running", return_value=["42"]), \
             mock.patch.object(gs, "latest_release", return_value=_rel("99.0.0")) as latest:
            self.assertFalse(gs.update_check_tick({}))
            latest.assert_not_called()
        with mock.patch.object(gs, "games_running", return_value=[]), \
             mock.patch.object(gs, "latest_release", side_effect=OSError("offline")):
            self.assertTrue(gs.update_check_tick({}))
        self.assertTrue(gs._read_update()["failed"])
        with mock.patch.object(gs, "games_running", return_value=[]), \
             mock.patch.object(gs, "latest_release", return_value=_rel("99.0.0")), \
             mock.patch.object(gs, "now", return_value=gs.now() + gs.UPDATE_RETRY + 1):
            self.assertTrue(gs.update_check_tick({}))              # retried after 6 h, not 24 h
        d = gs._read_update()
        self.assertEqual((d["latest"], d.get("failed")), ("99.0.0", None))

    def release(self, script=b'#!/usr/bin/env bash\nREPO="gamesync-linux/gamesync"\n', version="99.0.0"):
        """A release download like the workflow builds: gamesync/... in gamesync.tar.gz."""
        import io
        import tarfile
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for name, data in (("gamesync/gamesync", f'#!/usr/bin/env python3\nVERSION = "{version}"\n'.encode()),
                               ("gamesync/get.sh", script)):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return buf.getvalue()

    def serve(self, files):
        """urlopen answering release downloads from a dict: file name -> bytes."""
        def urlopen(req, timeout=None):
            url = req.full_url if hasattr(req, "full_url") else req
            name = url.rsplit("/", 1)[-1]
            self.urls.append(url)
            if name not in files:
                raise gs.urllib.error.URLError("404")
            r = mock.MagicMock()
            r.__enter__.return_value.read.side_effect = lambda n=-1: files[name]
            return r
        self.urls = []
        return mock.patch.object(gs.urllib.request, "urlopen", side_effect=urlopen)

    def test_update_installs_only_a_checked_release(self):
        token = "t" * 43
        with mock.patch.object(gs, "install_kind", return_value="git"), self.assertRaises(gs.GameSyncError):
            gs.start_update(token)
        gs._update_dir().mkdir(parents=True, exist_ok=True)
        (gs._update_dir() / "status.json").write_text(json.dumps({"latest": "99.0.0"}))
        script = b'#!/usr/bin/env bash\nREPO="gamesync-linux/gamesync"\necho installing\n'
        tar = self.release(script)
        sums = (gs.hashlib.sha256(tar).hexdigest() + "  gamesync.tar.gz\n").encode()
        with mock.patch.object(gs, "install_kind", return_value="auto"), \
             self.serve({"gamesync.tar.gz": tar, "SHA256SUMS": sums}), \
             mock.patch.object(gs.shutil, "which", return_value="/usr/bin/systemd-run"), \
             mock.patch.object(gs.subprocess, "Popen") as popen:
            gs.start_update(token)
        self.assertTrue(all("/releases/download/v99.0.0/" in u for u in self.urls), self.urls)
        cmd = popen.call_args[0][0]
        self.assertEqual(cmd[:3], ["systemd-run", "--user", "--collect"])
        self.assertIn("--setenv=GAMESYNC_NO_PACKAGES=1", cmd)
        self.assertIn(f"--setenv=GAMESYNC_TARBALL={gs.STATE_DIR / 'update/gamesync.tar.gz'}", cmd)
        self.assertEqual(cmd[-2], str(gs.STATE_DIR / "update/get.sh"))
        self.assertEqual((gs.STATE_DIR / "update/get.sh").read_bytes(), script)   # from the checked file
        self.assertEqual((gs.STATE_DIR / "update/gamesync.tar.gz").read_bytes(), tar)
        handover = gs.STATE_DIR / "update/handover.json"
        self.assertEqual(handover.stat().st_mode & 0o777, 0o600)
        self.assertEqual(gs.take_handover_token(), token)
        self.assertIsNone(gs.take_handover_token())               # used once
        handover.write_text(json.dumps({"token": token, "until": gs.now() - 1}))
        self.assertIsNone(gs.take_handover_token())               # too old

    def test_update_refuses_downloads_that_dont_check_out(self):
        token = "t" * 43
        tar = self.release()
        good = (gs.hashlib.sha256(tar).hexdigest() + "  gamesync.tar.gz\n").encode()
        bad_tar = self.release(b"<html>not a script</html>")
        cases = [
            {"gamesync.tar.gz": tar + b"x", "SHA256SUMS": good},                  # changed on the way
            {"gamesync.tar.gz": tar, "SHA256SUMS": b"<html>404</html>"},          # no checksum list
            {"gamesync.tar.gz": tar},                                             # no SHA256SUMS at all
            {"gamesync.tar.gz": b"junk", "SHA256SUMS": (gs.hashlib.sha256(b"junk").hexdigest()
                                                         + "  gamesync.tar.gz\n").encode()},   # not a tarball
            {"gamesync.tar.gz": bad_tar, "SHA256SUMS": (gs.hashlib.sha256(bad_tar).hexdigest()
                                                         + "  gamesync.tar.gz\n").encode()},   # wrong contents
        ]
        for files in cases:
            with mock.patch.object(gs, "install_kind", return_value="auto"), self.serve(files), \
                 mock.patch.object(gs.subprocess, "Popen") as popen, self.assertRaises(gs.GameSyncError):
                gs.start_update(token)
            popen.assert_not_called()
            self.assertIn("/releases/latest/download/", self.urls[0])   # no version known: the newest


class CloudRedirectGuardTests(FakeSteamCase):
    """Steam's file for app 42 has unlocks 0 and 2; CloudRedirect's copy only has 0."""

    def setUp(self):
        super().setUp()
        self.cfg["cloudredirect"] = "auto"
        self.old_cr = gs.CR_DIR
        gs.CR_DIR = self.tmp / "CloudRedirect"
        (gs.CR_DIR / "stats/1").mkdir(parents=True)
        self.set_cr(stats_on=True)
        self.cr_json = gs.CR_DIR / "stats/1/42.json"
        d = {"stats": [{"id": 1, "value": 1}],
             "achievements": [{"stat_id": 1, "bits": 1, "unlock_times": [T0] + [0] * 31}]}
        d["crc_stats"] = gs.cr_crc(d)
        self.cr_json.write_text(json.dumps(d))

    def tearDown(self):
        gs.CR_DIR = self.old_cr
        super().tearDown()

    def set_cr(self, stats_on: bool):
        (gs.CR_DIR / "config.json").write_text(json.dumps(
            {"provider": "local", "stats_sync_enabled": stats_on,
             "sync_achievements": stats_on, "sync_playtime": stats_on}))

    def test_check_warns_when_copy_is_behind(self):
        c = gs.cloudredirect_check(self.cfg)
        self.assertEqual(c["level"], "warn")
        self.assertIn("missing 1 achievement", c["title"])
        self.assertEqual(c["fix"]["id"], "cloudredirect-sync")

    def test_guard_adds_missing_unlock_once(self):
        seen = {}
        self.assertEqual(gs.cr_guard_tick(self.cfg, seen), 1)
        d = json.loads(self.cr_json.read_text())
        self.assertEqual(d["achievements"][0]["bits"], 0b101)
        self.assertEqual(d["achievements"][0]["unlock_times"][2], T1)
        self.assertEqual(d["stats"][0]["value"], 0b101)
        self.assertEqual(d["crc_stats"], gs.cr_crc(d))
        mtime = self.cr_json.stat().st_mtime_ns
        self.assertEqual(gs.cr_guard_tick(self.cfg, seen), 0)   # nothing changed: no work
        self.assertEqual(self.cr_json.stat().st_mtime_ns, mtime)
        self.assertEqual(gs.cloudredirect_check(self.cfg)["level"], "ok")

    def test_guard_never_removes_unlocks(self):
        d = json.loads(self.cr_json.read_text())
        d["achievements"][0]["bits"] = 0b10011       # CloudRedirect knows 0, 1 and 4
        d["achievements"][0]["unlock_times"][1] = T2
        d["achievements"][0]["unlock_times"][4] = T24
        d["crc_stats"] = gs.cr_crc(d)
        self.cr_json.write_text(json.dumps(d))
        gs.cr_guard_tick(self.cfg, {})
        self.assertEqual(json.loads(self.cr_json.read_text())["achievements"][0]["bits"], 0b10111)

    def test_stats_off_is_a_warning_with_turn_on_fix(self):
        self.set_cr(stats_on=False)
        c = gs.cloudredirect_check(self.cfg)
        self.assertEqual(c["fix"]["id"], "cloudredirect-on")
        self.assertEqual(gs.cr_guard_tick(self.cfg, {}), 0)     # guard does nothing when off
        gs.do_fix("cloudredirect-on", self.cfg)
        self.assertTrue(gs.cr_config()["stats_sync_enabled"])

    def test_no_remote_when_cloudredirect_is_local(self):
        self.cfg["remote"] = "gdrive:GameSync"
        self.assertEqual(gs.cloudredirect_paths(gs.Game("42", self.cfg))[1], None)


class SteamButtonTests(FakeSteamCase):
    def test_allowlist(self):
        def allowed(method, path):
            return any(m == method and rx.fullmatch(path) for m, rx in gs.STEAM_ALLOWED)
        self.assertTrue(allowed("GET", "/api/overview"))
        self.assertTrue(allowed("POST", "/api/games/42/push"))
        self.assertTrue(allowed("POST", "/api/games/42/pull"))
        self.assertFalse(allowed("POST", "/api/games/42/restore"))     # dashboard only
        self.assertFalse(allowed("POST", "/api/games/42/setup"))
        self.assertFalse(allowed("POST", "/api/fix/cloudredirect-on"))
        self.assertFalse(allowed("POST", "/api/login-code"))
        self.assertFalse(allowed("GET", "/api/games/42/push"))
        self.assertFalse(allowed("GET", "/api/overview/../fix/x"))

    def test_js_call_is_safe(self):
        expr = gs.js_call("__gamesyncToast", 'a"); alert(1); ("', "</script> ", None)
        self.assertEqual(expr, 'window.__gamesyncToast && window.__gamesyncToast('
                               '"a\\"); alert(1); (\\"", "</script>\\u2028", null)')

    def test_steam_art_paths(self):
        art = gs.steam_art_paths(self.tmp / "Steam", "42")   # fixture: librarycache/42/abc/...
        self.assertEqual(art["header"], "/assets/42/abc/library_header.jpg")
        self.assertTrue(all(v.startswith("/assets/42/") for v in art.values()))

    def test_websocket_frames(self):
        import socket as _s
        a, b = _s.socketpair()
        ws = object.__new__(gs.CdpSocket)
        ws.sock, ws.buf, ws.lock, ws.next_id, ws.waiting = a, bytearray(), threading.Lock(), 0, {}
        try:
            # server -> client: an event split over two frames, then a ping, then an answer
            body = json.dumps({"method": "Runtime.bindingCalled", "params": {"payload": "x" * 300}}).encode()
            part1, part2 = body[:100], body[100:]
            b.sendall(bytes([0x01, len(part1)]) + part1)
            b.sendall(bytes([0x89, 0]))                                       # ping
            b.sendall(bytes([0x80, 126]) + len(part2).to_bytes(2, "big") + part2)
            self.assertEqual(ws.recv()["params"]["payload"], "x" * 300)
            pong = b.recv(16)
            self.assertEqual(pong[0], 0x8A)                                  # client answered the ping
            # client -> server: frames are masked, as the protocol requires
            mid = ws.send("Runtime.evaluate", {"expression": "1"})
            raw = b.recv(4096)
            self.assertEqual(raw[0], 0x81)
            self.assertTrue(raw[1] & 0x80)
            n, mask = raw[1] & 0x7F, raw[2:6]
            data = bytes(c ^ mask[i & 3] for i, c in enumerate(raw[6:6 + n]))
            self.assertEqual(json.loads(data), {"id": mid, "method": "Runtime.evaluate",
                                                "params": {"expression": "1"}})
        finally:
            a.close()
            b.close()

    def test_refuses_non_local_devtools(self):
        with self.assertRaises(gs.GameSyncError):
            gs.CdpSocket("ws://example.com:8080/devtools/page/1")

    def test_debug_port_from_greenvapor_file(self):
        f = self.tmp / "cef_port"
        start = gs.proc_start_time(os.getpid())
        self.assertIsNotNone(start)
        with mock.patch.object(gs, "LUMEN_CEF_PORT", f):
            self.assertEqual(gs.steam_cdp_port({}), 8080)                       # no file
            f.write_text("41234\n")                                            # old format, no owner
            self.assertEqual(gs.steam_cdp_port({}), 41234)
            f.write_text(f"41235\nowner {os.getpid()} {start}\n")             # owner still running
            self.assertEqual(gs.steam_cdp_port({}), 41235)
            f.write_text(f"41236\nowner {os.getpid()} {start + 1}\n")         # left by an old Steam
            self.assertEqual(gs.steam_cdp_port({"steam_cdp_port": 9222}), 9222)
            f.write_text("nonsense\n")
            self.assertEqual(gs.steam_cdp_port({}), 8080)

    def test_turns_on_steam_debug_port(self):
        marker = self.tmp / "Steam" / gs.STEAM_DEBUG_MARKER
        self.assertFalse(gs.enable_steam_debug_port({"steam_button": False}))
        self.assertFalse(marker.exists())
        self.assertTrue(gs.enable_steam_debug_port({}))
        self.assertTrue(marker.exists())
        self.assertFalse(gs.enable_steam_debug_port({}))                        # already there

    def test_button_check(self):
        b = gs.SteamBridge({}, 1, "t")
        with mock.patch.object(gs, "_BRIDGE", None):
            self.assertIsNone(gs.steam_button_check({}))                       # CLI, no service
        with mock.patch.object(gs, "_BRIDGE", b), mock.patch.object(gs, "steam_running", return_value=True):
            gs.enable_steam_debug_port({})
            self.assertEqual(gs.steam_button_check({})["fix"]["id"], "steam-restart")
            b.port_open = True
            self.assertEqual(gs.steam_button_check({})["level"], "info")
            b.connected = True
            self.assertEqual(gs.steam_button_check({})["level"], "ok")
            self.assertIsNone(gs.steam_button_check({"steam_button": False}))


class DashboardDataTests(FakeSteamCase):
    def test_installed_games_skip_tools(self):
        self.assertEqual(gs.installed_games(self.tmp / "Steam"), {"42": "Test Game"})

    def test_launch_options_and_with_gamesync(self):
        lc = self.tmp / "Steam/userdata/1/config/localconfig.vdf"
        self.assertEqual(gs.launch_options(lc), {"42": "MANGOHUD=1 %command%"})
        with mock.patch.object(gs, "gamesync_command", return_value="/home/u/.local/bin/gamesync"):
            gsr = "/home/u/.local/bin/gamesync run %command%"
            self.assertEqual(gs.with_gamesync("MANGOHUD=1 %command% -x"), f"MANGOHUD=1 {gsr} -x")
            self.assertEqual(gs.with_gamesync(""), gsr)
            self.assertEqual(gs.with_gamesync("-novid"), f"{gsr} -novid")
        # already set up (short or full form): left alone
        self.assertEqual(gs.with_gamesync("gamesync run %command%"), "gamesync run %command%")
        self.assertEqual(gs.with_gamesync(f"'/a b/gamesync' run %command%"), "'/a b/gamesync' run %command%")

    def test_desktop_env_fills_display_vars_from_systemd(self):
        out = "PATH=/x\nWAYLAND_DISPLAY=wayland-1\nDISPLAY=:0\nSECRET=no\n"
        done = mock.Mock(stdout=out)
        with mock.patch.dict(os.environ, {}, clear=False), \
             mock.patch.object(gs.subprocess, "run", return_value=done):
            os.environ.pop("WAYLAND_DISPLAY", None)
            env = gs.desktop_env()
        self.assertEqual(env["WAYLAND_DISPLAY"], "wayland-1")
        self.assertEqual(env["DISPLAY"], ":0")
        self.assertNotIn("SECRET", env)                     # only display settings are taken
        self.assertEqual(env.get("PATH"), os.environ.get("PATH"))
        with mock.patch.object(gs.subprocess, "run", side_effect=OSError):
            self.assertEqual(gs.desktop_env(), dict(os.environ))   # no systemctl: unchanged

    def test_own_scope_only_inside_a_service(self):
        with mock.patch.dict(os.environ, {"INVOCATION_ID": "abc"}), \
             mock.patch.object(gs.shutil, "which", return_value="/usr/bin/systemd-run"):
            argv = gs.own_scope(["xdg-open", "steam://open/games"])
        self.assertEqual(argv[:4], ["systemd-run", "--user", "--scope", "--quiet"])
        self.assertTrue(any(a.startswith("--unit=app-gamesync-open-") and a.endswith(".scope") for a in argv))
        self.assertEqual(argv[-3:], ["--", "xdg-open", "steam://open/games"])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INVOCATION_ID", None)
            self.assertEqual(gs.own_scope(["xdg-open", "x"]), ["xdg-open", "x"])

    def test_without_gamesync_keeps_the_rest(self):
        w = gs.without_gamesync
        self.assertEqual(w("/home/u/.local/bin/gamesync run %command%"), "")
        self.assertEqual(w("MANGOHUD=1 gamesync run %command% -x"), "MANGOHUD=1 %command% -x")
        self.assertEqual(w("'/a b/gamesync' run %command%"), "")
        self.assertEqual(w("PROTON_ENABLE_WAYLAND=1 PROTON_ENABLE_HDR=1 MANGOHUD=1 gamesync run %command%"),
                         "PROTON_ENABLE_WAYLAND=1 PROTON_ENABLE_HDR=1 MANGOHUD=1 %command%")
        self.assertEqual(w("MANGOHUD=1 %command%"), "MANGOHUD=1 %command%")   # nothing to take out
        with mock.patch.object(gs, "gamesync_command", return_value="/home/u/.local/bin/gamesync"):
            for before in ("", "-novid", "MANGOHUD=1 %command% -x"):   # round trip
                after = gs.without_gamesync(gs.with_gamesync(before))
                self.assertEqual(after, before.replace("-novid", "%command% -novid"))

    def test_remove_game(self):
        lc = self.tmp / "Steam/userdata/1/config/localconfig.vdf"
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)
        gs.set_launch_options(game, "MANGOHUD=1 gamesync run %command%")
        links, running = [], [True]
        def fake_link(link):
            links.append(link)
            if link == "steam://exit":
                running[0] = False
        with mock.patch.object(gs, "steam_running", lambda: running[0]), \
             mock.patch.object(gs, "open_steam_link", fake_link), \
             mock.patch.object(gs.time, "sleep"), \
             mock.patch.object(gs, "STATE_DIR", self.tmp / "state"), \
             mock.patch.object(gs, "CONFIG_FILE", self.tmp / "cfg.json"):
            with self.assertRaisesRegex(gs.GameSyncError, "Close Steam"):
                gs.remove_game("42", self.cfg, restart_steam=False, delete_cloud=False)
            gs.mark_running("42", True)
            with self.assertRaisesRegex(gs.GameSyncError, "running on this PC"):
                gs.remove_game("42", self.cfg, restart_steam=True, delete_cloud=False)
            gs.mark_running("42", False)
            self.assertEqual(gs.tracked_apps(self.cfg), ["42"])
            msg = gs.remove_game("42", self.cfg, restart_steam=True, delete_cloud=False)
            self.assertIn("removed from gamesync on this PC", msg)
            self.assertEqual(links, ["steam://exit", "steam://open/games"])
            self.assertEqual(gs.launch_options(lc)["42"], "MANGOHUD=1 %command%")
            self.assertEqual(json.loads((self.tmp / "cfg.json").read_text())["removed"], ["42"])
            # the cloud copy is kept, but this PC doesn't list or restore it anymore
            self.assertIn("42", gs.Remote(self.cfg["remote"]).list_dirs())
            self.assertEqual(gs.tracked_apps(self.cfg), [])
            self.assertTrue(game.saves.is_dir())   # local saves untouched
            # setting it up again brings it back
            running[0] = False
            gs.do_action("42", "setup", {}, self.cfg)
            self.assertEqual(gs.tracked_apps(self.cfg), ["42"])
            self.assertTrue(gs.uses_gamesync(gs.launch_options(lc)["42"]))
            # and removing with delete_cloud deletes the cloud copy (Steam closed: no restart)
            links.clear()
            gs.remove_game("42", self.cfg, restart_steam=False, delete_cloud=True)
            self.assertEqual(links, [])
            self.assertNotIn("42", gs.Remote(self.cfg["remote"]).list_dirs())
            self.assertTrue(game.saves.is_dir())

    def test_google_app_id_is_used_for_drive(self):
        self.assertTrue(gs.GOOGLE_CLIENT_ID.endswith(".apps.googleusercontent.com"))
        opts = gs.google_options()
        self.assertIn("scope=drive.file", opts)
        self.assertIn(f"client_id={gs.GOOGLE_CLIENT_ID}", opts)
        self.assertTrue(any(o.startswith("client_secret=") for o in opts))

    def test_gamesync_command_is_full_path(self):
        cmd = gs.gamesync_command()
        self.assertTrue(shlex.split(cmd)[0].startswith("/"), cmd)

    def test_empty_remote_never_touches_local_folders(self):
        for bad in ("", "GameSync", ":GameSync", "games/saves"):
            with self.assertRaises(gs.GameSyncError, msg=bad):
                gs.Remote(bad)._check()
            self.assertEqual(gs.Remote(bad).list_dirs(), [])   # errors are swallowed there: still nothing read
        gs.Remote("gdrive:GameSync")._check()     # an rclone cloud is fine
        gs.Remote(str(self.tmp / "cloud"))._check()   # so is an absolute folder

    def test_cloud_connect_survives_the_request_thread(self):
        # rclone must keep running after the HTTP request that started it is answered
        fake = self.tmp / "fake-rclone"
        marker = self.tmp / "signed-in"
        fake.write_text(f"""#!/bin/sh
if [ "$1" = listremotes ]; then [ -e {marker} ] && echo "gamesync-drive: drive"; exit 0; fi
echo "NOTICE: please go to the following link: http://127.0.0.1:53682/auth?state=abc-123"
sleep 1.5
touch {marker}
""")
        fake.chmod(0o755)
        conn = gs.CloudConnect()
        used = []
        with mock.patch.object(gs, "rclone_bin", return_value=str(fake)), \
             mock.patch.object(gs, "use_cloud", lambda name, cfg: used.append(name)):
            t = threading.Thread(target=lambda: conn.start("drive", self.cfg))
            t.start()
            t.join()   # the "request" is over
            time.sleep(0.5)
            self.assertEqual(conn.snapshot()["status"], "waiting")
            self.assertEqual(conn.snapshot()["url"], "http://127.0.0.1:53682/auth?state=abc-123")
            for _ in range(50):
                if conn.snapshot()["status"] != "waiting":
                    break
                time.sleep(0.1)
        self.assertEqual(conn.snapshot()["status"], "done", conn.snapshot())
        self.assertEqual(used, ["gamesync-drive"])

    def test_setup_games_needs_a_cloud(self):
        with self.assertRaisesRegex(gs.GameSyncError, "No cloud"):
            gs.setup_games(["42"], dict(self.cfg, remote=""), restart_steam=False)
        with self.assertRaisesRegex(gs.GameSyncError, "at least one"):
            gs.setup_games(["x"], self.cfg, restart_steam=False)

    def test_setup_games_closes_and_reopens_steam(self):
        links, running = [], [True]
        def fake_link(link):
            links.append(link)
            if link == "steam://exit":
                running[0] = False
        with mock.patch.object(gs, "steam_running", lambda: running[0]), \
             mock.patch.object(gs, "open_steam_link", fake_link), \
             mock.patch.object(gs, "do_action", return_value="ok") as act, \
             mock.patch.object(gs, "restore_playtime"), mock.patch.object(gs, "restore_stats"), \
             mock.patch.object(gs.time, "sleep"), \
             mock.patch.object(gs, "CONFIG_FILE", self.tmp / "cfg.json"):
            with self.assertRaisesRegex(gs.GameSyncError, "Close Steam"):
                gs.setup_games(["42"], self.cfg, restart_steam=False)
            msg = gs.setup_games(["42", "42"], self.cfg, restart_steam=True)
        self.assertEqual(links, ["steam://exit", "steam://open/games"])
        act.assert_called_once_with("42", "setup", {}, self.cfg)
        self.assertIn("Set up 1 game", msg)
        self.assertTrue(json.loads((self.tmp / "cfg.json").read_text())["setup_done"])

    def test_achievement_schema_and_view(self):
        game = gs.Game("42", self.cfg)
        schema = gs.achievement_schema(game)
        self.assertEqual([a["name"] for a in schema], ["First", "Second", "Third"])
        self.assertTrue(schema[1]["hidden"])
        view = gs.achievements_view(schema, gs.local_stats(game))
        self.assertEqual([(a["name"], a["unlocked"]) for a in view],
                         [("Third", True), ("First", True), ("Second", False)])

    def test_older_schema_without_id_and_bit_fields(self):
        # Football Manager 27's schema file (version 4): the stat and bit numbers are only the
        # entries' names, there are no "id"/"bit" fields
        K = gs
        def ach(key, name):
            return (key, K.KV_NONE, [("name", K.KV_STRING, f"api_{name}"), ("display", K.KV_NONE, [
                ("name", K.KV_NONE, [("english", K.KV_STRING, name)]), ("hidden", K.KV_STRING, "0")])])
        schema = [("42", K.KV_NONE, [("stats", K.KV_NONE, [
            ("1", K.KV_NONE, [("bits", K.KV_NONE, []), ("type", K.KV_STRING, "ACHIEVEMENTS")]),
            ("2", K.KV_NONE, [("bits", K.KV_NONE, [ach("0", "GOAT"), ach("1", "Speaker"), ach("3", "Pleaser")]),
                              ("type", K.KV_STRING, "ACHIEVEMENTS")])]), ("version", K.KV_STRING, "4")])]
        (self.tmp / "Steam/appcache/stats/UserGameStatsSchema_42.bin").write_bytes(K.kv_dump(schema))
        game = gs.Game("42", self.cfg)
        sch = gs.achievement_schema(game)
        self.assertEqual([(a["stat"], a["bit"], a["name"]) for a in sch],
                         [(2, 0, "GOAT"), (2, 1, "Speaker"), (2, 3, "Pleaser")])
        view = gs.achievements_view(sch, {2: {"type": K.KV_INT, "data": 0b1010, "times": {1: T0, 3: T1}}})
        self.assertEqual(sorted(a["name"] for a in view if a["unlocked"]), ["Pleaser", "Speaker"])

    def test_backup_names(self):
        self.assertEqual(gs.parse_backup("20261127-175827-rev3")["rev"], 3)
        self.assertIsNone(gs.parse_backup("20261127-145534")["rev"])
        self.assertIsNone(gs.parse_backup("../etc"))

    def test_report_states(self):
        cache = gs.CloudCache()
        installed = gs.installed_games(self.tmp / "Steam")
        r = gs.game_report("42", self.cfg, cache, installed, {"42": "%command%"})
        self.assertEqual(r["state"], "not-setup")
        r = gs.game_report("42", self.cfg, cache, installed, {"42": "gamesync run %command%"})
        self.assertEqual(r["state"], "not-uploaded")
        self.assertEqual(r["achievements"], {"local": 2, "cloud": 0, "total": 3})
        self.assertEqual(r["art"], ["header"])
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)
        cache.drop()
        r = gs.game_report("42", self.cfg, cache, installed, {"42": "gamesync run %command%"}, detail=True)
        self.assertEqual(r["state"], "synced")
        (game.saves / "slot.save").write_text("level 2")
        r = gs.game_report("42", self.cfg, cache, installed, {"42": "gamesync run %command%"})
        self.assertEqual(r["state"], "changed")


class DashboardServerTests(FakeSteamCase):
    """Runs the real web server on a free port against the fake Steam folder."""

    def setUp(self):
        super().setUp()
        self.old_steam_running = gs.steam_running
        gs.steam_running = lambda: False
        self.httpd = gs.DashboardServer(("127.0.0.1", 0), self.cfg, "secret-token")
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        gs.steam_running = self.old_steam_running
        super().tearDown()

    def req(self, method, path, body=None, token="secret-token", host=None, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if token:
            headers["X-GameSync-Token"] = token
        if body is not None:
            headers["Content-Type"] = ctype
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, (json.loads(data) if r.getheader("Content-Type") == "application/json" else data), r

    def test_security(self):
        self.assertEqual(self.req("GET", "/api/overview", token=None)[0], 401)
        self.assertEqual(self.req("GET", "/api/overview", token="wrong")[0], 401)
        self.assertEqual(self.req("GET", "/api/overview", host="evil.test")[0], 403)
        self.assertEqual(self.req("POST", "/api/games/42/push", {}, ctype="text/plain")[0], 415)
        self.assertEqual(self.req("GET", "/api/ping", token=None)[0], 200)
        status, _, r = self.req("GET", "/", token=None)
        self.assertEqual(status, 200)
        self.assertIn("script-src 'self'", r.getheader("Content-Security-Policy"))

    def test_game_info_switch(self):
        with mock.patch.object(gs, "CONFIG_FILE", self.tmp / "cfg.json"):
            self.assertEqual(self.req("GET", "/api/games/42")[1]["info_enabled"], True)
            self.assertEqual(self.req("POST", "/api/settings/game-info", {"on": False})[0], 200)
            self.assertIs(json.loads((self.tmp / "cfg.json").read_text())["game_info"], False)
            g = self.req("GET", "/api/games/42")[1]
            self.assertEqual((g["info_enabled"], g["info"]), (False, {}))
            self.req("POST", "/api/settings/game-info", {"on": True})
            self.assertEqual(self.req("GET", "/api/games/42")[1]["info_enabled"], True)

    def test_update_settings(self):
        with mock.patch.object(gs, "CONFIG_FILE", self.tmp / "cfg.json"), \
             mock.patch.object(gs, "latest_release", return_value=_rel("99.0.0")):
            u = self.req("GET", "/api/overview")[1]["update"]
            self.assertEqual(u["current"], gs.VERSION)
            r = self.req("POST", "/api/update/check", {})[1]
            self.assertTrue(r["update"]["available"])
            self.assertIn("99.0.0", r["message"])
            self.req("POST", "/api/settings/update-check", {"on": False})
            self.assertIs(json.loads((self.tmp / "cfg.json").read_text())["update_check"], False)
            u = self.req("GET", "/api/overview")[1]["update"]
            self.assertEqual((u["enabled"], u["available"]), (False, False))
            self.req("POST", "/api/settings/update-check", {"on": True})
        # a git checkout can't update itself from the page
        status, r, _ = self.req("POST", "/api/update", {})
        self.assertNotEqual(status, 200)

    def test_language_setting(self):
        with mock.patch.object(gs, "CONFIG_FILE", self.tmp / "cfg.json"):
            self.assertEqual(self.req("GET", "/api/overview")[1]["lang"], "auto")
            self.assertEqual(self.req("POST", "/api/settings/lang", {"lang": "pt"})[0], 200)
            self.assertEqual(json.loads((self.tmp / "cfg.json").read_text())["lang"], "pt")
            self.assertEqual(self.req("GET", "/api/overview")[1]["lang"], "pt")
            self.assertEqual(self.req("POST", "/api/settings/lang", {"lang": "xx"})[0], 400)
        status, _, r = self.req("GET", "/i18n.js")
        self.assertEqual(status, 200)
        self.assertEqual(self.req("GET", "/theme.js")[0], 200)

    def test_login_code_is_single_use(self):
        code = self.req("POST", "/api/login-code", {})[1]["code"]
        status, _, r = self.req("GET", f"/login?code={code}", token=None)
        self.assertEqual(status, 303)
        self.assertIn("HttpOnly", r.getheader("Set-Cookie"))
        self.assertIn("SameSite=Strict", r.getheader("Set-Cookie"))
        self.assertEqual(self.req("GET", f"/login?code={code}", token=None)[0], 403)

    def test_overview_setup_and_push(self):
        status, o, _ = self.req("GET", "/api/overview")
        self.assertEqual(status, 200)
        self.assertEqual(o["games"], [])
        self.assertEqual([g["name"] for g in o["others"]], ["Test Game"])
        status, r, _ = self.req("POST", "/api/games/42/setup", {})
        self.assertEqual(status, 200, r)
        self.assertIn("gamesync run %command%", r["message"])
        o = self.req("GET", "/api/overview")[1]
        self.assertEqual([(g["name"], g["state"]) for g in o["games"]], [("Test Game", "synced")])
        status, img, r = self.req("GET", "/api/games/42/art/header")
        self.assertEqual((status, r.getheader("Content-Type")), (200, "image/jpeg"))
        self.assertEqual(self.req("GET", "/api/games/42/art/../../etc")[0], 404)

    def test_activity_page_and_bell(self):
        old_state = gs.STATE_DIR
        gs.STATE_DIR = self.tmp / "own-state"      # only this test's events
        self.addCleanup(setattr, gs, "STATE_DIR", old_state)
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)
        status, r, _ = self.req("GET", "/api/activity")
        self.assertEqual(status, 200, r)
        self.assertEqual([(e["kind"], e["text"], e["mine"]) for e in r["events"]],
                         [("upload", "Uploaded saves (rev 1)", True)])
        self.assertEqual(r["games"], [{"app": "42", "name": "Test Game"}])
        self.assertEqual(self.req("GET", "/api/activity?kind=problem")[1]["events"], [])
        self.assertEqual(self.req("GET", "/api/activity?app=999")[1]["events"], [])
        cloud = json.loads((Path(self.cfg["remote"]) / "42/activity.json").read_text())
        self.assertEqual([e["kind"] for e in cloud["events"]], ["upload"])
        gs.record(game, "failed", "Upload failed: offline", "err", cloud=False)
        status, o, _ = self.req("GET", "/api/overview")
        self.assertEqual([n["title"] for n in o["needs"]], ["Sync failed"])
        key = o["needs"][0]["key"]
        self.assertEqual(self.req("POST", "/api/needs/dismiss", {"key": key})[0], 200)
        self.assertEqual(self.req("GET", "/api/overview")[1]["needs"], [])
        self.assertEqual(self.req("POST", "/api/needs/dismiss", {"key": "conflict:42:3"})[0], 409)

    def test_restore_backup(self):
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)                                  # rev 1: level 1
        (game.saves / "slot.save").write_text("level 2")
        gs.backup_cloud_saves(game, 1)
        gs.push_saves(game)                                  # rev 2: level 2
        name = gs.Remote(self.cfg["remote"]).list_dirs("42", "backups")[0]
        status, r, _ = self.req("POST", "/api/games/42/restore", {"backup": name})
        self.assertEqual(status, 200, r)
        self.assertEqual((game.saves / "slot.save").read_text(), "level 1")
        self.assertEqual(gs.cloud_meta(game)["rev"], 3)
        self.assertEqual(self.req("POST", "/api/games/42/restore", {"backup": "../x"})[0], 409)


class GameInfoTests(unittest.TestCase):
    """Scores and ratings: cached on disk, never fetched while playing, can be turned off."""

    def setUp(self):
        self.saved_cache = gs.CACHE_DIR
        gs.CACHE_DIR = Path(tempfile.mkdtemp())
        self.calls = []

        def src(name, data):
            def f(app):
                self.calls.append(name)
                if isinstance(data, Exception):
                    raise data
                return data
            return f
        self.fetchers = {
            "steam": src("steam", {"metacritic": {"score": 84, "url": "https://www.metacritic.com/game/x"}}),
            "reviews": src("reviews", {"label": "Very Positive", "percent": 91, "count": 40161, "score": 8}),
            "protondb": src("protondb", {"tier": "platinum", "trending": "gold", "reports": 282, "confidence": "strong"}),
            "rarity": src("rarity", {"ACH_A": 94.2, "ACH_B": 3.1}),
            "steamspy": src("steamspy", {"median": 934, "average": 956, "owners": "0 .. 20,000"}),
        }
        self.patch = mock.patch.dict(gs.INFO_FETCH, self.fetchers)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(gs.CACHE_DIR, ignore_errors=True)
        gs.CACHE_DIR = self.saved_cache

    def test_steamspy_answer(self):
        real = gs._info_steamspy
        ok = {"appid": 620, "name": "Portal 2", "median_forever": 486, "average_forever": 835,
              "owners": "10,000,000 .. 20,000,000"}
        unknown = {"appid": 999, "name": None, "median_forever": 0, "average_forever": 0, "owners": "0 .. 20,000"}
        gs._SPY["last"] = 0.0
        with mock.patch.object(gs, "SPY_GAP", 0), mock.patch.object(gs, "fetch_json", return_value=ok) as f:
            self.assertEqual(real("620"), {"median": 486, "average": 835, "owners": "10,000,000 .. 20,000,000"})
            self.assertIn("appid=620", f.call_args[0][0])
            self.assertEqual(real("621"), {})                       # answer for another game
            f.return_value = unknown
            self.assertEqual(real("999"), {})                       # SteamSpy doesn't know it
            f.return_value = {**ok, "median_forever": 0, "owners": "<b>"}
            self.assertEqual(real("620"), {"median": 835, "average": 835, "owners": ""})

    def test_fetches_once_then_uses_the_disk(self):
        with mock.patch.object(gs, "games_running", return_value=[]):
            info = gs.game_info("42", {})
            self.assertEqual(info["metacritic"]["score"], 84)
            self.assertEqual(info["protondb"]["tier"], "platinum")
            self.assertEqual(info["rarity"]["ACH_B"], 3.1)
            self.assertEqual(info["usual"]["median"], 934)
            self.assertEqual(sorted(self.calls), ["protondb", "rarity", "reviews", "steam", "steamspy"])
            self.calls.clear()
            self.assertEqual(gs.game_info("42", {}), info)
            self.assertEqual(self.calls, [])

    def test_cards_and_playing_never_fetch(self):
        with mock.patch.object(gs, "games_running", return_value=[]):
            self.assertEqual(gs.game_info("42", {}, fetch=False), {})
        with mock.patch.object(gs, "games_running", return_value=["7"]):
            self.assertEqual(gs.game_info("42", {}), {})
        self.assertEqual(self.calls, [])

    def test_turned_off(self):
        self.assertEqual(gs.game_info("42", {"game_info": False}), {})
        self.assertEqual(self.calls, [])

    def test_failed_source_keeps_old_numbers_and_retries_later(self):
        with mock.patch.object(gs, "games_running", return_value=[]):
            gs.game_info("42", {})
            path = gs.CACHE_DIR / "info" / "42.json"
            saved = json.loads(path.read_text())
            for e in saved.values():
                e["time"] -= gs.INFO_TTL + 1          # everything is old now
            path.write_text(json.dumps(saved))
            gs.INFO_FETCH["protondb"] = lambda app: (_ for _ in ()).throw(OSError("offline"))
            info = gs.game_info("42", {})
            self.assertEqual(info["protondb"]["tier"], "platinum")   # old numbers kept
            self.assertTrue(json.loads(path.read_text())["protondb"]["failed"])
            self.calls.clear()
            gs.game_info("42", {})
            self.assertEqual(self.calls, [])            # not retried right away

    def test_achievement_rarity_by_api_name(self):
        schema = [{"stat": 1, "bit": 0, "api": "ACH_A", "name": "A"},
                  {"stat": 1, "bit": 1, "api": "ACH_B", "name": "B"},
                  {"stat": 1, "bit": 2, "api": "", "name": "C"}]
        view = gs.achievements_view(schema, {1: {"type": gs.KV_INT, "data": 0b10, "times": {1: 5}}},
                                    {"ACH_A": 94.2, "ACH_B": 3.1})
        by = {a["name"]: a for a in view}
        self.assertEqual(by["B"]["percent"], 3.1)
        self.assertTrue(by["B"]["unlocked"])
        self.assertEqual(by["A"]["percent"], 94.2)
        self.assertIsNone(by["C"]["percent"])

    def test_parsers_ignore_odd_answers(self):
        with mock.patch.object(gs, "fetch_json", return_value={"42": {"success": True, "data": {
                "metacritic": {"score": 84, "url": "javascript:alert(1)"}}}}):
            self.assertEqual(gs._info_steam("42"), {"metacritic": {"score": 84, "url": ""}})
        with mock.patch.object(gs, "fetch_json", return_value={"42": {"success": False}}):
            self.assertEqual(gs._info_steam("42"), {})
        with mock.patch.object(gs, "fetch_json", return_value={"tier": "<b>x</b>"}):
            self.assertEqual(gs._info_protondb("42"), {})
        with mock.patch.object(gs, "fetch_json", return_value={"response": {"store_items": [{}]}}):
            self.assertEqual(gs._info_reviews("42"), {})
        with mock.patch.object(gs, "fetch_json", return_value={"achievementpercentages": {
                "achievements": [{"name": "A", "percent": "12.34"}, {"name": "B", "percent": "x"}]}}):
            self.assertEqual(gs._info_rarity("42"), {"A": 12.3})


@unittest.skipUnless(shutil.which("rclone"), "needs rclone")
class FastEngineTests(unittest.TestCase):
    """The rclone server path of Remote, against a local folder."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.proc, rc = gs.start_rcd()
        gs._RC.update(client=rc, checked=True)

    def tearDown(self):
        gs._RC.update(client=None, checked=True)
        self.proc.terminate()
        self.proc.wait(5)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def drive_like(self):
        """A cloud that refuses to delete a folder with more than 5 levels below it, like Google
        Drive does; and a backup of a game with 7."""
        r = gs.Remote(str(self.tmp / "cloud"))
        game = FakeGame(r)
        real = r.purge

        def purge(*parts):
            top = Path(r.path(*parts))
            if max([len(p.relative_to(top).parts) for p in top.rglob("*")], default=0) > 5:
                raise gs.GameSyncError("googleapi: Error 403: ... appNotAuthorizedToChild")
            real(*parts)
        r.purge = purge

        def backup(name):
            for f in ("extra/winDocuments/SI/FM/games/a/big.fm", "extra/winPublic/Documents/SI/FM/games/c.xml",
                      "extra/winPublic/Documents/SI/FM/editor data/c.xml", "saves/s.save"):
                f = Path(r.path("42", "backups", name)) / f
                f.parent.mkdir(parents=True)
                f.write_text("x")
        return r, game, backup

    def test_deep_backup_is_deleted_where_drive_refuses(self):
        r, game, backup = self.drive_like()
        old, keep = "20260101-000000-rev1", "20260102-000000-rev2"
        for client in (gs._RC["client"], None):               # with the rclone server and without
            gs._RC.update(client=client, checked=True)
            backup(old)
            if client:
                backup(keep)
            with self.assertRaises(gs.GameSyncError):
                r.purge("42", "backups", old)
            gs.purge_backup(game, old)
            self.assertEqual(r.list_dirs("42", "backups"), [keep])
            self.assertEqual(len([p for p in Path(r.path("42", "backups", keep)).rglob("*") if p.is_file()]), 4)

    def test_half_deleted_backup_is_hidden_and_finished_later(self):
        r, game, backup = self.drive_like()
        backup("20260101-000000-rev1")
        purge = r.purge

        def refuse(*parts):
            raise gs.GameSyncError("Error 403: appNotAuthorizedToChild")
        r.purge = refuse
        gs.prune_backups(game, ["20260101-000000-rev1"])       # must not raise
        doomed = "20260101-000000-deleting"
        self.assertEqual(r.list_dirs("42", "backups"), [doomed])
        self.assertIsNone(gs.parse_backup(doomed))              # not offered for restoring
        r.purge = purge
        backup("20260102-000000-rev2")
        Path(r.path("42", "saves")).mkdir()
        (Path(r.path("42", "saves")) / "s.save").write_text("x")
        gs.backup_cloud_saves(game, 3)                          # keeps 2: rev 2 and the new one
        left = r.list_dirs("42", "backups")
        self.assertEqual(len(left), 2)
        self.assertEqual(left[0], "20260102-000000-rev2")
        self.assertTrue(left[1].endswith("-rev3"))

    def test_other_errors_leave_the_backup_as_it_is(self):
        r, game, backup = self.drive_like()
        backup("20260101-000000-rev1")

        def offline(*parts):
            raise gs.GameSyncError("no route to host")
        r.purge = offline
        with self.assertRaises(gs.GameSyncError):
            gs.purge_backup(game, "20260101-000000-rev1")
        self.assertEqual(r.list_dirs("42", "backups"), ["20260101-000000-rev1"])

    def test_remote_operations(self):
        r = gs.Remote(str(self.tmp / "cloud"))
        r.write_json({"a": 1}, "42", "meta.json")
        self.assertEqual(r.read_json("42", "meta.json"), {"a": 1})
        self.assertIsNone(r.cat("42", "missing.json"))
        local = self.tmp / "saves"
        local.mkdir()
        (local / "s.save").write_text("x")
        r.sync_up(local, "42", "saves")
        r.server_copy(["42", "saves"], ["42", "backups", "b1", "saves"])
        self.assertEqual(r.list_dirs("42"), ["backups", "saves"])
        self.assertEqual(r.list_dirs("nope"), [])
        down = self.tmp / "down"
        r.sync_down(down, "42", "backups", "b1", "saves")
        self.assertEqual((down / "s.save").read_text(), "x")
        r.delete("42", "meta.json")
        self.assertIsNone(r.cat("42", "meta.json"))
        r.purge("42", "backups")
        self.assertEqual(r.list_dirs("42"), ["saves"])


def pdb_report(app, ts, gpu="NVIDIA GeForce RTX 4070", verdict="yes", lo=None, flags=None, ac=None):
    resp = {"verdict": verdict}
    if lo is not None:
        resp["launchOptions"] = lo
    if flags is not None:
        resp["launchFlagsUsed"] = flags
    if ac is not None:
        resp["isImpactedByAntiCheat"] = ac
    return {"app": {"steam": {"appId": str(app)}}, "responses": resp, "timestamp": ts,
            "systemInfo": {"gpu": gpu}}


class SteamRunningTests(unittest.TestCase):
    """Leftover helpers of a Steam that already shut down don't count as Steam running."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "uptime").write_text("10000.00 50000.00\n")
        self.pidfile = self.tmp / "steam.pid"
        self.patch = mock.patch.object(gs, "STEAM_PID_FILE", self.pidfile)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def proc(self, pid, comm, started_secs_ago=3600):
        d = self.tmp / str(pid)
        d.mkdir()
        (d / "comm").write_text(comm + "\n")
        ticks = int((10000 - started_secs_ago) * os.sysconf("SC_CLK_TCK"))
        fields = ["S"] + ["0"] * 18 + [str(ticks)] + ["0"] * 10
        (d / "stat").write_text(f"{pid} ({comm}) " + " ".join(fields) + "\n")

    def test_main_process_or_window_means_running(self):
        run = lambda: gs.steam_running(str(self.tmp))
        self.assertFalse(run())
        self.proc(500, "steam")
        self.pidfile.write_text("500")
        self.assertTrue(run())                      # Steam's main process
        shutil.rmtree(self.tmp / "500")
        self.proc(501, "steam")                     # a leftover helper, an hour old
        self.assertFalse(run())
        self.proc(502, "steamwebhelper")
        self.assertTrue(run())                      # Steam's window process

    def test_leftover_vs_starting(self):
        run = lambda: gs.steam_running(str(self.tmp))
        self.pidfile.write_text("400")              # the old Steam, gone
        self.proc(501, "steam", started_secs_ago=3000)
        self.assertFalse(run())
        self.proc(600, "steam", started_secs_ago=5)   # a new Steam that hasn't written steam.pid yet
        self.assertTrue(run())
        self.assertAlmostEqual(gs.proc_age("600", str(self.tmp)), 5, delta=1)
        self.pidfile.unlink()                       # no pid file: any steam process counts
        shutil.rmtree(self.tmp / "600")
        self.assertTrue(run())


class LaunchTipsTests(FakeSteamCase):
    """Launch option tips from ProtonDB's monthly reports."""

    NOW = 1_790_000_000

    def setUp(self):
        super().setUp()
        self.old_cache = gs.CACHE_DIR
        gs.CACHE_DIR = self.tmp / "cache"
        gs._PDB.update(index=None, mtime=0.0, busy=False)
        gs._HW.clear()
        gs._HW.update(gpu="nvidia", gen="nvidia-rtx", model="NVIDIA GeForce RTX 4070",
                      tools={"mangohud": True, "gamemoderun": False})
        self.lc = self.tmp / "Steam/userdata/1/config/localconfig.vdf"

    def tearDown(self):
        gs.CACHE_DIR = self.old_cache
        gs._PDB.update(index=None, mtime=0.0, busy=False)
        gs._HW.clear()
        super().tearDown()

    def write_index(self, reports):
        d = gs.CACHE_DIR / "protondb"
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.json").write_text(json.dumps(gs.pdb_index(reports)))

    def test_tokens_keep_only_safe_settings(self):
        t = gs.tip_tokens
        self.assertEqual(t("PROTON_ENABLE_WAYLAND=1 PROTON_ENABLE_HDR=1 mangohud %command% -dx11"),
                         ["PROTON_ENABLE_WAYLAND=1", "PROTON_ENABLE_HDR=1", "MANGOHUD=1", "-dx11"])
        self.assertEqual(t("PROTON_EAC_RUNTIME=1; %command%"), ["PROTON_EAC_RUNTIME=1"])   # typo
        self.assertEqual(t('WINEDLLOVERRIDES="dinput8=n,b;winmm=n,b" %command%'),
                         ["WINEDLLOVERRIDES=dinput8=n,b;winmm=n,b"])
        # loaders, paths, logs, shell tricks and unknown programs are dropped
        self.assertEqual(t("LD_PRELOAD=/tmp/x.so PROTON_LOG=1 DXVK_CONFIG_FILE=/a/b WINEPREFIX=/x "
                           "PROTON_X=$(rm) gamescope -W 1920 -- %command%"), [])
        self.assertEqual(t("/usr/bin/gamemoderun %command% ; rm -rf ~"), ["gamemoderun"])
        self.assertEqual(t("%command% -screen-fullscreen 1 /path/to/thing -x"), ["-screen-fullscreen 1"])
        self.assertEqual(t("%command% -dx11 && rm -rf ~"), ["-dx11"])
        self.assertEqual(t("PROTON_ENABLE_WAYLAND=1"), ["PROTON_ENABLE_WAYLAND=1"])   # no %command%
        self.assertEqual(t('broken "quote'), [])
        self.assertEqual(gs.report_tokens({"launchFlagsUsed": {"enableNvapi": True, "useWineD9vk": True}}),
                         ["PROTON_ENABLE_NVAPI=1"])

    def test_gpu_kind_of_reports(self):
        k = gs.report_gpu_kind
        self.assertEqual(k("NVIDIA GeForce RTX 5080"), "nvidia")
        self.assertEqual(k("AMD Radeon RX 9070 XT (radeonsi, gfx1201)"), "amd")
        self.assertEqual(k("AMD Custom GPU 0405 (vangogh, LLVM 14.0.6)"), "deck")
        self.assertEqual(k("Mesa Intel(R) Arc(tm) A770 Graphics"), "intel")
        self.assertEqual(k(""), "")

    def test_streaming_reader_handles_any_chunk_size(self):
        import io
        objs = [{"a": i, "s": "x, ]" * i} for i in range(50)]
        text = json.dumps(objs, indent=2)
        for chunk in (1, 7, 64, 1 << 20):
            self.assertEqual(list(gs.iter_json_array(io.StringIO(text), chunk)), objs)
        with self.assertRaises(ValueError):
            list(gs.iter_json_array(io.StringIO(text[:-40]), 16))

    def test_index_counts_recent_working_reports_per_gpu(self):
        old = self.NOW - 3 * 365 * 86400
        reports = [pdb_report(42, self.NOW, lo="PROTON_ENABLE_WAYLAND=1 %command%"),
                   pdb_report(42, self.NOW - 100, lo="PROTON_ENABLE_WAYLAND=1 %command%", ac="no"),
                   pdb_report(42, self.NOW - 400 * 86400, lo="PROTON_ENABLE_WAYLAND=1 %command%"),
                   pdb_report(42, self.NOW, verdict="no", lo="PROTON_USE_WINED3D=1 %command%", ac="yes"),
                   pdb_report(42, self.NOW, lo="DXVK_ASYNC=1 %command%"),          # only once: noise
                   pdb_report(42, old, lo="PROTON_NO_ESYNC=1 %command%"),          # too old
                   pdb_report(42, old, lo="PROTON_NO_ESYNC=1 %command%"),
                   pdb_report(42, self.NOW, gpu="AMD Radeon RX 7800 XT", lo="RADV_PERFTEST=gpl %command%"),
                   pdb_report(42, self.NOW, gpu="AMD Radeon RX 7800 XT", lo="RADV_PERFTEST=gpl %command%")]
        a = gs.pdb_index(reports)["apps"]["42"]
        self.assertEqual(a["n"]["nvidia"], [5, 4, 4])   # reports, working, working with options
        self.assertEqual(a["n"]["all"], [7, 6, 6])
        self.assertEqual(a["t"]["nvidia"], {"PROTON_ENABLE_WAYLAND=1": [2, 1, self.NOW]})
        self.assertIn("RADV_PERFTEST=gpl", a["t"]["amd"])
        self.assertEqual(a["ac"], [1, 2])

    def test_newest_monthly_file(self):
        files = [{"name": "reports_nov1_2026.tar.gz"}, {"name": "reports_dec2_2025.tar.gz"},
                 {"name": "reports_sep1_2026.tar.gz"}, {"name": "README.md"}]
        self.assertEqual(gs.pdb_latest(files)["name"], "reports_nov1_2026.tar.gz")
        self.assertIsNone(gs.pdb_latest([{"name": "x"}]))

    def test_adding_options_keeps_the_rest(self):
        add = gs.add_launch_tips
        run = "/home/u/.local/bin/gamesync run %command%"
        self.assertEqual(add(run, ["PROTON_ENABLE_WAYLAND=1", "gamemoderun", "-dx11"]),
                         "PROTON_ENABLE_WAYLAND=1 /home/u/.local/bin/gamesync run gamemoderun %command% -dx11")
        self.assertEqual(add("", ["MANGOHUD=1"]), "MANGOHUD=1 %command%")
        self.assertEqual(add("-novid", ["-dx11"]), "%command% -novid -dx11")   # plain options go to the game
        self.assertEqual(add("PROTON_ENABLE_NVAPI=0 %command%", ["PROTON_ENABLE_NVAPI=1"]),
                         "PROTON_ENABLE_NVAPI=1 %command%")                    # a new value replaces the old
        self.assertEqual(add("A_X=1 %command%", ["WINEDLLOVERRIDES=dinput8=n,b;winmm=n,b"]),
                         "WINEDLLOVERRIDES='dinput8=n,b;winmm=n,b' A_X=1 %command%")
        self.assertEqual(add("MANGOHUD=1 %command%", ["MANGOHUD=1"]), "MANGOHUD=1 %command%")
        self.assertEqual(shlex.split(add(run, ["WINEDLLOVERRIDES=a=n;b=n"]))[0], "WINEDLLOVERRIDES=a=n;b=n")

    def test_removing_options_keeps_the_rest(self):
        rm = gs.remove_launch_tips
        cur = "PROTON_ENABLE_WAYLAND=1 MANGOHUD=1 /home/u/.local/bin/gamesync run gamemoderun %command% --steamless -dx11"
        self.assertEqual(rm(cur, ["MANGOHUD=1", "gamemoderun", "-dx11"]),
                         "PROTON_ENABLE_WAYLAND=1 /home/u/.local/bin/gamesync run %command% --steamless")
        self.assertEqual(rm("MANGOHUD=1 %command%", ["MANGOHUD=1"]), "")
        self.assertEqual(rm("A_X=10 A_X=1 %command%", ["A_X=1"]), "A_X=10 %command%")   # only that value
        self.assertEqual(rm("WINEDLLOVERRIDES='a=n;b=n' %command%", ["WINEDLLOVERRIDES=a=n;b=n"]), "")
        self.assertEqual(rm("%command% -dx11x", ["-dx11"]), "%command% -dx11x")
        with self.assertRaisesRegex(gs.GameSyncError, "remove gamesync"):
            rm("gamesync run %command%", ["run"])

    def test_view_and_apply(self):
        reports = ([pdb_report(42, self.NOW, lo="PROTON_ENABLE_WAYLAND=1 PROTON_ENABLE_NVAPI=1 %command%")] * 6
                   + [pdb_report(42, self.NOW, lo="PROTON_ENABLE_NVAPI=0 gamemoderun mangohud %command%")] * 3
                   + [pdb_report(42, self.NOW, lo="RADV_PERFTEST=gpl %command%")] * 3      # AMD-only setting
                   + [pdb_report(42, self.NOW)] * 4)
        self.write_index(reports)
        game = gs.Game("42", self.cfg)
        gs.set_launch_options(game, "MANGOHUD=1 gamesync run %command%")
        with mock.patch.object(gs, "desktop_env", return_value={"WAYLAND_DISPLAY": "wayland-1"}):
            v = gs.launch_tips_view("42", self.cfg, "MANGOHUD=1 gamesync run %command%")
            self.assertTrue(v["ready"])
            self.assertEqual((v["gpu"], v["working"], v["with_options"]), ("nvidia-rtx", 16, 12))
            self.assertEqual((v["gpu_label"], v["model"]), ("NVIDIA RTX", "NVIDIA GeForce RTX 4070"))
            tips = {c["token"]: c for grp in v["groups"] for c in grp}
            self.assertNotIn("RADV_PERFTEST=gpl", tips)                 # not for an NVIDIA card
            self.assertTrue(tips["MANGOHUD=1"]["in_use"])
            self.assertFalse(tips["gamemoderun"]["ok"])                 # not installed here
            self.assertIn("isn't installed", tips["gamemoderun"]["why"])
            nvapi = next(g for g in v["groups"] if g[0]["group"] == "PROTON_ENABLE_NVAPI")
            self.assertEqual([c["token"] for c in nvapi], ["PROTON_ENABLE_NVAPI=1", "PROTON_ENABLE_NVAPI=0"])

            with self.assertRaisesRegex(gs.GameSyncError, "Not a suggested option"):
                gs.apply_launch_tips("42", ["LD_PRELOAD=/x.so"], self.cfg, True, True)
            with self.assertRaisesRegex(gs.GameSyncError, "one value per setting"):
                gs.apply_launch_tips("42", ["PROTON_ENABLE_NVAPI=1", "PROTON_ENABLE_NVAPI=0"], self.cfg, True, True)
            prev = gs.apply_launch_tips("42", ["PROTON_ENABLE_WAYLAND=1"], self.cfg, True, preview=True)
            self.assertEqual(prev["options"], "PROTON_ENABLE_WAYLAND=1 MANGOHUD=1 gamesync run %command%")
            self.assertEqual(gs.launch_options(self.lc)["42"], "MANGOHUD=1 gamesync run %command%")  # preview only
            prev = gs.apply_launch_tips("42", ["PROTON_ENABLE_WAYLAND=1"], self.cfg, True, True, remove=["MANGOHUD=1"])
            self.assertEqual(prev["options"], "PROTON_ENABLE_WAYLAND=1 gamesync run %command%")
            with self.assertRaisesRegex(gs.GameSyncError, "Not a suggested option"):   # only options in use
                gs.apply_launch_tips("42", [], self.cfg, True, True, remove=["PROTON_ENABLE_WAYLAND=1"])

            links, running = [], [True]

            def fake_link(link):
                links.append(link)
                if link == "steam://exit":
                    running[0] = False
            with mock.patch.object(gs, "steam_running", lambda: running[0]), \
                 mock.patch.object(gs, "open_steam_link", fake_link), \
                 mock.patch.object(gs.time, "sleep"), \
                 mock.patch.object(gs, "STATE_DIR", self.tmp / "state"):
                with self.assertRaisesRegex(gs.GameSyncError, "Close Steam"):
                    gs.apply_launch_tips("42", ["PROTON_ENABLE_WAYLAND=1"], self.cfg, False, False)
                res = gs.apply_launch_tips("42", ["PROTON_ENABLE_WAYLAND=1", "PROTON_ENABLE_NVAPI=1"],
                                           self.cfg, True, False)
            self.assertEqual(links, ["steam://exit", "steam://open/games"])
            self.assertEqual(gs.launch_options(self.lc)["42"],
                             "PROTON_ENABLE_NVAPI=1 PROTON_ENABLE_WAYLAND=1 MANGOHUD=1 gamesync run %command%")
            self.assertIn("Launch Options set to", res["message"])

    def test_few_reports_from_my_gpu_uses_everyones(self):
        amd = "AMD Radeon RX 7800 XT"
        self.write_index([pdb_report(42, self.NOW, gpu=amd, lo="PROTON_USE_NTSYNC=1 %command%")] * 8
                         + [pdb_report(42, self.NOW, lo="PROTON_USE_NTSYNC=1 %command%")] * 2)
        with mock.patch.object(gs, "desktop_env", return_value={}):
            v = gs.launch_tips_view("42", self.cfg, "")
        self.assertEqual((v["gpu"], v["my_gpu"]), ("all", "NVIDIA"))
        self.assertEqual(v["groups"][0][0]["token"], "PROTON_USE_NTSYNC=1")

    def test_gpu_generation_of_reports(self):
        g = gs.report_gpu_gen
        self.assertEqual(g("NVIDIA GeForce RTX 3060"), "nvidia-rtx")
        self.assertEqual(g("NVIDIA RTX A2000"), "nvidia-rtx")
        self.assertEqual(g("NVIDIA GeForce GTX 1060 6GB"), "nvidia-gtx")
        self.assertEqual(g("NVIDIA Quadro T1000"), "nvidia-gtx")              # Turing without RT cores
        self.assertEqual(g("AMD Radeon RX 9070 XT"), "amd-rdna4")
        self.assertEqual(g("AMD Radeon (radeonsi, gfx1201, ACO)"), "amd-rdna4")
        self.assertEqual(g("AMD Radeon RX 7900 XTX (radeonsi, navi31)"), "amd-rdna3")
        self.assertEqual(g("AMD Radeon 780M (radeonsi, phoenix)"), "amd-rdna3")
        self.assertEqual(g("AMD Radeon RX 6700 XT (radeonsi, navi22)"), "amd-rdna2")
        self.assertEqual(g("AMD Radeon (radeonsi, raphael_mendocino)"), "amd-rdna2")
        self.assertEqual(g("AMD Radeon RX 5700 XT"), "amd-rdna1")
        self.assertEqual(g("AMD Radeon RX 580 Series"), "amd-older")
        self.assertEqual(g("AMD Radeon (radeonsi, renoir)"), "amd-older")
        self.assertEqual(g("AMD Radeon Graphics"), "")                        # can't tell
        self.assertEqual(g("Intel Arc A770"), "")
        self.assertEqual([gs.gfx_generation(v) for v in (120001, 110000, 100306, 100101, 90012, 0)],
                         ["amd-rdna4", "amd-rdna3", "amd-rdna2", "amd-rdna1", "amd-older", ""])
        a = gs.pdb_index([pdb_report(42, self.NOW, gpu="AMD Radeon RX 9070 XT", lo="PROTON_FSR4_UPGRADE=1 %command%")] * 2
                         + [pdb_report(42, self.NOW, gpu="AMD Custom GPU 0405 (vangogh)")])["apps"]["42"]
        self.assertEqual(a["n"]["amd-rdna4"], [2, 2, 2])
        self.assertIn("PROTON_FSR4_UPGRADE=1", a["t"]["amd-rdna4"])
        self.assertNotIn("amd-rdna2", a["n"])                                 # the Deck stays in its own group

    def test_finds_this_pcs_gpu_and_generation(self):
        drm, pci, kfd = self.tmp / "drm", self.tmp / "pci", self.tmp / "kfd"
        def card(n, addr, vendor, device, vram=None):
            (pci / addr).mkdir(parents=True)
            (pci / addr / "vendor").write_text(vendor + "\n")
            (pci / addr / "device").write_text(device + "\n")
            if vram is not None:
                (pci / addr / "mem_info_vram_total").write_text(f"{vram}\n")
            (drm / f"card{n}").mkdir(parents=True)
            (drm / f"card{n}/device").symlink_to(pci / addr)
        card(0, "0000:12:00.0", "0x1002", "0x164e", 512 << 20)     # built-in Radeon 610M
        card(1, "0000:03:00.0", "0x1002", "0x744c", 24 << 30)      # RX 7900 XTX
        (drm / "card1-DP-1").mkdir()                               # a connector, not a card
        for i, (loc, ver) in enumerate(((0x1200, 100306), (0x0300, 110000))):
            (kfd / str(i)).mkdir(parents=True)
            (kfd / str(i) / "properties").write_text(f"simd_count 4\nlocation_id {loc}\ngfx_target_version {ver}\n")
        ids = self.tmp / "pci.ids"
        ids.write_text("# list\n1002  Advanced Micro Devices, Inc. [AMD/ATI]\n\t164e  Raphael\n"
                       "# a comment inside the list\n\t744c  Navi 31 [Radeon RX 7900 XT/7900 XTX]\n"
                       "\t\t1002 0e3b  RX 7900 GRE\n10de  NVIDIA Corporation\n\t2705  AD103 [GeForce RTX 4070 Ti SUPER]\n")
        with mock.patch.object(gs, "PCI_IDS", (str(self.tmp / "missing"), str(ids))):
            self.assertEqual(gs.pci_name("0x1002", "0x744c"), "Navi 31 [Radeon RX 7900 XT/7900 XTX]")
            self.assertEqual(gs.pci_name("0x10de", "0x2705"), "AD103 [GeForce RTX 4070 Ti SUPER]")
            self.assertEqual(gs.pci_name("0x10de", "0xffff"), "")
            cards = gs.gpu_cards(str(drm))
            self.assertEqual(sorted(c["addr"] for c in cards), ["0000:03:00.0", "0000:12:00.0"])
            self.assertEqual(gs.amd_gfx_version("0000:03:00.0", str(kfd)), 110000)
            self.assertEqual(gs.amd_gfx_version("0000:12:00.0", str(kfd)), 100306)
            gs._HW.clear()
            real_cards, real_gfx = gs.gpu_cards, gs.amd_gfx_version
            with mock.patch.object(gs, "gpu_cards", lambda: real_cards(str(drm))), \
                 mock.patch.object(gs, "amd_gfx_version", lambda addr: real_gfx(addr, str(kfd))), \
                 mock.patch.object(gs, "device_kind", return_value="Desktop"), \
                 mock.patch.object(gs, "desktop_env", return_value={}):
                hw = gs.this_hardware()   # two AMD GPUs: the one with the most memory
                self.assertEqual((hw["gpu"], hw["gen"], hw["model"]),
                                 ("amd", "amd-rdna3", "AMD Radeon RX 7900 XT/7900 XTX"))
                card(2, "0000:01:00.0", "0x10de", "0x2705")
                gs._HW.clear()
                hw = gs.this_hardware()   # an NVIDIA card is the one games use
                self.assertEqual((hw["gpu"], hw["gen"]), ("nvidia", "nvidia-rtx"))
                self.assertIn("RTX 4070 Ti SUPER", hw["model"])
            with mock.patch.object(gs, "gpu_cards", return_value=[]), \
                 mock.patch.object(gs, "device_kind", return_value="Steam Deck"), \
                 mock.patch.object(gs, "desktop_env", return_value={}):
                gs._HW.clear()
                self.assertEqual({k: gs.this_hardware()[k] for k in ("gpu", "gen", "model")},
                                 {"gpu": "deck", "gen": "amd-rdna2", "model": "Steam Deck"})

    def test_options_for_another_gpu_generation_are_hidden(self):
        ok = gs.need_ok
        rtx, gtx = {"gpu": "nvidia", "gen": "nvidia-rtx"}, {"gpu": "nvidia", "gen": "nvidia-gtx"}
        self.assertTrue(ok("nvidia-rtx", rtx))
        self.assertFalse(ok("nvidia-rtx", gtx))                   # no DLSS on a GTX card
        self.assertTrue(ok("nvidia-rtx", {"gpu": "nvidia", "gen": ""}))   # unknown: not hidden
        self.assertTrue(ok("nvidia", gtx))
        self.assertFalse(ok("amd", rtx))
        self.assertTrue(ok("amd-rdna4", {"gpu": "amd", "gen": "amd-rdna4"}))
        self.assertFalse(ok("amd-rdna4", {"gpu": "amd", "gen": "amd-rdna3"}))
        self.assertFalse(ok("amd-rdna4", {"gpu": "deck", "gen": "amd-rdna2"}))
        self.assertTrue(ok("amd", {"gpu": "deck", "gen": "amd-rdna2"}))
        self.assertTrue(ok("wayland", gtx) and ok("tool:mangohud", gtx) and ok("", gtx))

    def test_same_generation_first_then_brand(self):
        rtx, gtx = "NVIDIA GeForce RTX 3070", "NVIDIA GeForce GTX 1080"
        self.write_index([pdb_report(42, self.NOW, gpu=rtx, lo="PROTON_DLSS_UPGRADE=1 %command%")] * 12
                         + [pdb_report(42, self.NOW, gpu=gtx, lo="PROTON_USE_WINED3D=1 %command%")] * 3)
        with mock.patch.object(gs, "desktop_env", return_value={}):
            v = gs.launch_tips_view("42", self.cfg, "")
            self.assertEqual((v["gpu"], v["working"], v["my_gen"]), ("nvidia-rtx", 12, "NVIDIA RTX"))
            self.assertEqual([g[0]["token"] for g in v["groups"]], ["PROTON_DLSS_UPGRADE=1"])
            gs._HW.update(gen="nvidia-gtx", model="NVIDIA GeForce GTX 1080")
            v = gs.launch_tips_view("42", self.cfg, "")   # only 3 GTX reports: all NVIDIA players
            self.assertEqual((v["gpu"], v["working"], v["my_gen"]), ("nvidia", 15, "NVIDIA GTX and older"))
            self.assertEqual([g[0]["token"] for g in v["groups"]], ["PROTON_USE_WINED3D=1"])   # no DLSS

    def test_off_and_not_downloaded_yet(self):
        self.assertEqual(gs.launch_tips_view("42", {"launch_tips": False}, "")["enabled"], False)
        with mock.patch.object(gs, "pdb_refresh_soon") as soon:
            v = gs.launch_tips_view("42", self.cfg, "")
        soon.assert_called_once()
        self.assertFalse(v["ready"])
        d = gs.CACHE_DIR / "protondb"
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"failed": True, "checked": 1}))
        self.assertTrue(gs.launch_tips_view("42", self.cfg, "")["failed"])

    def test_refresh_downloads_builds_and_skips_same_month(self):
        import io, tarfile
        reports = [pdb_report(1000 + i, self.NOW, lo="PROTON_ENABLE_WAYLAND=1 %command%") for i in range(1200)]
        raw = json.dumps(reports).encode()
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            info = tarfile.TarInfo("reports_piiremoved.json")
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
        listing = json.dumps([{"name": "reports_oct1_2026.tar.gz"}, {"name": "reports_nov1_2026.tar.gz"}]).encode()
        asked = []

        def fake_open(req, timeout=0):
            asked.append(req.full_url)
            body = listing if req.full_url == gs.PDB_LIST_URL else buf.getvalue()
            return io.BytesIO(body)
        with mock.patch.object(gs.urllib.request, "urlopen", fake_open), \
             mock.patch.object(gs, "games_running", return_value=[]):
            self.assertTrue(gs.pdb_refresh(self.cfg, force=True))
            self.assertEqual(asked[-1], gs.PDB_RAW_URL + "reports_nov1_2026.tar.gz")
            meta = json.loads((gs.CACHE_DIR / "protondb/meta.json").read_text())
            self.assertEqual((meta["source"], meta["games"], meta["failed"]), ("reports_nov1_2026.tar.gz", 1200, False))
            self.assertFalse((gs.CACHE_DIR / "protondb/download.tar.gz").exists())   # thrown away
            self.assertIsNotNone(gs.pdb_entry("1005")[0])
            asked.clear()
            self.assertFalse(gs.pdb_refresh(self.cfg))            # checked less than a week ago
            gs.pdb_refresh(self.cfg, force=True)
            self.assertEqual(asked, [gs.PDB_LIST_URL])            # same month: no download
            meta_file = gs.CACHE_DIR / "protondb/meta.json"
            meta = json.loads(meta_file.read_text())
            meta_file.write_text(json.dumps({**meta, "format": 1}))   # made by an older gamesync
            asked.clear()
            self.assertTrue(gs.pdb_refresh(self.cfg))             # not waiting a week for that
            self.assertEqual(asked, [gs.PDB_LIST_URL, gs.PDB_RAW_URL + "reports_nov1_2026.tar.gz"])
            self.assertEqual(json.loads(meta_file.read_text())["format"], gs.PDB_FORMAT)
        self.assertFalse(gs.pdb_refresh({"launch_tips": False}, force=True))


class AchievementIconTests(unittest.TestCase):
    def test_new_address_first_then_old(self):
        import io
        jpeg = b"\xff\xd8\xff\xe0 fake"
        asked = []

        def fake_open(url, timeout=0):
            asked.append(url)
            if "shared.akamai" in url:                  # new address missing: older-style game
                raise gs.urllib.error.HTTPError(url, 404, "Not Found", None, None)
            return io.BytesIO(jpeg)
        name = "a" * 40 + ".jpg"
        with mock.patch.object(gs.urllib.request, "urlopen", fake_open):
            path = gs.cached_icon("111", name)
        self.assertEqual(path.read_bytes(), jpeg)
        self.assertEqual([u.split("/")[2] for u in asked],
                         ["shared.akamai.steamstatic.com", "cdn.akamai.steamstatic.com"])

    def test_new_address_only(self):
        import io
        name = "b" * 40 + ".jpg"

        def fake_open(url, timeout=0):          # old address gives an HTML error page
            return io.BytesIO(b"\xff\xd8ok" if "shared.akamai" in url else b"<html>404")
        with mock.patch.object(gs.urllib.request, "urlopen", fake_open):
            self.assertIsNotNone(gs.cached_icon("4530370", name))
        with mock.patch.object(gs.urllib.request, "urlopen", side_effect=OSError("offline")):
            self.assertIsNone(gs.cached_icon("4530370", "c" * 40 + ".jpg"))


class SteamLinkCommandTests(unittest.TestCase):
    """steam:// must reach the launcher the desktop names, even when its Exec is quoted (stm)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.user, self.system = self.tmp / "user", self.tmp / "system"
        for d in (self.user, self.system):
            (d / "applications").mkdir(parents=True)
        self.launcher = self.tmp / "bin with space" / "steam"
        self.launcher.parent.mkdir()
        self.launcher.write_text("#!/bin/sh\n")
        self.launcher.chmod(0o755)
        env = {"XDG_DATA_HOME": str(self.user), "XDG_DATA_DIRS": str(self.system)}
        for patch in (mock.patch.dict(os.environ, env),
                      mock.patch.object(gs, "desktop_env", lambda: dict(os.environ)),
                      mock.patch.object(gs.subprocess, "run", side_effect=OSError)):
            patch.start()
            self.addCleanup(patch.stop)

    def entry(self, where, exec_line):
        (where / "applications" / "steam.desktop").write_text(
            "[Desktop Entry]\nName=Steam\n" + exec_line + "\n\n[Desktop Action Library]\n"
            "Exec=/wrong steam://open/games\n")

    def test_quoted_exec_is_used(self):
        self.entry(self.user, f'Exec="{self.launcher}" %U')
        self.entry(self.system, "Exec=/bin/sh %U")
        self.assertEqual(gs.link_command("steam://open/games"),
                         [str(self.launcher), "steam://open/games"])

    def test_missing_program_falls_back_to_next_folder(self):
        self.entry(self.user, 'Exec="/nowhere/steam" %U')
        self.entry(self.system, f'Exec="{self.launcher}" -silent %F %i')
        self.assertEqual(gs.link_command("steam://exit"), [str(self.launcher), "-silent", "steam://exit"])

    def test_nothing_found_uses_xdg_open(self):
        self.assertIsNone(gs.link_command("steam://exit"))
        seen = []
        with mock.patch.object(gs, "_spawn_desktop", lambda argv, what: seen.append(argv)), \
                mock.patch.object(gs.shutil, "which", lambda name: "/usr/bin/" + name):
            gs.open_steam_link("steam://exit")
        self.assertEqual(seen, [["xdg-open", "steam://exit"]])



class HubTests(DashboardServerTests):
    """What the Hub page needs: the player, highlights, captures, and starting a game."""

    # only this class's own tests, not DashboardServerTests' again
    for _name in [n for n in dir(DashboardServerTests) if n.startswith("test_")]:
        locals()[_name] = None
    del _name

    def test_play_starts_the_game_through_steam(self):
        with mock.patch.object(gs, "open_steam_link") as link:
            status, body, _ = self.req("POST", "/api/games/42/play", {})
            self.assertEqual(status, 200)
            link.assert_called_once_with("steam://rungameid/42")
            link.reset_mock()
            self.assertEqual(self.req("POST", "/api/games/999/play", {})[0], 409)   # not installed
            self.assertEqual(self.req("POST", "/api/games/42/play", {}, token="wrong")[0], 401)
            self.assertNotEqual(self.req("GET", "/api/games/42/play")[0], 200)
            link.assert_not_called()

    def test_player_name_and_avatar(self):
        config = self.tmp / "Steam/config"
        config.mkdir(exist_ok=True)
        (config / "loginusers.vdf").unlink(missing_ok=True)
        root = gs.find_steam_root()
        self.assertEqual(gs.player_info(root, "1"), {"name": "", "avatar": False})
        self.assertEqual(self.req("GET", "/api/avatar")[0], 404)
        sid = 1 + gs.STEAMID64_BASE
        (config / "loginusers.vdf").write_text(f'"users"\n{{\n\t"{sid}"\n\t{{\n\t\t"PersonaName"\t\t"Robin"\n\t}}\n}}\n')
        (config / "avatarcache").mkdir()
        (config / f"avatarcache/{sid}.png").write_bytes(b"\x89PNG")
        self.assertEqual(gs.player_info(root, "1"), {"name": "Robin", "avatar": True})
        self.assertEqual(self.req("GET", "/api/avatar")[0], 200)
        self.assertEqual(self.req("GET", "/api/avatar", token="wrong")[0], 401)

    def report(self, cache=None):
        installed = gs.installed_games(gs.find_steam_root())
        return gs.game_report("42", self.cfg, cache or gs.CloudCache(), installed, {"42": "gamesync run %command%"})

    def test_open_game_shows_at_once(self):
        old, gs.STATE_DIR = gs.STATE_DIR, self.tmp / "state"
        self.addCleanup(setattr, gs, "STATE_DIR", old)
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)
        gs.set_launch_options(game, "gamesync run %command%")
        cache = self.httpd.cache

        def state():
            return next(g for g in self.req("GET", "/api/overview")[1]["games"] if g["app"] == "42")
        self.assertEqual((state()["state"], state()["playing_since"]), ("synced", None))
        cache.PLAYING_TTL = cache.ttl = 9999   # whatever was read from the cloud stays "fresh"
        gs.mark_running("42", True, gs._launches_dir())
        self.assertEqual(state()["state"], "syncing")   # downloading before the game
        gs.mark_running("42", True)
        g = state()
        self.assertEqual(g["state"], "playing")
        self.assertAlmostEqual(g["playing_since"], time.time(), delta=5)
        self.assertEqual(self.req("GET", "/api/live")[1]["live"]["42"]["state"], "playing")
        self.assertEqual(self.req("GET", "/api/live", token="wrong")[0], 401)
        gs.mark_running("42", False)
        self.assertEqual(state()["state"], "syncing")   # uploading after it
        (game.saves / "slot.save").write_text("level 9")
        gs.push_saves(game)
        gs.mark_running("42", False, gs._launches_dir())
        self.assertEqual(state()["state"], "synced")     # the new upload is read, not the old copy
        self.assertEqual(self.req("GET", "/api/live")[1], {"live": {}})

    def test_lock_left_by_a_crash_is_not_playing(self):
        game = gs.Game("42", self.cfg)
        gs.push_saves(game)
        gs.write_lock(game)
        self.assertEqual(self.report()["state"], "playing")
        with mock.patch.object(gs.os, "kill", side_effect=ProcessLookupError):
            self.assertEqual(self.report()["state"], "synced")

    def test_run_leaves_a_note_from_start_to_end(self):
        seen = []

        def run_game(app, argv, cfg):
            seen.append(gs.games_running(gs._launches_dir()))
            raise RuntimeError("boom")
        with mock.patch.object(gs, "run_game", run_game), self.assertRaises(RuntimeError):
            gs.cmd_run(mock.Mock(command=["true"], app="42"), self.cfg)
        self.assertEqual((seen, gs.games_running(gs._launches_dir())), ([["42"]], []))

    def test_several_steam_accounts(self):
        root = self.tmp / "Steam"
        (root / "config").mkdir(exist_ok=True)
        for acct in ("2", "3"):
            (root / "userdata" / acct).mkdir()

        def write(**users):   # u1="..." -> account 1 with these lines
            text = "".join(f'\t"{int(u[1:]) + gs.STEAMID64_BASE}"\n\t{{\n{lines}\n\t}}\n' for u, lines in users.items())
            (root / "config/loginusers.vdf").write_text(f'"users"\n{{\n{text}}}\n')
        with mock.patch.dict(os.environ):
            del os.environ["GAMESYNC_ACCOUNT_ID"]
            write(u1='"MostRecent" "0"\n"timestamp" "900"', u2='"MostRecent" "1"\n"timestamp" "100"')
            self.assertEqual(gs.find_account_id(root, {}), "2")
            write(u1='"timestamp" "100"', u3='"timestamp" "300"', u2='"timestamp" "200"')   # no MostRecent
            self.assertEqual(gs.find_account_id(root, {}), "3")
            write(u9='"MostRecent" "1"', u1='"timestamp" "100"')   # 9 has no folder here
            self.assertEqual(gs.find_account_id(root, {}), "1")
            self.assertEqual(gs.find_account_id(root, {"account_id": "2"}), "2")   # the setting wins
            write(u1='"PersonaName" "a"', u2='"PersonaName" "b"')   # nothing to go by: ask
            self.assertRaises(gs.GameSyncError, gs.find_account_id, root, {})

    def test_highlights_leave_out_hidden_and_unrated(self):
        def a(bit, hidden=False):
            return {"stat": 1, "bit": bit, "api": f"A{bit}", "name": f"N{bit}", "desc": "", "hidden": hidden,
                    "icon": "", "icon_gray": ""}
        schema = [a(0), a(1), a(2, hidden=True), a(3), a(4), a(5)]
        stats = {1: {"type": gs.KV_INT, "data": 0b11, "times": {0: T1, 1: T0}}}
        rarity = {"A0": 90, "A1": 80, "A2": 70, "A3": 20, "A4": 30}   # A5: no number known
        h = gs.achievement_highlights(schema, stats, rarity)
        self.assertEqual((h["last"]["name"], h["next"]["name"]), ("N0", "N4"))
        self.assertEqual(gs.achievement_highlights([], {}), {"last": None, "next": None})

    def test_overview_has_what_the_hub_shows(self):
        shots = self.tmp / "Steam/userdata/1/760/remote/42/screenshots"
        shots.mkdir(parents=True)
        for i in range(8):
            (shots / f"{i}.jpg").write_bytes(b"x")
            os.utime(shots / f"{i}.jpg", (T0 + i, T0 + i))
        report = gs.game_report("42", self.cfg, gs.CloudCache(), gs.installed_games(gs.find_steam_root()), {})
        self.assertEqual([x["name"] for x in report["shots"]], [f"{i}.jpg" for i in range(7, 1, -1)])
        self.assertEqual(set(report["highlights"]), {"last", "next"})
        self.assertIn("player", gs.build_overview(self.cfg, gs.CloudCache()))

    def test_page_files_and_translations(self):
        status, page, _ = self.req("GET", "/")
        for path in re.findall(r'(?:src|href)="(/[\w.-]+)"', (HERE.parent / "ui/index.html").read_text()):
            self.assertEqual(self.req("GET", path)[0], 200, path)
        pt = (HERE.parent / "ui/i18n.js").read_text(encoding="utf-8")
        for text in ("Starting {g}…", "This game isn't installed on this PC"):
            self.assertIn(json.dumps(text, ensure_ascii=False) + ":", pt)


if __name__ == "__main__":
    unittest.main()
