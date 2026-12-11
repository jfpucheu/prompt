"""Tests automatisés — parsers, renderer, web_server."""
import json
import sys
import threading
import time
import unittest
import urllib.request

sys.path.insert(0, ".")

from parsers import (
    Song, parse_prompt_text, transpose_chord, extract_chord_positions,
    is_chord_line, load_songs,
)
from renderer import render_html, _transpose_chord_text
import re as _re


def _visible_text(html: str) -> str:
    """Texte rendu, sans balises (un accord peut être réparti sur deux spans)."""
    return _re.sub(r"<[^>]+>", "", html)


# ─── Transposition ────────────────────────────────────────────────────────────

class TestTransposeChord(unittest.TestCase):

    def _t(self, chord, semi, expected):
        result = transpose_chord(chord, semi)
        self.assertEqual(result, expected, f"transpose_chord({chord!r}, {semi}) = {result!r}, attendu {expected!r}")

    # Accords de base
    def test_c_up2(self):       self._t("C",       +2,  "D")
    def test_g_up5(self):       self._t("G",       +5,  "C")
    def test_a_up2(self):       self._t("A",       +2,  "B")
    def test_e_down1(self):     self._t("E",       -1,  "D#")
    def test_b_up1(self):       self._t("B",       +1,  "C")

    # Dièses / bémols
    def test_csharp_up1(self):  self._t("C#",      +1,  "D")
    def test_bb_down1(self):    self._t("Bb",      -1,  "A")
    def test_db_up2(self):      self._t("Db",      +2,  "Eb")
    def test_gb_down2(self):    self._t("Gb",      -2,  "E")

    # Qualités préservées
    def test_am7_up2(self):     self._t("Am7",     +2,  "Bm7")
    def test_csharp_maj7(self): self._t("C#maj7",  +1,  "Dmaj7")
    def test_gbm_down2(self):   self._t("Gbm",     -2,  "Em")
    def test_dsus4_up1(self):   self._t("Dsus4",   +1,  "D#sus4")
    def test_aaug_up3(self):    self._t("Aaug",    +3,  "Caug")

    # Basse
    def test_f_over_c(self):    self._t("F/C",     +2,  "G/D")
    def test_g_over_b(self):    self._t("G/B",     +2,  "A/C#")
    def test_d7_over_fsharp(self): self._t("D7/F#", +1, "D#7/G")

    # Étoile (marqueur de découpe)
    def test_star(self):        self._t("Am*",     +2,  "Bm*")

    # Zéro → identité
    def test_zero(self):        self._t("G",        0,  "G")
    def test_zero_complex(self):self._t("Cmaj7/E",  0,  "Cmaj7/E")

    # Octave complète → identité
    def test_octave(self):      self._t("F#m7",   +12, "F#m7")
    def test_octave_neg(self):  self._t("Bb",     -12, "Bb")

    # Tokens non-accords → inchangés
    def test_non_chord(self):   self._t("lorem",   +2, "lorem")
    def test_empty(self):       self._t("",         2, "")

    # Dièse mineur avec bémol → préférence bémol conservée
    def test_dsharp_up1(self):  self._t("D#",      +1,  "E")


class TestTransposeChordText(unittest.TestCase):

    def test_basic_line(self):
        positions = extract_chord_positions("Am  C  G")
        result = _transpose_chord_text(positions, +2)
        self.assertIn("Bm", result)
        self.assertIn("D",  result)
        self.assertIn("A",  result)

    def test_alignment_preserved(self):
        """La colonne de départ de chaque accord ne doit pas diminuer."""
        original = "C     G     Am    F"
        positions = extract_chord_positions(original)
        transposed = _transpose_chord_text(positions, +2)
        tp_positions = extract_chord_positions(transposed)
        orig_cols = [c for c, _ in positions]
        tp_cols   = [c for c, _ in tp_positions]
        # Chaque accord doit commencer à la même colonne ou après
        for oc, tc in zip(orig_cols, tp_cols):
            self.assertEqual(oc, tc, f"col {oc} → {tc} : désalignement")

    def test_zero_identity(self):
        line = "Am7  D7  G  Cmaj7"
        positions = extract_chord_positions(line)
        self.assertEqual(_transpose_chord_text(positions, 0), line)


# ─── Parsing Transposition ────────────────────────────────────────────────────

