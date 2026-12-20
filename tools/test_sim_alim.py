#!/usr/bin/env python3
"""Reading of the .meas lines of an LTspice log, single run and .step. Run: python tools/test_sim_alim.py (needs numpy)"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/kicad-kibot/scripts"))
import sim_alim as S  # noqa: E402

LOG = ("v_end: AVG(V(out))=4.98 FROM 0.001 TO 0.002\nt_ok: V(out)=2.9 AT 0.0019\n\n"
       "Measurement: vmax\n  step\tMAX(V(in))\tFROM\tTO\n     1\t5.47\t0\t0.003\n     2\t9.11\t0\t0.003\n\n"
       "Measurement: t29\n  step\tV(out)=2.9\n     1\t0.0019\n     2\t0.0020\n\n"
       "Measurement: never\n  step\tV(out)=9\n     1\tFAIL'ed\n     2\t0.1\n")


class Measures(unittest.TestCase):
    def test_log(self):
        with tempfile.TemporaryDirectory() as d:
            for enc in ("utf-8", "utf-16"):
                p = Path(d) / "a.log"
                p.write_text(LOG, encoding=enc)
                self.assertEqual(S.measures(p), {"v_end": 4.98, "t_ok": 0.0019, "vmax": [5.47, 9.11], "t29": [0.0019, 0.002]})


if __name__ == "__main__":
    unittest.main()
