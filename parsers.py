import os
import re
import sys
from dataclasses import dataclass, field
from typing import Optional


NAMED_COLORS: dict[str, str] = {
    "rouge": "#FF5555", "red": "#FF5555",
    "bleu": "#5599FF",  "blue": "#5599FF",
    "vert": "#55CC55",  "green": "#55CC55",
    "orange": "#FF9933",
    "jaune": "#FFE055", "yellow": "#FFE055",
    "violet": "#CC66FF","purple": "#CC66FF",
    "cyan": "#44DDDD",
    "rose": "#FF88CC",  "pink": "#FF88CC",
    "blanc": "#FFFFFF", "white": "#FFFFFF",
    "gris": "#AAAAAA",  "gray": "#AAAAAA", "grey": "#AAAAAA",
}

DEFAULT_FONT_LYRICS    = 28
DEFAULT_FONT_CHORDS    = 18
DEFAULT_FONT_SECTION   = 16
DEFAULT_SECTION_COLOR  = "#AAAAAA"

# Bornes des valeurs d'en-tête : une taille absurde (TailleParoles: 999999)
# bloque la mise en page Qt et le navigateur de l'iPad.
FONT_SIZE_MIN = 8
FONT_SIZE_MAX = 300
TRANSPOSE_MIN = -24
TRANSPOSE_MAX = 24
SPEED_MIN = 1
SPEED_MAX = 10

# Au-delà, le fichier n'est pas une chanson : on refuse de le charger en mémoire.
MAX_FILE_BYTES = 2 * 1024 * 1024

TAB_WIDTH = 4

_HEX_COLOR_RE = re.compile(r'^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$')

# Accord valide : racine A-G, altération optionnelle, qualité, chiffres, basse optionnelle
_CHORD_TOKEN_RE = re.compile(
    r'^[A-G][#b]?(maj|Maj|min|m|M|dim|aug|sus|add)?[0-9]*(/[A-G][#b]?)?\*?$'
)


def extract_chord_positions(text: str) -> list:
    """Retourne [(col, 'Am'), ...] pour chaque accord de la ligne."""
    positions, i = [], 0
    while i < len(text):
        if text[i] != ' ':
            j = i + 1
            while j < len(text) and text[j] != ' ':
                j += 1
            positions.append((i, text[i:j]))
            i = j
        else:
            i += 1
    return positions


def is_chord_line(text: str) -> bool:
    """True si tous les tokens de la ligne sont des accords de guitare."""
    tokens = text.split()
    if not tokens:
        return False
    return all(_CHORD_TOKEN_RE.match(t) for t in tokens)


def resolve_color(value: str, default: str = "#FFFFFF") -> str:
    """Nom de couleur ou hexadécimal → '#RRGGBB'. Toute autre valeur → `default`."""
    v = value.strip().lower()
    if v in NAMED_COLORS:
        return NAMED_COLORS[v]
    m = _HEX_COLOR_RE.match(v)
    if m:
        return f"#{m.group(1).upper()}"
    return default


def is_safe_color(value: str) -> bool:
    """True si `value` est une couleur hexadécimale CSS valide ('#RGB', '#RRGGBB'…)."""
    return bool(value) and value.startswith('#') and bool(_HEX_COLOR_RE.match(value))


def _clamp_int(raw: str, lo: int, hi: int, default: int) -> int:
    try:
        return max(lo, min(hi, int(raw.strip())))
    except ValueError:
        return default


def read_prompt_file(file_path: str) -> str:
    """Lit un fichier .prompt : UTF-8 (avec ou sans BOM), sinon Latin-1.

    Les fichiers enregistrés par le Bloc-notes Windows commencent par un BOM
    qui masquait la première balise d'en-tête (« Titre: »).
    """
    if os.path.getsize(file_path) > MAX_FILE_BYTES:
        raise ValueError(f"fichier trop volumineux (> {MAX_FILE_BYTES // 1024} Ko)")
    with open(file_path, "rb") as f:
        data = f.read()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


@dataclass
class PromptLine:
    text: str
    color: Optional[str] = None   # None = hérite de la section ou blanc
    singer: Optional[str] = None  # prénom à afficher si balise sur la ligne
    is_chord: bool = False
    is_note: bool = False
    chord_positions: list = field(default_factory=list)  # [(col, "Am"), ...] pour les lignes d'accords


@dataclass
class Section:
    label: str
    color: Optional[str] = None
    singer: Optional[str] = None  # prénom à afficher sur la section
    lines: list[PromptLine] = field(default_factory=list)


