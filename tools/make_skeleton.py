#!/usr/bin/env python3
"""Build skills/kicad-kibot/assets/skeleton/ from an empty house-style KiCad project.

The source is the first OPEN_TEMP (2026-10-24): every documentation page and functional sheet
drawn in the OPEN_PHASE style, no circuit yet. Its project-specific texts are replaced by neutral
ones and by placeholders that new_project.py fills in:

  __PROJECT__  __BOARD__  __REPO__  __TAGLINE__  __COMPANY__  __DESIGNER__
  __MAIN_FILE__ / __MAIN_NAME__   page 4 (main IC sheet): file stem and sheet name
  __FE_FILE__ / __FE_NAME__       page 5 (front-end sheet)

Usage: python -I tools/make_skeleton.py <source project dir>
"""
import json
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DST = REPO / "skills" / "kicad-kibot" / "assets" / "skeleton"
SRC_NAME = "OPEN_TEMP"
SRC_REPO = "foukouda/OPEN_TEMP"
MAIN_FILE, MAIN_NAME = "AD7124-8 - ADC", "AD7124-8_ADC"
FE_FILE, FE_NAME = "NTC - Thermistors", "NTC_Inputs"

# Quoted strings whose content STARTS with the key are replaced as a whole (\n = new line).
TEXTS = {
    # Main IC sheet
    "AD7124-8   ·   ADC SIGMA-DELTA": "CIRCUIT PRINCIPAL   ·   RÉFÉRENCE, FONCTION, CARACTÉRISTIQUE CLÉ",
    "IC1 AD7124-8 (LFCSP-32": "À remplir : IC1 (référence, boîtier) et sa fonction, ses entrées et sorties, sa liaison avec "
                             "l'hôte (bus, broches de contrôle).",
    "• Référence : ratiométrique": "• À remplir : configuration de IC1 (broches tirées haut ou bas, mode, référence), "
                                  "avec la page et le tableau de la fiche technique.\n• Une puce par décision, avec sa raison.",
    "À compléter avec le placement": "À compléter avec le placement : découplage au plus près des broches d'alimentation, "
                                     "pad exposé, signaux analogiques loin des pistes numériques.",
    "À compléter : courant AVDD / IOVDD": "À compléter : courant par rail selon le mode de fonctionnement, bruit et "
                                          "résolution effective.",
    "AD7124-8 datasheet": "IC1 datasheet",
    "https://www.analog.com/en/products/ad7124-8.html": "https://github.com/__REPO__#specifications",
    # Block Diagram
    "SCHÉMA BLOC   ·   CHAÎNE DE MESURE NTC": "SCHÉMA BLOC   ·   CHAÎNE PRINCIPALE   ·   PRÉLIMINAIRE",
    "NTC PROBES": "INPUTS",
    "J?  probe connectors": "J?  input connectors\nchannels 1 ... N",
    "NTC CHANNELS": "FRONT-END  (x N)",
    "Bridge resistor + NTC": "Signal conditioning\nto be defined",
    "AIN0 ... AIN15": "IN0 ... INn",
    "IC1\\nAD7124-8": "IC1\nMAIN IC\n\nfunction\nkey figures\nto be defined",
    "SCLK, DIN,": "bus lines\nto be defined",
    "Host MCU\\n\\nSPI master": "Host MCU\n\nbus master\nsupply",
    "AD7124-8 analog supply": "IC1 analog supply, range to be defined",
    "Schéma bloc préliminaire": "Schéma bloc préliminaire, dessiné avant le schéma. À redessiner à partir du vrai design : "
                                "références, valeurs et gains tirés du schéma (README, DESIGN REVIEW).",
    "Sensors:": "Inputs:",
    "NTC thermistors": "to be defined",
    "ADC:": "Main IC:",
    "AD7124-8, 24 bit": "to be defined",
    # Connectors
    "CONNECTEURS   ·   SONDES NTC": "CONNECTEURS   ·   ENTRÉES ET INTERFACE HÔTE",
    "Connecteurs des sondes NTC": "À remplir : connecteurs d'entrée et connecteur hôte (bus de communication, "
                                  "alimentation, GND), avec leur brochage.",
    "• Type de connecteur des sondes": "• Type de connecteur et nombre de voies.\n• Connecteur hôte : brochage du bus, "
                                       "alimentation.\n• Protection des entrées (ESD, inversion, surtension).",
    # Front-end sheet
    "THERMISTANCES NTC   ·": "FRONT-END   ·   VOIES D'ENTRÉE ET FILTRES",
    "Voies de mesure des thermistances": "À remplir : voies d'entrée, conditionnement du signal et filtres vers IC1 (page 4).",
    "• Nombre de voies NTC": "• Nombre de voies.\n• Signal d'entrée : nature, plage, sensibilité.\n"
                             "• Filtre d'entrée : fréquence de coupure, protection.",
    "À compléter : pistes des sondes": "À compléter : entrées loin des signaux numériques, filtres près de IC1, "
                                       "composants de précision à l'écart des sources de chaleur.",
    "À compléter : courant dans chaque pont": "À compléter : gain et sensibilité de chaque voie, résolution par LSB, "
                                              "budget d'erreur.",
    # Cover page
    "NTC temperature sensing": "__TAGLINE__",
    "DESIGN NOTE:\\nSensors": "DESIGN NOTE:\nInputs: to be defined.",
    "DESIGN NOTE:\\nADC": "DESIGN NOTE:\nMain IC: to be defined.",
    # Power - Sequencing
    "Ordre de montée des rails": "Ordre de montée des rails (page 6), temps d'établissement et délai minimal avant la mise "
                                 "en service de IC1. À remplir quand l'alimentation est dessinée (simulations LTspice).",
    "Simulations LTspice prévues": "Simulations LTspice prévues dans Simulation/LTspice (démarrage, ondulation, PSRR, "
                                   "filtres d'entrée).",
    "• Rails d'abord":"• Rails d'abord, puis reset et configuration de IC1 par l'hôte.\n"
                       "• Vérifier les contraintes de séquencement de la fiche technique.",
    # Power Supply
    "Alimentation de l'AD7124-8": "À remplir : alimentation de la carte, rails analogiques et numériques. Architecture à "
                                  "définir à partir de la tension fournie par l'hôte.",
    "• Tension d'entrée fournie": "• Tension d'entrée fournie par l'hôte.\n• Rail analogique : régulateur faible bruit "
                                  "dédié ou rail filtré.\n• Rail numérique : niveau de l'interface hôte.",
    # Project Architecture
    "DATA ACQUISITION": "MAIN FUNCTION",
    "IC1 AD7124-8": "IC1 main IC\nfunction, key figures\ninterface to the host\n(to be drawn)",
    "NTC FRONT-END": "FRONT-END",
    "NTC thermistor channels": "Input channels\nSignal conditioning\nInput filter per channel\n(to be drawn)",
    "AVDD analog rail": "Analog rail\nDigital rail\nRegulator to be defined\n(to be drawn)",
    "J?  NTC probe connectors": "J?  input connectors\nJ?  host connector:\n      bus, supply, GND\n(to be drawn)",
    "Host MCU, through Connectors": "Host MCU, through Connectors\nbus master, supplies the board",
    "NTC probes": "Inputs",
    "N x NTC voltage": "N x input signal",
    "SCLK, DIN, DOUT/RDY, CS": "bus lines",
    "Analog signal (NTC)": "Analog signal",
    "Digital interface (SPI)": "Digital interface",
    "[4]  AD7124-8 ADC": "[4]  __MAIN_FILE__",
    "[5]  NTC Inputs": "[5]  __FE_FILE__",
    "RELEASE_BODY_UNRELEASED_VALUE": "",
}
# Exact replacements on the raw text, in this order.
NAMES = [
    (f"https://github.com/{SRC_REPO}", "https://github.com/__REPO__"),
    (f"{MAIN_FILE}.kicad_sch", "__MAIN_FILE__.kicad_sch"),
    (f"{FE_FILE}.kicad_sch", "__FE_FILE__.kicad_sch"),
    (f'"{MAIN_FILE}"', '"__MAIN_FILE__"'),
    (f'"{FE_FILE}"', '"__FE_FILE__"'),
    (f'"{MAIN_NAME}"', '"__MAIN_NAME__"'),
    (f'"{FE_NAME}"', '"__FE_NAME__"'),
    (f"{SRC_NAME} - AD7124-8", "__PROJECT__ - __BOARD__"),
    ('(property "BOARD_NAME" "AD7124-8")', '(property "BOARD_NAME" "__BOARD__")'),
    ('"BOARD_NAME": "AD7124-8"', '"BOARD_NAME": "__BOARD__"'),
    (SRC_NAME, "__PROJECT__"),
    ('(date "2026-10-24")', '(date "__DATE__")'),
    ('(property "RELEASE_DATE" "24-Oct-2026")', '(property "RELEASE_DATE" "__RELEASE_DATE__")'),
    ('(property "RELEASE_DATE_NUM" "2026-10-24")', '(property "RELEASE_DATE_NUM" "__DATE__")'),
    # Company and designer come from --company / --designer, also on the board.
    ('(property "COMPANY" "OPEN THRUST LAB")', '(property "COMPANY" "__COMPANY__")'),
    ('(property "DESIGNER" "SIEBERT DIMITRY")', '(property "DESIGNER" "__DESIGNER__")'),
    ("APPROVED BY OPEN THRUST LAB.", "APPROVED BY __COMPANY__."),
]
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')


