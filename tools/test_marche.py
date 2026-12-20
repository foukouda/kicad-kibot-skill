#!/usr/bin/env python3
"""Tests of marche.py on a small made-up board. No KiCad needed: the ERC/DRC check is replaced.

  python tools/test_marche.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "kicad-kibot" / "scripts"))
import amdec as A  # noqa: E402
import marche as M  # noqa: E402

PART = '\t(footprint "x"\n\t\t(layer "F.Cu")\n\t\t(uuid "{r}")\n\t\t(property "Reference" "{r}")\n\t\t(property "MPN" "{m}")\n\t)\n'
BOARD = ('(kicad_pcb\n\t(version 1)\n\t(segment (start 0 0) (end {x} 0) (width 0.2) (layer "F.Cu"))\n\t(gr_text "{t}" (layer "F.SilkS"))\n'
         + PART.format(r="J1", m="CONN") + PART.format(r="U1", m="CHIP") + ")\n")
CONF = {"chaleur": {"ambiante_C": 40, "cas": [{"nom": "a", "h": 5, "pertes_mW": {"U1.9": 100}}], "limites_C": {"U1": 85}},
        "rayonnement": {"classe": "B", "cables": {"J1": {"longueur_m": 1}}, "sources": {"s": {}, "t": {}}},
        "esd": {"niveau_kV": 4, "broches": {"J1 bus": {}}}, "alimentation": {"cable_m": [0.2, 1]},
        "champ": {"sources": {"sw": {}}, "victimes": {"in": {"limite_uV": 1}}}}
HEAT = [{"nom": "a", "max": 70, "moyenne": 60, "parts": {"U1": 70}}]
RAD = {"s": {"marge_dB": 20}, "t": {"marge_dB": 20}}


class Gate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "x.kicad_pro").write_text("{}")
        (self.d / "x.kicad_sch").write_text("")
        self.board()
        (self.d / "Simulation").mkdir()
        self.conf(CONF)
        self.quiet(M.init, self.d)
        prof = json.loads((self.cert / "profil.json").read_text("utf-8"))
        for k, w in M.PROFILE.items():
            prof[k] = False if w == M.BOOL else 20 if w == M.NUM else "x" if w == M.TEXT else w[0]
        prof["connecteurs"] = {"J1": {"role": "alim", "cable_max_m": 1, "accessible": True}}
        self.prof = prof
        self.profile()
        self.real_auto = M.Case.auto
        M.Case.auto = lambda s, c: ([], "") if c == "regles" else self.real_auto(s, c)

    def tearDown(self):
        M.Case.auto = self.real_auto
        self.tmp.cleanup()

    cert = property(lambda s: s.d / "Certification")

    def quiet(self, f, *a):
        with contextlib.redirect_stdout(io.StringIO()):
            return f(*a)

    def board(self, x=5, t="V1"):
        (self.d / "x.kicad_pcb").write_text(BOARD.format(x=x, t=t))
        old = time.time() - 100
        os.utime(self.d / "x.kicad_pcb", (old, old))

    def conf(self, c):
        (self.d / "Simulation/simulation.json").write_text(json.dumps(c), "utf-8")

    def profile(self, **k):
        self.prof.update(k)
        (self.cert / "profil.json").write_text(json.dumps(self.prof), "utf-8")

    def prove(self, cid, data, nature="simulation", name="r.json", **k):
        f = self.d / name
        f.write_text(data if isinstance(data, str) else json.dumps(data), "utf-8")
        a = SimpleNamespace(preuve=cid, nature=nature, fichier=str(f), valeur=None, limite=None, incertitude=None)
        vars(a).update(k)
        self.quiet(M.Case(self.d).add, a)
        return self.state(cid)

    def state(self, cid):
        return M.Case(self.d).state(cid)[0]

    def test_nothing_is_open_at_first(self):
        self.assertFalse(self.quiet(M.locks, M.Case(self.d)))

    def test_profile_must_be_complete(self):
        for k, v in (("radio", None), ("courant_max_A", "20"), ("courant_max_A", True), ("environnement", "x"), ("produit", " ")):
            good = self.prof[k]
            self.profile(**{k: v})
            self.assertTrue(M.Case(self.d).faults, k)
            self.profile(**{k: good})
        self.assertFalse(M.Case(self.d).faults)
        self.profile(grand_public=True, environnement="industrie")
        self.assertTrue(M.Case(self.d).faults)

    def test_heat(self):
        self.assertEqual(self.prove("chaleur", HEAT), "OK")
        self.assertEqual(self.prove("chaleur", [{**HEAT[0], "parts": {"U1": 76}}]), "ÉCHEC")       # 9 C left
        self.assertEqual(self.prove("chaleur", [{**HEAT[0], "parts": {}}]), "ÉCHEC")
        self.assertEqual(self.prove("chaleur", []), "ÉCHEC")
        self.prove("chaleur", HEAT)
        self.profile(ambiante_max_C=45)
        self.assertEqual(self.state("chaleur"), "ÉCHEC")

    def test_heat_wants_a_limit_for_each_hot_part(self):
        c = json.loads(json.dumps(CONF))
        c["chaleur"]["cas"][0]["pertes_mW"]["R7"] = 50
        self.conf(c)
        self.assertEqual(self.prove("chaleur", HEAT), "ÉCHEC")

    def test_radiation(self):
        self.assertEqual(self.prove("rayonnement", RAD), "OK")                                     # 20 and 20 dB: 14 dB together
        self.assertEqual(self.prove("rayonnement", {"s": {"marge_dB": 12}, "t": {"marge_dB": 12}}), "ÉCHEC")   # 6 dB together
        self.assertEqual(self.prove("rayonnement", {"s": {"marge_dB": 40}}), "ÉCHEC")              # one source missing
        self.prove("rayonnement", RAD)
        self.prof["connecteurs"]["J1"]["cable_max_m"] = 2
        self.profile()
        self.assertEqual(self.state("rayonnement"), "ÉCHEC")

    def test_discharge_and_hot_plug(self):
        ok = {"esd": [{"Broche": "J1 bus", "Limite": "OK"}], "branchement": [{"Câble": "1 m", "Limite": "OK"}]}
        self.assertEqual(self.prove("decharge", ok), "OK")
        self.assertEqual(self.prove("branchement", ok), "OK")
        self.assertEqual(self.prove("decharge", {"esd": [{"Broche": "J1 bus", "Limite": "**trop fort**"}]}), "ÉCHEC")
        self.assertEqual(self.prove("branchement", {"branchement": []}), "ÉCHEC")
        self.assertEqual(self.prove("decharge", {"esd": []}), "ÉCHEC")

    def test_coupling_needs_its_report(self):
        res = {"couplages": {"sw": {}}}
        self.assertEqual(self.prove("couplage", res, name="champ.json"), "ÉCHEC")
        (self.d / "champ.md").write_text("ok", "utf-8")
        self.assertEqual(self.prove("couplage", res, name="champ.json"), "OK")
        (self.d / "champ.md").write_text("| x | **dépasse** |", "utf-8")
        self.assertEqual(self.prove("couplage", res, name="champ.json"), "ÉCHEC")

    def test_review_decisions(self):
        head = "| Niveau | Règle | Nombre | Où | Premier constat | Décision |\n"
        self.assertEqual(self.prove("revue", head + "| erreur | A-1 | 1 | x | y | sans objet |\n", name="revue.md"), "OK")
        self.assertEqual(self.prove("revue", head + "| erreur | A-1 | 1 | x | y | |\n", name="revue.md"), "ÉCHEC")

    def test_a_proof_gets_old(self):
        self.prove("rayonnement", RAD)
        self.prove("chaleur", HEAT)
        self.board(t="V1 new text")
        self.assertEqual(self.state("rayonnement"), "OK")          # silkscreen only
        self.board(x=6)
        self.assertEqual(self.state("rayonnement"), "PÉRIMÉ")      # copper
        self.board()
        c = json.loads(json.dumps(CONF))
        c["rayonnement"]["cables"]["J1"]["longueur_m"] = 2
        self.conf(c)
        self.assertEqual(self.state("rayonnement"), "PÉRIMÉ")
        self.assertEqual(self.state("chaleur"), "OK")              # its values did not move
        self.profile(version="2")
        self.assertEqual(self.state("chaleur"), "PÉRIMÉ")

    def test_an_edited_proof_is_refused(self):
        self.prove("chaleur", HEAT)
        (self.cert / "preuves/chaleur/r.json").write_text(json.dumps([{**HEAT[0], "parts": {"U1": 20}}]), "utf-8")
        self.assertEqual(self.state("chaleur"), "PÉRIMÉ")

    def test_old_result_wrong_kind_and_auto_are_refused(self):
        with self.assertRaises(SystemExit):
            self.prove("essai-emission", "x" * 300, nature="simulation", name="r.pdf")
        with self.assertRaises(SystemExit):
            self.prove("pieces", "x" * 300, nature="document", name="r.pdf")
        now = time.time() + 100
        os.utime(self.d / "x.kicad_pcb", (now, now))
        with self.assertRaises(SystemExit):
            self.prove("chaleur", HEAT)

    def test_measured_margin(self):
        go = lambda v, u: self.prove("mesure-cables", "x" * 300, nature="mesure", name="m.txt", valeur=v, limite=14, incertitude=u)
        self.assertEqual(go(5, 6), "OK")
        self.assertEqual(go(9, 2), "ÉCHEC")       # 5 dB, 6 at least
        self.assertEqual(go(5, 10), "ÉCHEC")      # uncertainty wins
        for bad in ((None, 6), (float("nan"), 6), (5, -1)):
            with self.assertRaises(SystemExit):
                go(*bad)

    def test_documents(self):
        self.assertEqual(self.prove("dossier", "x" * 300, nature="document", name="d.md"), "OK")
        self.assertEqual(self.prove("dossier", "x" * 300 + " À COMPLÉTER", nature="document", name="d.md"), "ÉCHEC")
        self.assertEqual(self.prove("dossier", "ok", nature="document", name="d.md"), "ÉCHEC")
        f = self.cert / "analyse-risques.md"
        self.assertEqual(self.state("risques"), "MANQUE")
        row = "| d{} | s | 2 | 2 | m | n | {} | p |\n"
        f.write_text("| Danger | S | G | P | M | A | Reste | Preuve |\n|---|---|---|---|---|---|---|---|\n" + "".join(row.format(i, 4) for i in range(6)) + "x" * 200, "utf-8")
        self.assertEqual(self.state("risques"), "OK")
        f.write_text(f.read_text("utf-8").replace("| 4 |", "| 8 |", 1), "utf-8")
        self.assertEqual(self.state("risques"), "MANQUE")

    def study(self, **change):
        rows = A.wanted(self.d / "x.kicad_pcb")
        for x in rows:
            x.update(effet_carte="e", effet_utilisateur="u", gravite="2", probabilite="2", detection="1", gravite_apres="2", probabilite_apres="2")
        rows[0].update(change)
        A.save(self.cert / "amdec.csv", rows)
        return rows

    def test_failure_modes(self):
        self.assertEqual(self.state("amdec"), "MANQUE")
        rows = self.study()
        self.assertEqual({"J1", "U1"} - {x["pieces"] for x in rows}, set())
        self.assertEqual(self.state("amdec"), "OK")
        done = {"action": "a", "preuve": "p"}
        for bad in ({"effet_carte": ""}, {"gravite": "5"}, {"gravite": "4", "gravite_apres": "4", "probabilite": "1", "probabilite_apres": "1"},
                    {"gravite": "4", "gravite_apres": "4", **done}, {"probabilite_apres": "1"}, {"probabilite_apres": "3", **done},
                    {"gravite": "3", "detection": "4"}):
            self.study(**bad)
            self.assertEqual(self.state("amdec"), "MANQUE", bad)
        self.study(gravite="4", gravite_apres="4", probabilite_apres="1", **done)
        self.assertEqual(self.state("amdec"), "OK")
        A.save(self.cert / "amdec.csv", self.study()[:-1])         # one mode forgotten
        self.assertEqual(self.state("amdec"), "MANQUE")
        self.study()
        pcb = self.d / "x.kicad_pcb"
        pcb.write_text(pcb.read_text()[:-2] + PART.format(r="C1", m="CAP") + ")\n")      # a new part
        self.assertEqual(self.state("amdec"), "MANQUE")

    def test_signed_study(self):
        row = "| d{} | s | 2 | 2 | m | n | 4 | p |\n"
        risk = self.cert / "analyse-risques.md"
        risk.write_text("".join(row.format(i) for i in range(6)) + "x" * 200, "utf-8")
        self.study()
        ident = A.study_id(self.d, M.Case(self.d).print)
        blank = "%PDF" + "x" * 300
        (self.cert / "etude-risques.pdf").write_text(blank)
        sign = lambda data, **k: self.prove("etude-signee", data, nature="document", name="s.pdf", **{"document": ident, "signataire": "N", **k})
        for data, k in ((blank, {}), (blank + "s", {"document": "0"}), (blank + "s", {"document": None}), (blank + "s", {"signataire": " "}), ("x" * 300, {})):
            with self.assertRaises(SystemExit):
                sign(data, **k)
        self.assertEqual(sign(blank + "signed"), "OK")
        self.board(t="new text")
        self.assertEqual(self.state("etude-signee"), "OK")
        self.study(effet_carte="other")
        self.assertEqual(self.state("etude-signee"), "PÉRIMÉ")
        self.study()
        self.assertEqual(self.state("etude-signee"), "OK")
        risk.write_text(risk.read_text("utf-8") + "new", "utf-8")
        self.assertEqual(self.state("etude-signee"), "PÉRIMÉ")

    def test_parts_table(self):
        f = self.cert / "pieces.csv"
        line = "{};U1;tension V;{};5.5;V;fiche;{};oui;fabricant;oui\n"
        head = ";".join(M.PART_COLUMNS) + "\n"
        f.write_text(head + line.format("CHIP", "3,3", "") + line.format("CONN", "5", "plage recommandée"), "utf-8")
        self.assertEqual(self.state("pieces"), "OK")
        for txt in (head + line.format("CHIP", 3.3, ""), head + line.format("CHIP", 6, "x") + line.format("CONN", 1, ""),
                    head + line.format("CHIP", 5, "") + line.format("CONN", 1, "")):
            f.write_text(txt, "utf-8")
            self.assertEqual(self.state("pieces"), "MANQUE")

    def test_connectors(self):
        self.assertEqual(self.state("connecteurs"), "OK")
        self.prof["connecteurs"] = {"J9": self.prof["connecteurs"]["J1"]}
        self.profile()
        self.assertEqual(self.state("connecteurs"), "MANQUE")

    def test_special_products_are_stopped(self):
        for k in ("radio", "branche_au_secteur", "jouet", "medical", "vehicule", "pesage_ou_mesure_legale"):
            self.assertTrue(M.CHECKS["domaine"][3]({**self.prof, k: True}), k)
        self.assertFalse(M.CHECKS["domaine"][3](self.prof))

    def test_everything_proved_opens_and_one_gap_closes_all(self):
        real = M.Case.state
        M.Case.state = lambda s, c: ("OK", "")
        try:
            self.assertTrue(self.quiet(M.locks, M.Case(self.d)))
            M.Case.state = lambda s, c: ("MANQUE" if c == "chaleur" else "OK", "")
            self.assertFalse(self.quiet(M.locks, M.Case(self.d)))
        finally:
            M.Case.state = real


if __name__ == "__main__":
    unittest.main()