DEFAULT_CHORD_COLOR = "#888888"

@dataclass
class Song:
    title: str
    file_path: str
    order: int
    notes: str = ""
    tags: dict[str, str] = field(default_factory=dict)       # {lower: hex}
    tag_names: dict[str, str] = field(default_factory=dict)  # {lower: original_case}
    sections: list[Section] = field(default_factory=list)
    font_lyrics:    int = DEFAULT_FONT_LYRICS
    font_chords:    int = DEFAULT_FONT_CHORDS
    font_section:   int = DEFAULT_FONT_SECTION
    chord_color:    str  = DEFAULT_CHORD_COLOR
    section_color:  str  = DEFAULT_SECTION_COLOR
    show_chords:    bool = True
    transpose:      int  = 0
    speed:          Optional[int] = None  # 1–10, None = vitesse globale (clé : Vitesse:)


# [Label]  ou  [Label]@Tag
_SECTION_RE = re.compile(r'^\[([^\]]+)\]\s*(?:@(\w+))?\s*$')
# @Tag en fin de ligne
_TRAILING_TAG_RE = re.compile(r'\s+@(\w+)\s*$')
# Définition en en-tête : @Tag: couleur
_DEF_RE = re.compile(r'^@(\w+)\s*:\s*(.+)')


def parse_prompt(file_path: str) -> Song:
    return parse_prompt_text(read_prompt_file(file_path), file_path)


def parse_prompt_text(text: str, file_path: str = "") -> Song:
    """Parse depuis un string (pour la prévisualisation en direct)."""
    if text.startswith('﻿'):
        text = text[1:]
    # Les tabulations casseraient l'alignement des accords en colonnes.
    lines = [l.rstrip('\r').expandtabs(TAB_WIDTH) for l in text.split('\n')]
    return _parse_lines(lines, file_path)


def _parse_lines(lines: list, file_path: str) -> Song:
    title = os.path.basename(file_path).rsplit('.', 1)[0] if file_path else "Sans titre"
    notes = ""
    tags: dict[str, str] = {}
    tag_names: dict[str, str] = {}  # {nom_lower: nom_original}
    sections: list[Section] = []
    font_lyrics   = DEFAULT_FONT_LYRICS
    font_chords   = DEFAULT_FONT_CHORDS
    font_section  = DEFAULT_FONT_SECTION
    chord_color   = DEFAULT_CHORD_COLOR
    section_color = DEFAULT_SECTION_COLOR
    show_chords   = True
    transpose     = 0
    speed         = None

    # ── En-tête ───────────────────────────────────────────────────────────────
    i = 0
    header_notes: list[str] = []
    while i < len(lines):
        line = lines[i]
        if _SECTION_RE.match(line.strip()):
            break
        stripped = line.strip()
        sl = stripped.lower()
        if stripped.startswith('('):
            header_notes.append(stripped)
            i += 1
            continue
        if sl.startswith("titre:"):
            title = stripped.split(":", 1)[1].strip()
        elif sl.startswith("notes:"):
            notes = stripped.split(":", 1)[1].strip()
        elif sl.startswith("tailleparoles:"):
            font_lyrics = _clamp_int(stripped.split(":", 1)[1], FONT_SIZE_MIN, FONT_SIZE_MAX, font_lyrics)
        elif sl.startswith("tailleaccords:"):
            font_chords = _clamp_int(stripped.split(":", 1)[1], FONT_SIZE_MIN, FONT_SIZE_MAX, font_chords)
        elif sl.startswith("taillesection:"):
            font_section = _clamp_int(stripped.split(":", 1)[1], FONT_SIZE_MIN, FONT_SIZE_MAX, font_section)
        elif sl.startswith("afficheraccords:"):
            val = stripped.split(":", 1)[1].strip().lower()
            show_chords = val not in ("non", "no", "false", "0")
        elif sl.startswith("transposition:"):
            transpose = _clamp_int(stripped.split(":", 1)[1], TRANSPOSE_MIN, TRANSPOSE_MAX, transpose)
        elif sl.startswith("vitesse:"):
            speed = _clamp_int(stripped.split(":", 1)[1], SPEED_MIN, SPEED_MAX, speed or 0) or None
        elif sl.startswith("couleursection:"):
            section_color = resolve_color(stripped.split(":", 1)[1], DEFAULT_SECTION_COLOR)
        elif sl.startswith("couleuraccords:"):
            chord_color = resolve_color(stripped.split(":", 1)[1], DEFAULT_CHORD_COLOR)
        elif m := _DEF_RE.match(stripped):
            original = m.group(1)
            tags[original.lower()] = resolve_color(m.group(2))
            tag_names[original.lower()] = original  # préserve la casse du prénom
        i += 1

    # ── Contenu ───────────────────────────────────────────────────────────────
    current: Optional[Section] = None

    def flush():
        nonlocal current
        if current is not None:
            sections.append(current)
            current = None

    while i < len(lines):
        line = lines[i]
        i += 1
        stripped = line.strip()

        # Marqueur de section → seul déclencheur de flush
        if m := _SECTION_RE.match(stripped):
            flush()
            tag_key    = m.group(2).lower() if m.group(2) else None
            tag_color  = tags.get(tag_key) if tag_key else None
            tag_singer = tag_names.get(tag_key) if tag_key else None
            current = Section(label=m.group(1), color=tag_color, singer=tag_singer)
            continue

        # Ligne vide avant la première section : on ignore
        if current is None:
            if stripped == "":
                continue
            current = Section(label="")

        # Ligne vide dans une section : on la conserve comme saut de ligne
        if stripped == "":
            current.lines.append(PromptLine(text=""))
            continue

        tm = _TRAILING_TAG_RE.search(line)
        if tm:
            tag_key    = tm.group(1).lower()
            line_color  = tags.get(tag_key)
            line_singer = tag_names.get(tag_key)
            text = line[:tm.start()].rstrip()
        else:
            line_color  = None
            line_singer = None
            text = line

        is_note = text.strip().startswith('(')
        is_chord = False if is_note else is_chord_line(text)
        current.lines.append(PromptLine(
            text=text,
            color=line_color,
            singer=line_singer,
            is_chord=is_chord,
            is_note=is_note,
            chord_positions=extract_chord_positions(text) if is_chord else [],
        ))

    flush()

    if header_notes and sections:
        for note in reversed(header_notes):
            sections[0].lines.insert(0, PromptLine(text=note, is_note=True))

    return Song(
        title=title,
        file_path=file_path,
        order=_extract_order(os.path.basename(file_path)) if file_path else 9999,
        notes=notes,
        tags=tags,
        tag_names=tag_names,
        sections=sections,
        font_lyrics=font_lyrics,
        font_chords=font_chords,
        font_section=font_section,
        chord_color=chord_color,
        section_color=section_color,
        show_chords=show_chords,
        transpose=transpose,
        speed=speed,
    )


