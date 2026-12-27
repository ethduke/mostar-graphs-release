"""Check the archived calls and graph labels without external software."""
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
from statistics import median
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
    import holdout
    import results
    import replay
    from figure import figures


class ArchiveTests(unittest.TestCase):
    def test_tables(self):
        with contextlib.redirect_stdout(io.StringIO()):
            results.check()
        data = json.loads((ROOT / "docs/timings.json").read_text())
        for host, expected, counts in (("mac", [37.74, 29.28, 48.11], (72, 37, 67, 15)),
                                       ("linux", [43.67, 33.84, 55.62], (72, 31, 59, 16))):
            rows = data[host]["rows"]
            table = holdout.summary(rows)
            self.assertEqual([round(table[k], 2) for k in ("geomean","low","high")], expected)
            for key, count in zip(("cgtea","adaptive","queue","disabled"), counts):
                chosen = [r for r in rows if key in r["wall"] and (key=="disabled" or r["layout"])]
                self.assertEqual(sum(holdout.ratio(r,key)>1 for r in chosen), count)
        large = json.loads((ROOT / "docs/large.json").read_text())
        self.assertEqual([median(large["wall"][k]) for k in ("formula","direct")],
                         [405712417, 28809560958])

    def test_rerun(self):
        hosts, text = replay.table()
        self.assertEqual(text, (replay.RUN/'calls.csv').read_text())
        self.assertEqual(len(text.splitlines()), 1 + 3200 * len(hosts))
        for path, content in figures(hosts).items():
            self.assertEqual(content, path.read_text())
        self.assertEqual(set(hosts), {'mac', 'linux'})
        stats = replay.report(hosts['mac'])
        self.assertEqual([round(stats[k], 2) for k in ('geomean','low','high')], [38.94,30.29,49.54])
        self.assertEqual([stats[k] for k in ('all_cgtea_wins','disabled_wins','adaptive_wins','queue_wins')],
                         [96,16,39,64])
        linux = replay.report(hosts['linux'])
        self.assertEqual([round(linux[k], 2) for k in ('geomean','low','high')], [41.74,33.88,51.38])
        self.assertEqual([linux[k] for k in ('all_cgtea_wins','disabled_wins','adaptive_wins','queue_wins')],
                         [96,16,32,51])
        for mac, other in zip(hosts['mac'], hosts['linux'], strict=True):
            self.assertTrue(all(mac[k] == other[k] for k in replay.KEYS))
        self.assertEqual([round(replay.large()[k],3) for k in ('formula','direct')], [0.383,25.333])

    def test_station_record(self):
        trials = json.loads((ROOT / "docs/station-trials.json").read_text())["trials"]
        self.assertEqual(len({(r["n"],r["p"],r["seed"]) for r in trials}), 36)
        self.assertEqual({r["diameter"] for r in trials}, {11})
        example = gzip.decompress((ROOT / "examples/diameter11-p4.json.gz").read_bytes())
        self.assertEqual(hashlib.sha256(example).hexdigest(), trials[0]["sha256"])
