"""Génération HTML du prompteur depuis un objet Song.

Le même HTML sert au prompteur desktop (QTextBrowser, sous-ensemble HTML 4 /
CSS 2 de Qt) et à l'iPad (navigateur). D'où les styles en ligne, que Qt
comprend, plutôt qu'une feuille de style à classes.
"""
import re

from parsers import Song, transpose_chord, is_safe_color

# Rapport avance/taille des polices monospace proposées (Courier New, Menlo,
# Monaco, PT Mono…). Sert à calculer la compensation d'espacement des accords.
MONO_ADVANCE_EM = 0.6

DEFAULT_FONT_FAMILY = "'Courier New',Courier,monospace"
LINE_HEIGHT_RATIO = 1.45

_NOTE_COLOR = "#8A8A8A"
_LYRIC_COLOR = "#FFFFFF"

# Une famille de police CSS ne contient que lettres, chiffres, espaces,
# tirets, virgules et apostrophes. Tout le reste pourrait sortir de l'attribut style.
_FONT_FAMILY_RE = re.compile(r"^[\w\s,'\-]+$")


def esc(text: str) -> str:
    """Échappe le texte pour l'insérer dans du HTML (contenu ou attribut)."""
    return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))


def _safe_color(value: "str | None", fallback: str) -> str:
    return value if value and is_safe_color(value) else fallback


def _safe_font_family(value: str) -> str:
    return value if value and _FONT_FAMILY_RE.match(value) else DEFAULT_FONT_FAMILY


def _rebuild_chord_text(positions: list, col_start: int, col_end: "int | None" = None) -> str:
    """Reconstruit une ligne d'accords pour la plage [col_start, col_end).

    col_end=None prend tous les accords à partir de col_start : c'est le cas de
    la dernière tranche, pour ne pas perdre les accords placés après la fin des paroles.
    """
    chunk = [(p - col_start, n) for p, n in positions
             if p >= col_start and (col_end is None or p < col_end)]
    if not chunk:
        return ""
    size = max(cp + len(name) for cp, name in chunk)
    buf = [' '] * size
    for cp, name in chunk:
        buf[cp:cp + len(name)] = name
    return ''.join(buf).rstrip()


def _wrap_splits(text: str, cols: int) -> list:
    """Découpe `text` en tranches de max `cols` caractères, en coupant sur les espaces."""
    slices, start = [], 0
    while start < len(text):
        end = start + cols
        if end >= len(text):
            slices.append((start, len(text)))
            break
        bp = end
        for i in range(end, start, -1):
            if text[i - 1] == ' ':
                bp = i
                break
        if bp == start:   # aucun espace → coupe dur
            bp = end
        slices.append((start, bp))
        start = bp
    return slices


def chord_slice_end(slices: list, i: int) -> "int | None":
    """Borne de fin des accords pour la tranche i (None pour la dernière)."""
    return None if i == len(slices) - 1 else slices[i][1]


def _chord_spacing_px(fs_chords: int, fs_lyrics: int) -> float:
    """Espacement à ajouter à chaque caractère d'accord.

    Les accords sont plus petits que les paroles : sans compensation, chaque
    caractère d'accord est plus étroit qu'une colonne de paroles et les accords
    suivants dérivent vers la gauche (≈ 12 px par caractère en 60/40 px).
    Avec cet espacement, un caractère d'accord occupe exactement une colonne.
    """
    return round(MONO_ADVANCE_EM * (fs_lyrics - fs_chords), 2)


def _chord_spans(text: str, chord_color: str, fs_chords: int, fs_lyrics: int) -> str:
    """Accords à fs_chords (compensés), espaces à fs_lyrics : une colonne = une colonne de paroles.

    Toute la compensation est portée par la dernière lettre de l'accord : les
    lettres restent serrées (« Bm » et non « B m ») et la largeur totale est la
    même. Les spans restent à plat pour que le découpage côté iPad (app.js) les
    coupe sans perdre leur style.
    """
    spacing = _chord_spacing_px(fs_chords, fs_lyrics)
    base = f'color:{chord_color};font-size:{fs_chords}px;font-weight:bold;'
    out = []
    for m in re.finditer(r' +|[^ ]+', text):
        token = m.group(0)
        if token[0] == ' ':
            out.append(f'<span style="font-size:{fs_lyrics}px;">{token}</span>')
            continue
        if not spacing:
            out.append(f'<span style="{base}">{esc(token)}</span>')
            continue
        head, tail = token[:-1], token[-1]
        if head:
            out.append(f'<span style="{base}">{esc(head)}</span>')
        out.append(f'<span style="{base}letter-spacing:{round(spacing * len(token), 2)}px;">{esc(tail)}</span>')
    return ''.join(out)


