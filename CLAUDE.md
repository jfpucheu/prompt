# Promt — Prompteur musical

Application Mac PyQt6 pour afficher paroles et accords en live sur scène.
Diffuse également en temps réel sur iPad/navigateur via un serveur SSE local.

## Lancer l'application

```bash
cd /Users/jeff/Developpement/promptinglive
./run.sh                       # ou .venv/bin/python main.py
QT_QPA_PLATFORM=offscreen .venv/bin/python test_suite.py   # tests (Qt hors écran)
.venv/bin/python tools/screenshots.py                       # régénère les captures du site (docs/screen-*.png, EN + FR)
```

Python ≥ 3.10 (venv en 3.12, comme la CI). Le code reste compatible 3.9 à l'exécution
(annotations `X | None` entre guillemets), mais les versions corrigées de zeroconf exigent 3.10.

Licence : GPL-3.0 (comme PyQt6, embarqué dans les binaires). Ne pas réintroduire de clause
« pas de revente » : elle n'est pas open source et contredit la GPL de PyQt6.

Site (`docs/`, GitHub Pages sur https://promptinglive.com) : toute fonction ajoutée ou modifiée
doit être répercutée dans `docs/index.html` ET `docs/index.fr.html`, le README et FORMAT.md.

## Architecture

| Fichier | Rôle |
|---------|------|
| `main.py` | Fenêtre de contrôle (`ControlWindow`), fenêtre prompteur (`PrompterWindow`), flash d'écran, filtre pédale (`_PedalFilter`) |
| `editor.py` | Éditeur WYSIWYG des fichiers `.prompt` |
| `renderer.py` | Génération HTML depuis un objet `Song` — utilisé par le prompteur desktop ET l'iPad |
| `parsers.py` | Parsing des fichiers `.prompt` → objets `Song`, `Section`, `PromptLine` |
| `web_server.py` | Serveur HTTP + SSE (port 8765) pour la diffusion iPad — sécurité : voir plus bas |
| `web/` | Client iPad : `index.html`, `app.css`, `app.js` (aucun script en ligne, CSP stricte) |
| `theme.py` | Feuille de style Qt sombre commune à la fenêtre de contrôle et à l'éditeur |
| `assets/` | Icônes SVG du thème (flèches de listes et compteurs) |

## Flux de données

```
fichiers .prompt
    → parsers.load_songs()       → list[Song]
    → renderer.render_html()     → HTML string
    → PrompterView.setHtml()     → affichage desktop
    → web_server.push_song()     → SSE → iPad/navigateur
```

## Classes principales

### `Song` (parsers.py)
Objet central passé partout.
- `font_lyrics`, `font_chords`, `font_section` : tailles en px
- `chord_color`, `section_color` : couleurs hex
- `show_chords` : bool
- `tags` : `{lower: hex}`, `tag_names` : `{lower: original_case}`
- `sections` : list[Section]

### `Section` / `PromptLine` (parsers.py)
- `Section.singer` : prénom affiché après `▸` sur la section
- `PromptLine.is_chord` : détecté automatiquement par `is_chord_line()`
- `PromptLine.color` / `PromptLine.singer` : issu des balises `@Tag` en fin de ligne

### `EditorWindow` (editor.py)
- `_BD(QTextBlockUserData)` : métadonnées par bloc — `tag`, `is_section`, `is_chord`
- `_ins()` : insère un bloc avec format fixe (`FixedHeight = lyrics_size * 1.45`)
- `_render_section_block()` : réécrit texte + format d'un bloc section (via `insertText`)
- `_reformat_section_block()` : met à jour couleurs/taille d'un bloc section (via `mergeCharFormat` — visuellement fiable)
- **IMPORTANT** : `mergeCharFormat` fonctionne visuellement dans `beginEditBlock` ; `insertText` ne repeint pas. Utiliser `_reformat_section_block` pour les changements de couleur/taille, `_render_section_block` pour les changements de texte.

### `render_html()` (renderer.py)
- Paramètres : `song`, `zoom`, `show_chords`, `font_family`
- Les lignes d'accords utilisent `_chord_spans()` : les noms d'accords sont rendus à `fs_chords`, les **espaces à `fs_lyrics`**, et la **dernière lettre de chaque accord** porte un `letter-spacing` = `0.6 × (fs_lyrics − fs_chords) × len(accord)` : un accord occupe exactement ses colonnes de paroles (sans ça, chaque lettre d'accord décalait les accords suivants de ≈ 12 px en 60/40). Vérifié par `TestQtAlignment` (Qt) et mesuré à 0 px dans Chrome
- Découpage accords/paroles (`chars_per_line`) : la dernière tranche prend tous les accords restants (`chord_slice_end`) — sinon les accords placés après la fin des paroles disparaissaient
- `esc()` échappe aussi `"` ; couleurs validées (`is_safe_color`), police filtrée (`_safe_font_family`)
- `font-size:{fs_lyrics}px` sur chaque `<p>` force QTextBrowser à utiliser la bonne hauteur de bloc
- Police actuelle : `'Courier New',Courier,monospace` (monospace obligatoire pour l'alignement)

### `_PedalFilter` (main.py)
Filtre d'événements installé sur `QApplication` — intercepte les touches pédale globalement.
- `_PEDAL_DOWN_KEYS` / `_PEDAL_UP_KEYS` : sets de `Qt.Key` configurables en tête de fichier
- `enabled` et `_scroll_px` : pilotés par la section *Pédale BT* de `ControlWindow`
- `autoscroll_mode` : booléen piloté par la checkbox *Défilement auto* de `ControlWindow`

**Mode manuel** (`autoscroll_mode = False`) :
- `_bottom_count` / `_top_count` : compteurs d'appuis consécutifs en bas/haut de page
- 2 appuis en bas → `next_song()` ; 2 appuis en haut → `prev_song()` (positionné en bas)
- 1 appui hors bord → `_smooth_scroll()`

**Mode défilement auto** (`autoscroll_mode = True`, checkbox cochée) :
- N'importe quelle touche pédale → `toggle_auto_scroll()` (démarre / met en pause)
- En bas de page → `stop_auto_scroll()` + `next_song()` ; re-appui sur la nouvelle chanson pour redémarrer
- **IMPORTANT** : `_on_autoscroll_state` utilise `blockSignals(True)` sur la checkbox pour éviter que le toggle pédale ne désactive `autoscroll_mode` via la callback

**Pédale HID BLE** : n'envoie pas d'auto-repeats (un seul `KeyPress` par appui physique). Les auto-repeats sont absorbés (`return True`) sans action.

### `PromptWebServer` (web_server.py)
- SSE sur `/events` : messages JSON `{type: "song"|"setlist"|"navigate"|"scroll_line"|"autoscroll", ...}`
- `push_song(html)`, `push_setlist(titles)`, `push_navigate(index)`, `push_scroll_line(block)`, `push_autoscroll(active)`
- `POST /cmd` : `{cmd: next|prev|autoscroll|scroll(d)|goto(index)|scroll_block(index)}` → `validate_command()` → file bornée → `poll_commands()` (QTimer 80 ms dans `ControlWindow`)
- **Sécurité** (tests `TestWebServerSecurity`) :
  - `host_is_allowed()` : en-tête Host = IP littérale ou nom local, sinon 421 (anti DNS rebinding)
  - `/cmd` : `Content-Type: application/json` obligatoire + `Origin` identique au Host + `Sec-Fetch-Site` (anti CSRF) ; pas de `Access-Control-Allow-Origin`
  - Toute commande est normalisée par `validate_command()` : une valeur d'un type inattendu levait une exception dans le slot Qt et fermait l'app
  - Corps ≤ 4 Ko, ≤ 32 clients SSE, ≤ 64 commandes en attente, timeout socket 15 s
  - CSP `script-src 'self'` sur la page : **ne jamais ajouter de `onclick=` ni de `<script>` en ligne** dans `web/index.html`
  - Pas d'authentification des appareils du réseau local (choix assumé, documenté dans le README)

## Format des fichiers .prompt

Voir `FORMAT.md` pour la syntaxe complète.

Points importants :
- Fichiers numérotés (`01_...prompt`) pour l'ordre de passage
- Lignes d'accords détectées automatiquement si tous les tokens matchent `[A-G][#b]?...`
- Les espaces dans les lignes d'accords doivent être calibrés en **Courier New** — c'est la seule police qui garantit l'alignement avec le rendu

## Réglages persistants (`QSettings "PromptingLive"/"PromptingLive"`)

| Clé | Valeur |
|-----|--------|
| `last_dir` | Dernier répertoire de chansons |
| `font_family` | Police monospace choisie |
| `scroll_speed` | Vitesse défilement clavier (1–10, défaut 3) |
| `pedal_enabled` | Pédale activée (bool, défaut `True`) |
| `pedal_speed` | Vitesse défilement pédale (1–10, défaut 3) |

## Pièges connus

- **Ne jamais appeler `blockSignals(True)` sur une scrollbar Qt** — ça bloque le signal `valueChanged` de façon permanente
- **Enum PyQt6** : `QTextBlockFormat.LineHeightTypes.FixedHeight.value` — le `.value` est obligatoire (Python < 3.10)
- **Alignement accords** : les espaces entre les accords sont rendus à `fs_lyrics` (pas `fs_chords`) dans `_chord_spans()`. Ne jamais rendre les espaces à `fs_chords` sinon l'alignement dérive
- **Couleur de section en live** : utiliser `_reformat_section_block` (mergeCharFormat), pas `_render_section_block` (insertText ne repeint pas dans beginEditBlock)
- **Police monospace obligatoire** : avec une police proportionnelle (Helvetica), les espaces dérivent selon les largeurs de caractères. Seule une police monospace garantit l'alignement
- **Exceptions dans les slots Qt** : `_install_excepthook()` journalise au lieu de quitter (PyQt6 appelle qFatal sinon). Ne pas le retirer
- **Pédale et saisie** : `_PedalFilter` laisse passer Espace/flèches quand le focus est dans un champ éditable (`_is_text_input`), sinon impossible de taper dans l'éditeur pendant un concert
- **Fermeture d'un prompteur** (Échap) : `PrompterWindow(on_closed=…)` prévient `ControlWindow`, qui arrête proprement quand la dernière fenêtre se ferme
- **Rechargement pendant le concert** (sauvegarde depuis l'éditeur) : `_reload()` garde la chanson courante au lieu de revenir à la première
- **Thème** : appliqué par fenêtre (`setStyleSheet(theme.STYLESHEET)`), jamais à toute l'app (le prompteur doit rester noir). Pas de propriété dynamique nommée `size` (déjà une propriété de QWidget) : utiliser `shape`, `variant`, `role`
- **Éditeur** : sauvegarde atomique (`_atomic_write`), en-tête `Notes:` conservé, prénoms d'acteurs limités à `\w+` (le format ne relit que `@Mot`)
- **Fichiers .prompt** : `read_prompt_file()` gère BOM UTF-8 et Latin-1, refuse > 2 Mo ; tabulations développées à 4 ; tailles bornées 8–300, transposition ±24