class TestParserTranspose(unittest.TestCase):

    def _parse(self, text):
        return parse_prompt_text(text, "")

    def test_default_zero(self):
        song = self._parse("Titre: Test\n\n[Intro]\nC G Am F\n")
        self.assertEqual(song.transpose, 0)

    def test_positive(self):
        song = self._parse("Titre: Test\nTransposition: 3\n\n[Intro]\nC\n")
        self.assertEqual(song.transpose, 3)

    def test_negative(self):
        song = self._parse("Titre: Test\nTransposition: -2\n\n[Intro]\nC\n")
        self.assertEqual(song.transpose, -2)

    def test_invalid_ignored(self):
        song = self._parse("Titre: Test\nTransposition: abc\n\n[Intro]\nC\n")
        self.assertEqual(song.transpose, 0)

    def test_case_insensitive(self):
        song = self._parse("Titre: Test\ntransposition: 5\n\n[Intro]\nC\n")
        self.assertEqual(song.transpose, 5)


# ─── Parsing général ──────────────────────────────────────────────────────────

class TestParser(unittest.TestCase):

    def _parse(self, text):
        return parse_prompt_text(text, "")

    def test_title(self):
        song = self._parse("Titre: Ma chanson\n\n[Intro]\n")
        self.assertEqual(song.title, "Ma chanson")

    def test_chord_line_detected(self):
        song = self._parse("Titre: T\n\n[Verse]\nAm C G\nParoles ici\n")
        self.assertTrue(song.sections[0].lines[0].is_chord)
        self.assertFalse(song.sections[0].lines[1].is_chord)

    def test_chord_positions(self):
        song = self._parse("Titre: T\n\n[Verse]\nAm   C   G\n")
        line = song.sections[0].lines[0]
        self.assertEqual(len(line.chord_positions), 3)
        names = [n for _, n in line.chord_positions]
        self.assertEqual(names, ["Am", "C", "G"])

    def test_note_line(self):
        song = self._parse("Titre: T\n\n[Verse]\n(note de bas de page)\n")
        self.assertTrue(song.sections[0].lines[0].is_note)

    def test_section_singer(self):
        song = self._parse("@Alice: #ff0000\n\n[Verse]@Alice\n")
        self.assertEqual(song.sections[0].singer, "Alice")

    def test_show_chords_false(self):
        song = self._parse("Titre: T\nAfficherAccords: non\n\n[Verse]\nC\n")
        self.assertFalse(song.show_chords)

    def test_tags_parsed(self):
        song = self._parse("@Marie: rouge\n@Pierre: #0055FF\n\n[Verse]\n")
        self.assertIn("marie", song.tags)
        self.assertIn("pierre", song.tags)
        self.assertEqual(song.tags["pierre"], "#0055FF")

    def test_trailing_tag_on_lyric(self):
        song = self._parse("@Bob: bleu\n\n[Verse]\nParoles @Bob\n")
        line = song.sections[0].lines[0]
        self.assertEqual(line.singer, "Bob")

    def test_font_sizes(self):
        song = self._parse("TailleParoles: 32\nTailleAccords: 20\nTailleSection: 14\n\n[Verse]\n")
        self.assertEqual(song.font_lyrics,  32)
        self.assertEqual(song.font_chords,  20)
        self.assertEqual(song.font_section, 14)

    def test_is_chord_line(self):
        self.assertTrue(is_chord_line("Am C G F"))
        self.assertTrue(is_chord_line("Cmaj7/E D7/F# G"))
        self.assertFalse(is_chord_line(""))
        self.assertFalse(is_chord_line("Hello world"))
        self.assertFalse(is_chord_line("Am et C"))

    def test_load_songs_from_dir(self):
        songs = load_songs("test")
        self.assertGreater(len(songs), 0)
        for s in songs:
            self.assertIsInstance(s, Song)
            self.assertTrue(s.title)


# ─── Rendu HTML ───────────────────────────────────────────────────────────────