def kicad_escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def replace_texts(text, used):
    def sub(m):
        content = m.group(1)
        for prefix, new in TEXTS.items():
            if content.startswith(prefix):
                used.add(prefix)
                return '"' + kicad_escape(new) + '"'
        return m.group(0)
    return STRING.sub(sub, text)


def board_colours(text):
    """House red mask / white silk, as on the OPEN boards (kibot_globals prints these names), and the
    same names in the fabrication notes stored on the board (the CI rewrites them)."""
    text = re.sub(r'(\(type "(?:Top|Bottom) Silk Screen"\)\s*\(color )"[^"]*"', r'\1"White"', text)
    text = re.sub(r"(BE LPI, COLOR )[A-Z]+", r"\1RED", text)
    text = re.sub(r"(USING )[A-Z]+( NON-CONDUCTIVE)", r"\1WHITE\2", text)
    return re.sub(r'(\(type "(?:Top|Bottom) Solder Mask"\)\s*\(color )"[^"]*"', r'\1"#A0141CF0"', text)


def architecture_style(text):
    """Project Architecture as on the finished boards: signal links as thick as the rails (0.8 mm), brown
    "Page N" links, grey for the host block, which is outside the project."""
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    text = re.sub(r"(\(width )0\.35(\)\s*\(type solid\)\s*\(color (?:21 128 61|40 90 200) 1\))", r"\g<1>0.8\2", text)

    def page(m):
        colour = "120 120 120" if float(m.group(2)) > 300 and float(m.group(3)) < 120 else "100 70 50"
        return m.group(1) + f"(bold yes)\n\t\t\t\t(color {colour} 1)"
    text = re.sub(r'(\n\t\(text "Page \d+"\n[^\n]*\n\t\t\(at ([\d.]+) ([\d.]+) 0\)(?:(?!\n\t\)).)*?\(size [\d. ]+\)\n\t\t\t\t)'
                  r"\(color 0 0 0 1\)", page, text, flags=re.S)
    return text.replace("\n", nl)