def _transpose_chord_text(positions: list, semitones: int) -> str:
    """Reconstruit une ligne d'accords en transposant les noms, en préservant les colonnes."""
    if not positions:
        return ""
    return _rebuild_chord_text([(col, transpose_chord(name, semitones)) for col, name in positions], 0)


class _HtmlBuilder:
    """Accumule les paragraphes en numérotant les blocs (data-block).

    Le numéro de bloc est l'index de paragraphe QTextDocument : c'est lui qui
    synchronise le défilement entre le Mac et l'iPad, indépendamment du zoom.
    """

    def __init__(self, p_style: str):
        self.parts: list = []
        self.block = 0
        self.p_style = p_style

    def para(self, inner: str, kind: str = "", extra_style: str = ""):
        type_attr = f' data-type="{kind}"' if kind else ""
        self.parts.append(
            f'<p style="{self.p_style}{extra_style}"{type_attr} data-block="{self.block}">{inner}</p>'
        )
        self.block += 1


def render_html(song: Song, zoom: float = 1.0, show_chords: "bool | None" = None,
                font_family: str = DEFAULT_FONT_FAMILY,
                chars_per_line: int = 0) -> str:
    fs_lyrics  = max(8, int(song.font_lyrics  * zoom))
    fs_chords  = max(8, int(song.font_chords  * zoom))
    fs_section = max(8, int(song.font_section * zoom))
    show = song.show_chords if show_chords is None else show_chords
    transpose = song.transpose
    chord_color = _safe_color(song.chord_color, "#888888")
    section_color = _safe_color(song.section_color, "#AAAAAA")

    lh = int(fs_lyrics * LINE_HEIGHT_RATIO)
    out = _HtmlBuilder(f'margin:0;line-height:{lh}px;font-size:{fs_lyrics}px;')

    def lyric(text: str, color: str):
        out.para(
            f'<span style="color:{color};font-size:{fs_lyrics}px;font-weight:bold;">{esc(text)}</span>',
            kind="lyric",
        )

    def chords(text: str):
        if text:
            out.para(_chord_spans(text, chord_color, fs_chords, fs_lyrics), kind="chord")

    if song.notes:
        out.parts.append(
            f'<p style="margin:0 0 {fs_section // 2}px 0;white-space:normal;" data-block="{out.block}">'
            f'<span style="color:{_NOTE_COLOR};font-style:italic;font-size:{fs_section}px;">'
            f'{esc(song.notes)}</span></p>'
        )
        out.block += 1

    for section in song.sections:
        section_tag_color = _safe_color(section.color, "") or None
        if section.label:
            singer_html = ""
            if section.singer:
                singer_html = (
                    f'<span style="color:{section_tag_color or section_color};font-size:{fs_section}px;'
                    f'font-weight:bold;"> ▸ {esc(section.singer)}</span>'
                )
            out.para(
                f'<span style="color:{section_color};font-size:{fs_section}px;'
                f'font-weight:bold;">[{esc(section.label)}]</span>{singer_html}',
                kind="section", extra_style="white-space:normal;",
            )

        lines = section.lines
        idx = 0
        while idx < len(lines):
            line = lines[idx]
            idx += 1

            if line.is_chord and not show:
                continue

            if not line.text.strip():
                out.para('<span>&nbsp;</span>')
                continue

            if line.is_note:
                out.para(
                    f'<span style="color:{_NOTE_COLOR};font-style:italic;font-size:{fs_lyrics}px;">'
                    f'{esc(line.text)}</span>'
                )
                continue

            if line.is_chord:
                positions = line.chord_positions
                if transpose:
                    positions = [(c, transpose_chord(n, transpose)) for c, n in positions]

                # Accords suivis d'une parole plus large que l'écran : on découpe
                # les deux aux mêmes colonnes pour garder chaque accord au-dessus
                # de sa syllabe.
                nxt = lines[idx] if idx < len(lines) else None
                if (chars_per_line > 0 and nxt is not None
                        and not nxt.is_chord and not nxt.is_note
                        and nxt.text.strip() and len(nxt.text) > chars_per_line):
                    color = _safe_color(nxt.color, "") or section_tag_color or _LYRIC_COLOR
                    slices = _wrap_splits(nxt.text, chars_per_line)
                    for i, (s_start, s_end) in enumerate(slices):
                        chords(_rebuild_chord_text(positions, s_start, chord_slice_end(slices, i)))
                        lyric(nxt.text[s_start:s_end], color)
                    idx += 1
                    continue

                chords(_rebuild_chord_text(positions, 0) if transpose else line.text)
                continue

            lyric(line.text, _safe_color(line.color, "") or section_tag_color or _LYRIC_COLOR)

    return (f'<div style="font-family:{_safe_font_family(font_family)};white-space:pre-wrap;">'
            + "".join(out.parts) + "</div>")