class TestRenderer(unittest.TestCase):

    def _song(self, text, transpose=0):
        s = parse_prompt_text(text, "")
        s.transpose = transpose
        return s

    def test_html_contains_title_section(self):
        song = self._song("Titre: T\n\n[Intro]\nC G\nParoles\n")
        html = render_html(song)
        self.assertIn("[Intro]", html)
        self.assertIn("Paroles", html)

    def test_chord_color_applied(self):
        song = self._song("CouleurAccords: #FF0000\n\n[V]\nC G\n")
        html = render_html(song)
        self.assertIn("#FF0000", html)

    def test_transpose_changes_chords(self):
        song = self._song("Titre: T\n\n[V]\nAm  C  G\n", transpose=2)
        text = _visible_text(render_html(song))
        self.assertIn("Bm",  text)
        self.assertIn("D",   text)
        self.assertIn("A",   text)
        self.assertNotIn("Am", text)

    def test_transpose_zero_keeps_original(self):
        song = self._song("Titre: T\n\n[V]\nAm  C  G\n", transpose=0)
        text = _visible_text(render_html(song))
        self.assertIn("Am", text)
        self.assertIn("C", text)

    def test_show_chords_false_hides_chords(self):
        song = self._song("AfficherAccords: non\n\n[V]\nC G\nParoles\n")
        html = render_html(song)
        # Les accords ne doivent pas apparaître en tant que contenu visible
        self.assertNotIn("data-type=\"chord\"", html)

    def test_zoom(self):
        song = self._song("TailleParoles: 30\n\n[V]\nParoles\n")
        html2x = render_html(song, zoom=2.0)
        self.assertIn("60px", html2x)

    def test_note_line_rendered(self):
        song = self._song("Titre: T\n\n[V]\n(une note)\n")
        html = render_html(song)
        self.assertIn("une note", html)
        self.assertIn("font-style:italic", html)

    def test_section_color(self):
        song = self._song("CouleurSection: #AABB00\n\n[Refrain]\n")
        html = render_html(song)
        self.assertIn("#AABB00", html)

    def test_song_notes_rendered(self):
        song = self._song("Notes: tempo 120bpm\n\n[V]\n")
        html = render_html(song)
        self.assertIn("tempo 120bpm", html)

    def test_transpose_with_bass(self):
        song = self._song("Titre: T\n\n[V]\nG/B   D/F#\n", transpose=2)
        text = _visible_text(render_html(song))
        self.assertIn("A/C#", text)
        self.assertIn("E/G#", text)

    def test_transpose_full_song(self):
        """Transposition sur un vrai fichier .prompt."""
        songs = load_songs("test")
        self.assertTrue(songs)
        song = songs[0]
        song.transpose = 1
        html = render_html(song)
        self.assertIsInstance(html, str)
        self.assertGreater(len(html), 100)


# ─── Web server ───────────────────────────────────────────────────────────────

