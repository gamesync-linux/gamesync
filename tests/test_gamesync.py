"""Unit tests for gamesync. Run: python3 -m unittest discover -s tests"""

import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
loader = importlib.machinery.SourceFileLoader("gamesync", str(HERE.parent / "gamesync"))
spec = importlib.util.spec_from_loader("gamesync", loader)
gs = importlib.util.module_from_spec(spec)
loader.exec_module(gs)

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


if __name__ == "__main__":
    unittest.main()
