"""Unit tests for gamesync. Run: python3 -m unittest discover -s tests"""

import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("gamesync", str(HERE.parent / "gamesync"))
spec = importlib.util.spec_from_loader("gamesync", loader)
gs = importlib.util.module_from_spec(spec)
loader.exec_module(gs)

# never touch the real log/state while testing
_TEST_STATE = Path(tempfile.mkdtemp(prefix="gamesync-test-"))
gs.STATE_DIR, gs.LOG_FILE = _TEST_STATE, _TEST_STATE / "gamesync.log"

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
        self.files["/".join(parts)] = obj

    def list_dirs(self, *parts):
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

    def test_session_playtime_adds_measured_minutes(self):
        g = FakeGame(FakeRemote())
        gs.push_session_playtime(g, base=165, start=1000, end=1000 + 120 * 60 + 59, cld={"minutes": 165})
        self.assertEqual(g.remote.files["42/playtime.json"]["minutes"], 285)
        self.assertEqual(g.remote.files["42/playtime.json"]["last_played"], 1000)

    def test_session_playtime_never_lowers_cloud(self):
        g = FakeGame(FakeRemote())
        gs.push_session_playtime(g, base=100, start=0, end=600, cld={"minutes": 500})
        self.assertEqual(g.remote.files, {})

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

        saves_b = self.use_pc("pc-b")
        check = f"import pathlib,sys; sys.exit(0 if pathlib.Path({str(saves_b)!r}, 'slot.save').read_text() == 'level 2' else 3)"
        self.assertEqual(self.run_game(check), 0)
        self.assertEqual(self.notes, [])


if __name__ == "__main__":
    unittest.main()