class TestWebServer(unittest.TestCase):

    def setUp(self):
        from web_server import PromptWebServer
        self.server = PromptWebServer(port=18765)
        self.url = self.server.start()
        time.sleep(0.1)

    def tearDown(self):
        self.server.stop()

    def test_index_returns_html(self):
        with urllib.request.urlopen(self.url + "/") as r:
            body = r.read().decode()
        self.assertIn("<!DOCTYPE html>", body)
        self.assertIn("PromptingLive", body)

    def test_manifest_served(self):
        with urllib.request.urlopen(self.url + "/manifest.json") as r:
            data = json.loads(r.read())
        self.assertEqual(data["name"], "PromptingLive")

    def test_404(self):
        import urllib.error
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.url + "/nonexistent")
        self.assertEqual(ctx.exception.code, 404)

    def test_post_cmd_queued(self):
        payload = json.dumps({"cmd": "next"}).encode()
        req = urllib.request.Request(
            self.url + "/cmd",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            self.assertEqual(r.status, 204)
        cmds = self.server.poll_commands()
        self.assertEqual(len(cmds), 1)
        self.assertEqual(cmds[0]["cmd"], "next")

    def test_poll_commands_clears_queue(self):
        for cmd in ("prev", "next", "autoscroll"):
            payload = json.dumps({"cmd": cmd}).encode()
            req = urllib.request.Request(
                self.url + "/cmd", data=payload,
                headers={"Content-Type": "application/json"}, method="POST",
            )
            urllib.request.urlopen(req).close()
        first  = self.server.poll_commands()
        second = self.server.poll_commands()
        self.assertEqual(len(first), 3)
        self.assertEqual(len(second), 0)

    def _wait_client_registered(self, timeout=3.0):
        """Attend qu'au moins un client SSE soit enregistré dans _clients."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.server._lock:
                if self.server._clients:
                    return True
            time.sleep(0.01)
        return False

    def _sse_listen(self, push_fn):
        """Connecte un client SSE via socket brute, attend l'enregistrement
        côté serveur, exécute push_fn, retourne la liste des messages reçus."""
        import socket as _socket
        received = []

        def _listen():
            try:
                sock = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
                sock.settimeout(6)
                sock.connect(("127.0.0.1", 18765))
                sock.sendall(
                    b"GET /events HTTP/1.1\r\n"
                    b"Host: localhost\r\n"
                    b"Connection: keep-alive\r\n\r\n"
                )
                # Lire les headers HTTP
                buf = b""
                while b"\r\n\r\n" not in buf:
                    buf += sock.recv(4096)
                buf = buf[buf.find(b"\r\n\r\n") + 4:]
                # Lire les lignes SSE
                while True:
                    if b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        line = line.strip()
                        if line.startswith(b"data:"):
                            received.append(json.loads(line[5:].decode()))
                            return
                    else:
                        chunk = sock.recv(4096)
                        if not chunk:
                            return
                        buf += chunk
            except Exception:
                pass

        t = threading.Thread(target=_listen, daemon=True)
        t.start()
        self.assertTrue(self._wait_client_registered(), "client SSE non enregistré")
        time.sleep(0.05)
        push_fn()
        t.join(timeout=6)
        return received

    def test_push_song_broadcast(self):
        """Un client SSE reçoit le contenu poussé."""
        received = self._sse_listen(lambda: self.server.push_song("<p>test</p>"))
        self.assertTrue(any(d.get("type") == "song" for d in received))

    def test_push_setlist(self):
        received = self._sse_listen(lambda: self.server.push_setlist(["Song A", "Song B"]))
        self.assertTrue(any(d.get("type") == "setlist" for d in received))

    def test_push_autoscroll(self):
        received = self._sse_listen(lambda: self.server.push_autoscroll(True))
        match = [d for d in received if d.get("type") == "autoscroll"]
        self.assertTrue(match)
        self.assertTrue(match[0]["active"])

    def test_new_client_gets_initial_song(self):
        """Un client qui se connecte après push_song reçoit l'état initial."""
        self.server.push_song("<p>hello</p>")
        time.sleep(0.1)
        received = []
        def _listen():
            try:
                req = urllib.request.urlopen(self.url + "/events", timeout=3)
                for line in req:
                    line = line.decode().strip()
                    if line.startswith("data:"):
                        received.append(json.loads(line[5:]))
                        break
            except Exception:
                pass

        t = threading.Thread(target=_listen, daemon=True)
        t.start()
        t.join(timeout=4)
        self.assertTrue(any(d.get("type") == "song" for d in received))

    def test_push_navigate_broadcast(self):
        """push_navigate diffuse l'index et les titres."""
        self.server.set_titles(["A", "B", "C"])
        received = self._sse_listen(lambda: self.server.push_navigate(1))
        match = [d for d in received if d.get("type") == "navigate"]
        self.assertTrue(match)
        self.assertEqual(match[0]["index"], 1)
        self.assertEqual(match[0]["titles"], ["A", "B", "C"])

    def test_setlist_endpoint(self):
        """GET /setlist retourne les titres et l'index courant."""
        self.server.set_titles(["Song A", "Song B"])
        self.server._current_index = 0
        with urllib.request.urlopen(self.url + "/setlist") as r:
            data = json.loads(r.read())
        self.assertEqual(data["titles"], ["Song A", "Song B"])
        self.assertEqual(data["current"], 0)

    def test_initial_state_includes_navigate(self):
        """Un nouveau client reçoit song + navigate quand l'index est connu."""
        import socket as _socket
        self.server.set_titles(["A", "B"])
        self.server.push_song("<p>hi</p>")
        self.server._current_index = 1
        time.sleep(0.1)
        msgs = []
        try:
            sock = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
            sock.settimeout(4)
            sock.connect(("127.0.0.1", 18765))
            sock.sendall(
                b"GET /events HTTP/1.1\r\nHost: localhost\r\n"
                b"Connection: keep-alive\r\n\r\n"
            )
            buf = b""
            while b"\r\n\r\n" not in buf:
                buf += sock.recv(4096)
            buf = buf[buf.find(b"\r\n\r\n") + 4:]
            while len(msgs) < 2:
                if b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if line.startswith(b"data:"):
                        msgs.append(json.loads(line[5:].decode()))
                else:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
            sock.close()
        except Exception:
            pass
        types = {m["type"] for m in msgs}
        self.assertIn("song", types)
        self.assertIn("navigate", types)
        nav = next(m for m in msgs if m["type"] == "navigate")
        self.assertEqual(nav["index"], 1)


# ─── Robustesse du parseur ────────────────────────────────────────────────────

class TestParserHardening(unittest.TestCase):

    def test_font_sizes_clamped(self):
        s = parse_prompt_text("TailleParoles: 999999\nTailleAccords: -4\n\n[V]\nx\n")
        self.assertEqual(s.font_lyrics, 300)
        self.assertEqual(s.font_chords, 8)

    def test_transpose_clamped(self):
        s = parse_prompt_text("Transposition: 5000\n\n[V]\nC\n")
        self.assertEqual(s.transpose, 24)

    def test_invalid_color_falls_back(self):
        s = parse_prompt_text('CouleurAccords: red;background:url(x)\nCouleurSection: #12345\n\n[V]\n')
        self.assertEqual(s.chord_color, "#888888")
        self.assertEqual(s.section_color, "#AAAAAA")

    def test_valid_hex_lengths(self):
        from parsers import resolve_color
        for v in ("#abc", "#abcd", "#aabbcc", "#aabbccdd", "abc"):
            self.assertTrue(resolve_color(v, "").startswith("#"), v)
        self.assertEqual(resolve_color("#abcde", "X"), "X")

    def test_bom_and_latin1_files(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            p1 = os.path.join(d, "01_bom.prompt")
            with open(p1, "wb") as f:
                f.write("﻿Titre: Avec BOM\n\n[V]\nla\n".encode("utf-8"))
            p2 = os.path.join(d, "02_latin.prompt")
            with open(p2, "wb") as f:
                f.write("Titre: Été\n\n[V]\nça\n".encode("latin-1"))
            songs = load_songs(d)
        self.assertEqual([s.title for s in songs], ["Avec BOM", "Été"])

    def test_oversized_file_skipped(self):
        import tempfile, os
        from parsers import MAX_FILE_BYTES
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "01_big.prompt"), "wb") as f:
                f.write(b"x" * (MAX_FILE_BYTES + 1))
            with open(os.path.join(d, "02_ok.prompt"), "w") as f:
                f.write("Titre: OK\n\n[V]\nla\n")
            songs = load_songs(d)
        self.assertEqual([s.title for s in songs], ["OK"])

    def test_tabs_expanded_in_chord_lines(self):
        s = parse_prompt_text("[V]\nAm\tG\n")
        line = s.sections[0].lines[0]
        self.assertTrue(line.is_chord)
        self.assertEqual(line.chord_positions, [(0, "Am"), (4, "G")])


