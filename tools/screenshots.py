"""Régénère les captures d'écran du site (docs/screen-*.png et docs/screen-*.fr.png).

    .venv/bin/python tools/screenshots.py

Rendu hors écran (WA_DontShowOnScreen) : aucune fenêtre n'apparaît.
- réglages Qt isolés dans un .ini temporaire (les vrais réglages ne sont pas touchés)
- serveur web remplacé par un stub (aucun port ouvert, aucune annonce mDNS)
- écrans simulés : 1 écran principal + 2 écrans externes
- chansons du domaine public générées dans un dossier temporaire
"""
import os
import subprocess
import sys
import tempfile

if len(sys.argv) == 1:
    # Une passe par langue, chacune dans son propre processus (la langue est globale dans main.py).
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(here)
    for code in ("en", "fr"):
        subprocess.run([sys.executable, os.path.abspath(__file__), repo_root,
                        os.path.join(repo_root, "docs"), code], check=True)
    print("Captures écrites dans docs/")
    sys.exit(0)

repo, out, lang = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, repo)
os.chdir(repo)

from PyQt6.QtCore import QRect, QSettings, Qt, QTimer
from PyQt6.QtWidgets import QApplication

app = QApplication([])
tmp = tempfile.mkdtemp(prefix="pl-shots-")
songs_dir = os.path.join(tmp, "Setlist")
os.makedirs(songs_dir)


def chord_line(pairs):
    line = ""
    for col, name in pairs:
        line = line.ljust(col) + name
    return line


FR = lang == "fr"
V = "Couplet" if FR else "Verse"
R = "Refrain" if FR else "Chorus"

amazing = f"""Titre: Amazing Grace
Notes: {"Capo 2 — tempo libre" if FR else "Capo 2 — free tempo"}
TailleParoles: 40
TailleAccords: 28
TailleSection: 24
CouleurSection: jaune
CouleurAccords: orange
Vitesse: 3

@Alice: rouge
@Bob: cyan
@Clara: violet

[Intro]
({"Guitare seule — 4 mesures" if FR else "Acoustic guitar — 4 bars"})
{chord_line([(0, "G"), (6, "C"), (12, "G"), (18, "D")])}

[{V} 1]@Alice
{chord_line([(2, "G"), (8, "G7"), (19, "C"), (29, "G")])}
Amazing grace, how sweet the sound
{chord_line([(5, "G"), (25, "D")])}
That saved a wretch like me
{chord_line([(2, "G"), (11, "G7"), (21, "C"), (28, "G")])}
I once was lost, but now am found
{chord_line([(4, "G"), (15, "D"), (21, "G")])}
Was blind, but now I see

[{V} 2]
{chord_line([(2, "G"), (11, "G7"), (21, "C"), (30, "G")])}
'Twas grace that taught my heart to fear @Bob
{chord_line([(4, "G"), (21, "D")])}
And grace my fears relieved @Clara
{chord_line([(4, "G"), (12, "G7"), (25, "C"), (31, "G")])}
How precious did that grace appear @Bob
{chord_line([(4, "G"), (13, "D"), (20, "G")])}
The hour I first believed @Clara

[{V} 3]
{chord_line([(8, "G"), (17, "G7"), (25, "C"), (35, "G")])}
Through many dangers, toils and snares
{chord_line([(2, "G"), (17, "D")])}
I have already come
{chord_line([(6, "G"), (17, "G7"), (27, "C"), (37, "G")])}
'Tis grace hath brought me safe thus far
{chord_line([(4, "G"), (14, "D"), (22, "G")])}
And grace will lead me home
"""

saints = f"""Titre: When the Saints Go Marching In
TailleParoles: 40
TailleAccords: 28
CouleurAccords: orange
Vitesse: 5

[{V} 1]
{chord_line([(3, "C")])}
Oh when the saints go marching in
{chord_line([(22, "G7")])}
Oh when the saints go marching in
{chord_line([(3, "C"), (14, "C7"), (24, "F")])}
Oh Lord I want to be in that number
{chord_line([(5, "C"), (13, "G7"), (27, "C")])}
When the saints go marching in
"""

auld = f"""Titre: Auld Lang Syne
TailleParoles: 40
TailleAccords: 28
CouleurAccords: orange
Vitesse: 2

[{V} 1]
{chord_line([(0, "F"), (11, "C7"), (24, "F"), (29, "Bb")])}
Should auld acquaintance be forgot
{chord_line([(4, "F"), (16, "C7"), (24, "F")])}
And never brought to mind?

[{R}]
{chord_line([(4, "F"), (13, "C7"), (19, "F"), (24, "Bb")])}
For auld lang syne, my dear
{chord_line([(4, "F"), (13, "C7"), (19, "F")])}
For auld lang syne
"""