# ─── Transposition ───────────────────────────────────────────────────────────

_NOTES_SHARP = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
_NOTES_FLAT  = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
_NOTE_INDEX: dict[str, int] = {n: i for i, n in enumerate(_NOTES_SHARP)}
_NOTE_INDEX.update({n: i for i, n in enumerate(_NOTES_FLAT) if n not in _NOTE_INDEX})


def _tp_root(root: str, semitones: int) -> str:
    idx = _NOTE_INDEX.get(root, -1)
    if idx < 0:
        return root
    new = (idx + semitones) % 12
    return (_NOTES_FLAT if len(root) > 1 and root[1] == 'b' else _NOTES_SHARP)[new]


def transpose_chord(chord: str, semitones: int) -> str:
    """Transpose un accord ('Am7', 'F#/C#'…) par `semitones` demi-tons."""
    if not semitones:
        return chord
    m = re.match(r'^([A-G][#b]?)([^/\*]*)(/[A-G][#b]?)?\*?$', chord)
    if not m:
        return chord
    root, qual, bass = m.group(1), m.group(2) or '', m.group(3) or ''
    star = '*' if chord.endswith('*') else ''
    new_bass = ('/' + _tp_root(bass[1:], semitones)) if bass else ''
    return _tp_root(root, semitones) + qual + new_bass + star


def _extract_order(filename: str) -> int:
    num = ""
    for ch in filename:
        if ch.isdigit():
            num += ch
        else:
            break
    return int(num) if num else 9999


def load_songs(directory: str) -> "list[Song]":
    songs = []
    for filename in sorted(os.listdir(directory)):
        if not filename.lower().endswith(".prompt"):
            continue
        path = os.path.join(directory, filename)
        if not os.path.isfile(path):
            continue
        try:
            songs.append(parse_prompt(path))
        except Exception as e:
            print(f"[PromptingLive] Erreur '{filename}': {e}", file=sys.stderr)
    songs.sort(key=lambda s: s.order)
    return songs