class TestSongSpeed(unittest.TestCase):

    def test_speed_parsed_and_clamped(self):
        self.assertEqual(parse_prompt_text("Vitesse: 4\n\n[V]\nla\n").speed, 4)
        self.assertEqual(parse_prompt_text("Vitesse: 99\n\n[V]\nla\n").speed, 10)
        self.assertIsNone(parse_prompt_text("Vitesse: vite\n\n[V]\nla\n").speed)
        self.assertIsNone(parse_prompt_text("[V]\nla\n").speed)


# ─── Rendu : alignement, échappement, découpage ───────────────────────────────

class TestRendererCore(unittest.TestCase):

    def test_chord_letter_spacing_compensates_size(self):
        s = parse_prompt_text("TailleParoles: 60\nTailleAccords: 40\n\n[V]\nD   A\nla la\n")
        html = render_html(s)
        self.assertIn("letter-spacing:12.0px", html)   # « D » et « A » : 1 lettre × 12 px

    def test_chord_letters_stay_tight(self):
        """La compensation est sur la dernière lettre : « Bm7 » n'est pas espacé lettre à lettre."""
        s = parse_prompt_text("TailleParoles: 60\nTailleAccords: 40\n\n[V]\nBm7\n")
        html = render_html(s)
        self.assertIn(">Bm<", html)
        self.assertIn("letter-spacing:36.0px;\">7<", html)

    def test_no_letter_spacing_when_same_size(self):
        s = parse_prompt_text("TailleParoles: 30\nTailleAccords: 30\n\n[V]\nD   A\n")
        self.assertNotIn("letter-spacing", render_html(s))

    def test_wrapped_line_keeps_trailing_chords(self):
        """Un accord placé après la fin des paroles ne doit pas disparaître au découpage."""
        text = "[V]\nC                        G                    F\nun deux trois quatre cinq six sept\n"
        s = parse_prompt_text(text)
        html = render_html(s, chars_per_line=20)
        for chord in (">C<", ">G<", ">F<"):
            self.assertIn(chord, html)

    def test_html_escaped(self):
        s = parse_prompt_text('Titre: x\nNotes: <img src=x onerror=alert(1)>\n\n[<b>"V"</b>]\n<script>alert(1)</script>\n')
        html = render_html(s)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<img", html)
        self.assertNotIn('"V"', html)
        self.assertIn("&lt;script&gt;", html)

    def test_unsafe_font_family_replaced(self):
        s = parse_prompt_text("[V]\nla\n")
        html = render_html(s, font_family='x;}" onmouseover="alert(1)')
        self.assertNotIn("onmouseover", html)

    def test_unsafe_tag_color_ignored(self):
        s = parse_prompt_text("[V]\nla\n")
        s.sections[0].lines[0].color = "red;background:url(http://x)"
        html = render_html(s)
        self.assertNotIn("url(", html)