# House net colours (references/pcb-style.md): power rails only, GND keeps the colour of its layer.
NET_COLOURS = {"+2.5VA": "rgb(40, 200, 90)", "+3.0VA": "rgb(0, 190, 160)", "+3.3V": "rgb(255, 220, 0)",
               "+5VA": "rgb(230, 50, 50)", "+6V": "rgb(255, 140, 0)"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(sys.argv[1])
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)
    used = set()
    renames = {f"{MAIN_FILE}.kicad_sch": "__MAIN_FILE__.kicad_sch", f"{FE_FILE}.kicad_sch": "__FE_FILE__.kicad_sch"}
    files = [p for p in src.glob("*.kicad_*") if p.suffix in (".kicad_sch", ".kicad_pro", ".kicad_pcb", ".kicad_prl")]
    files += [src / "lib" / "lib_sym" / f"{SRC_NAME}.kicad_sym"]
    files += list((src / "lib" / "lib_fp" / f"{SRC_NAME}.pretty").glob("*.kicad_mod"))
    for f in files:
        rel = f.relative_to(src).as_posix()
        rel = renames.get(rel, rel).replace(SRC_NAME, "SKELETON")
        raw = f.read_bytes().decode("utf-8")
        if f.suffix == ".kicad_pro":
            data = json.loads(raw)
            data["text_variables"]["RELEASE_BODY_UNRELEASED"] = ""
            data["text_variables"]["RELEASE_DATE"] = ""
            data["text_variables"]["RELEASE_DATE_NUM"] = ""
            data["text_variables"]["GIT_HASH_PCB"] = ""  # the source project's commit, not the new one's
            data["text_variables"]["GIT_HASH_SCH"] = ""
            data["text_variables"]["COMPANY"] = "__COMPANY__"
            data["text_variables"]["DESIGNER"] = "__DESIGNER__"
            data["net_settings"]["net_colors"] = NET_COLOURS
            raw = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        else:
            raw = replace_texts(raw, used)
            raw = re.sub(r'\(property "RELEASE_BODY_UNRELEASED" "(?:[^"\\]|\\.)*"\)',
                         '(property "RELEASE_BODY_UNRELEASED" "")', raw)
        for old, new in NAMES:
            raw = raw.replace(old, new)
        if f.suffix == ".kicad_pcb":
            raw = board_colours(raw)
        if rel == "Project Architecture.kicad_sch":
            raw = architecture_style(raw)
        if f.suffix == ".kicad_prl":  # 2 = net colours on all the copper, not only on the ratsnest
            raw = re.sub(r'("net_color_mode": )\d', r"\g<1>2", raw)
        out = DST / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw.encode("utf-8"))
        print("wrote", rel)
    unused = [k for k in TEXTS if k not in used and k != "RELEASE_BODY_UNRELEASED_VALUE"]
    leftovers = []
    for p in DST.rglob("*"):
        if p.is_file():
            t = p.read_text(encoding="utf-8")
            for word in ("AD7124", "NTC", "OPEN_TEMP", "Thermis", "foukouda",
                         "OPEN_PHASE", "OPEN_WEIGHT", "SIEBERT", "OPEN THRUST LAB"):
                if word in t:
                    leftovers.append(f"{p.name}: {word}")
    print("unused keys:", unused or "none")
    print("left-overs:", sorted(set(leftovers)) or "none")


if __name__ == "__main__":
    main()