swing = f"""Titre: Swing Low, Sweet Chariot
TailleParoles: 40
TailleAccords: 28
CouleurAccords: orange
Vitesse: 3

[{R}]
{chord_line([(0, "G"), (10, "C"), (16, "G")])}
Swing low, sweet chariot
{chord_line([(0, "G"), (13, "D")])}
Coming for to carry me home
"""

def short(title, lyric, chords):
    return f"Titre: {title}\nTailleParoles: 40\nTailleAccords: 28\n\n[{V} 1]\n{chord_line(chords)}\n{lyric}\n"


extra = (("05_Oh! Susanna.prompt", short("Oh! Susanna", "Oh! Susanna, don't you cry for me", [(4, "F"), (24, "C7")])),
         ("06_Home on the Range.prompt", short("Home on the Range", "Oh, give me a home where the buffalo roam", [(9, "C"), (27, "F")])),
         ("07_Michael, Row the Boat Ashore.prompt", short("Michael, Row the Boat Ashore", "Michael, row the boat ashore", [(0, "C"), (18, "F")])))
for name, text in (("01_Amazing Grace.prompt", amazing), ("02_When the Saints Go Marching In.prompt", saints),
                   ("03_Auld Lang Syne.prompt", auld), ("04_Swing Low, Sweet Chariot.prompt", swing)) + extra:
    with open(os.path.join(songs_dir, name), "w", encoding="utf-8") as f:
        f.write(text)

import main  # noqa: E402

ini = os.path.join(tmp, "settings.ini")
st = QSettings(ini, QSettings.Format.IniFormat)
for k, v in {"lang": lang, "font_family": "Menlo", "scroll_speed": 3, "pedal_enabled": True,
             "pedal_speed": 3, "clock_enabled": True, "clock_size": 30, "last_dir": songs_dir,
             "migrated_from_prompt_live": True}.items():
    st.setValue(k, v)
st.sync()
main._settings = lambda: QSettings(ini, QSettings.Format.IniFormat)
main._prevent_sleep = lambda: None


class _StubServer:
    def start(self):
        return "http://192.168.1.20:8765"

    def mdns_url(self):
        return "http://promptinglive.local:8765"

    def poll_commands(self):
        return []

    def __getattr__(self, name):
        return lambda *a, **k: None


main.PromptWebServer = _StubServer


class _FakeScreen:
    def __init__(self, w, h):
        self._g = QRect(0, 0, w, h)

    def geometry(self):
        return self._g


_SCREENS = [_FakeScreen(1512, 982), _FakeScreen(1920, 1080), _FakeScreen(1920, 1080)]
_RealQApp = main.QApplication


class _Meta(type):
    def __getattr__(cls, name):
        return getattr(_RealQApp, name)


class _QAppProxy(metaclass=_Meta):
    @staticmethod
    def screens():
        return _SCREENS

    @staticmethod
    def primaryScreen():
        return _SCREENS[0]


main.QApplication = _QAppProxy
main.QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: songs_dir)
main._load_bundled_fonts()

sfx = ".fr" if FR else ""


def offscreen(w, width, height):
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    w.resize(width, height)
    w.show()


ctrl = main.ControlWindow()
offscreen(ctrl, 500, 720)
windows = [ctrl]


def shot_control():
    ctrl.dir_label.setText("~/Documents/Setlist")
    ctrl.song_list.setCurrentRow(0)
    ctrl.grab().save(os.path.join(out, f"screen-control{sfx}.png"))
    songs = main.load_songs(songs_dir)
    p = main.PrompterWindow(songs, start_index=0, font_family="'Menlo','Courier New',Courier,monospace",
                            scroll_speed=3)
    offscreen(p, 1440, 810)
    windows.append(p)
    QTimer.singleShot(900, lambda: shot_prompter(p))


def shot_prompter(p):
    p.grab().save(os.path.join(out, f"screen-prompter{sfx}.png"))
    from editor import EditorWindow
    e = EditorWindow(directory=songs_dir, font_family="Menlo")
    offscreen(e, 1400, 860)
    windows.append(e)
    QTimer.singleShot(900, lambda: shot_editor(e))


def crop_top(pix, keep=24):
    img = pix.toImage()
    bg = img.pixel(img.width() // 2, 2)
    y = 0
    while y < img.height() and all(img.pixel(x, y) == bg for x in range(0, img.width(), 5)):
        y += 1
    y = max(0, y - keep)
    return pix.copy(0, y, pix.width(), pix.height() - y)


def shot_editor(e):
    crop_top(e.grab()).save(os.path.join(out, f"screen-editor{sfx}.png"))
    for w in windows:
        w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
    app.quit()


QTimer.singleShot(900, shot_control)
app.exec()
print("done", lang, out)
os._exit(0)  # pas de dialogue « sauvegarder ? » de l'éditeur à la fermeture