try:
    from PyQt6.QtWidgets import QApplication as _QApp
    _HAS_QT = True
except ImportError:
    _HAS_QT = False


@unittest.skipUnless(_HAS_QT, "PyQt6 non installé")
class TestQtAlignment(unittest.TestCase):
    """Mesure réelle dans QTextDocument : chaque accord reste au-dessus de sa colonne."""

    @classmethod
    def setUpClass(cls):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = _QApp.instance() or _QApp([])

    def test_chords_aligned_with_lyrics(self):
        from PyQt6.QtGui import QTextDocument
        src = ("TailleParoles: 60\nTailleAccords: 40\n\n[V]\n"
               "D           A                Bm7/F#  G\n"
               "  See the stone set in your eyes and more words\n")
        html = render_html(parse_prompt_text(src), font_family="'Courier New',monospace")
        doc = QTextDocument()
        doc.setHtml(html)
        doc.setTextWidth(6000)
        doc.documentLayout()
        chord_b, lyric_b = doc.findBlockByNumber(1), doc.findBlockByNumber(2)

        def x(block, col):
            return block.layout().lineForTextPosition(col).cursorToX(col)[0]

        text = chord_b.text()
        cols = [i for i, c in enumerate(text) if c != " " and (i == 0 or text[i - 1] == " ")]
        self.assertEqual(len(cols), 4)
        for col in cols:
            self.assertLess(abs(x(chord_b, col) - x(lyric_b, col)), 1.0, f"colonne {col}")


@unittest.skipUnless(_HAS_QT, "PyQt6 non installé")
class TestEditorHelpers(unittest.TestCase):

    def test_valid_filename(self):
        from editor import _valid_filename
        self.assertTrue(_valid_filename("03_Ma chanson.prompt"))
        for bad in ("../x.prompt", "a/b.prompt", "..\\x", ".cache", "x\x00y"):
            self.assertFalse(_valid_filename(bad), bad)

    def test_valid_tag_name(self):
        from editor import _valid_tag_name
        self.assertTrue(_valid_tag_name("Jean_Paul"))
        self.assertFalse(_valid_tag_name("Jean Paul"))

    def test_atomic_write(self):
        import tempfile, os
        from editor import _atomic_write
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.prompt")
            _atomic_write(p, "un")
            _atomic_write(p, "deux")
            with open(p, encoding="utf-8") as f:
                self.assertEqual(f.read(), "deux")
            self.assertEqual(os.listdir(d), ["a.prompt"])


# ─── Sécurité du serveur web ──────────────────────────────────────────────────

class TestWebSecurityHelpers(unittest.TestCase):

    def test_validate_command(self):
        from web_server import validate_command as v
        self.assertEqual(v({"cmd": "next", "extra": 1}), {"cmd": "next"})
        self.assertEqual(v({"cmd": "goto", "index": 3}), {"cmd": "goto", "index": 3})
        self.assertEqual(v({"cmd": "scroll", "d": "up"}), {"cmd": "scroll", "d": "up"})
        for bad in ([], "next", None, {"cmd": "goto", "index": "x"}, {"cmd": "goto", "index": True},
                    {"cmd": "goto", "index": -1}, {"cmd": "goto"}, {"cmd": "scroll", "d": "left"},
                    {"cmd": "rm -rf"}, {"cmd": "scroll_block", "index": 10 ** 12}):
            self.assertIsNone(v(bad), bad)

    def test_host_is_allowed(self):
        from web_server import host_is_allowed as h
        names = {"localhost", "promptinglive.local", "prompt-live.local"}
        for ok in ("192.168.1.5:8765", "127.0.0.1", "[::1]:8765", "localhost:8765",
                   "promptinglive.local:8765", "PROMPTINGLIVE.LOCAL", "prompt-live.local:8765", None):
            self.assertTrue(h(ok, names), ok)
        for bad in ("evil.example.com:8765", "attacker.test", "192.168.1.5.nip.io:8765"):
            self.assertFalse(h(bad, names), bad)

    def test_same_origin(self):
        from web_server import same_origin
        self.assertTrue(same_origin("http://192.168.1.5:8765", "192.168.1.5:8765"))
        self.assertFalse(same_origin("http://evil.test", "192.168.1.5:8765"))
        self.assertFalse(same_origin("null", "192.168.1.5:8765"))


class TestWebServerSecurity(unittest.TestCase):

    PORT = 18766

    def setUp(self):
        from web_server import PromptWebServer
        self.server = PromptWebServer(port=self.PORT)
        self.server.start()

    def tearDown(self):
        self.server.stop()

    def _request(self, method, path, body=None, headers=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.PORT, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            r = conn.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            conn.close()

    def _post_cmd(self, payload, headers=None):
        h = {"Content-Type": "application/json"}
        h.update(headers or {})
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return self._request("POST", "/cmd", body, h)[0]

    def test_valid_cmd_accepted(self):
        self.assertEqual(self._post_cmd({"cmd": "next"}), 204)
        self.assertEqual(self.server.poll_commands(), [{"cmd": "next"}])

    def test_same_origin_cmd_accepted(self):
        status = self._post_cmd({"cmd": "prev"}, {"Origin": f"http://127.0.0.1:{self.PORT}",
                                                  "Host": f"127.0.0.1:{self.PORT}"})
        self.assertEqual(status, 204)

    def test_cross_origin_cmd_rejected(self):
        self.assertEqual(self._post_cmd({"cmd": "next"}, {"Origin": "http://evil.test"}), 403)
        self.assertEqual(self.server.poll_commands(), [])

    def test_cross_site_fetch_metadata_rejected(self):
        self.assertEqual(self._post_cmd({"cmd": "next"}, {"Sec-Fetch-Site": "cross-site"}), 403)

    def test_form_content_type_rejected(self):
        """Un formulaire HTML d'un autre site envoie text/plain : refusé."""
        status = self._request("POST", "/cmd", b'{"cmd":"next"}', {"Content-Type": "text/plain"})[0]
        self.assertEqual(status, 403)
        self.assertEqual(self.server.poll_commands(), [])

    def test_invalid_commands_rejected(self):
        for bad in (b"not json", b"[1,2]", b'{"cmd":"goto","index":"x"}', b"[" * 3000):
            self.assertEqual(self._post_cmd(bad), 400 if len(bad) <= 4096 else 413, bad[:20])
        self.assertEqual(self.server.poll_commands(), [])

    def test_oversized_body_rejected(self):
        self.assertEqual(self._post_cmd(b"{" + b" " * 10000 + b"}"), 413)

    def test_dns_rebinding_host_rejected(self):
        status = self._request("GET", "/events", headers={"Host": "evil.example.com"})[0]
        self.assertEqual(status, 421)

    def test_security_headers_and_csp(self):
        status, headers, body = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("script-src 'self'", headers.get("Content-Security-Policy", ""))
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertNotIn("Python", headers.get("Server", ""))
        self.assertNotIn(b"onclick=", body)

    def test_assets_served(self):
        for path, mime in (("/app.js", "text/javascript"), ("/app.css", "text/css")):
            status, headers, body = self._request("GET", path)
            self.assertEqual(status, 200)
            self.assertTrue(headers["Content-Type"].startswith(mime))
            self.assertGreater(len(body), 100)

    def test_query_string_on_index(self):
        self.assertEqual(self._request("GET", "/?v=2")[0], 200)

    def test_command_queue_bounded(self):
        from web_server import MAX_PENDING_COMMANDS
        for _ in range(MAX_PENDING_COMMANDS + 10):
            self.server._commands.append({"cmd": "next"})
        self.assertEqual(len(self.server.poll_commands()), MAX_PENDING_COMMANDS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
