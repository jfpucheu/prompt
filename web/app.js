// PromptingLive — client iPad / navigateur.
// Reçoit l'état du prompteur en Server-Sent Events (/events) et envoie les
// commandes en POST JSON (/cmd). Aucun gestionnaire en ligne : la page est
// servie avec une CSP « script-src 'self' ».
(function () {
  'use strict';

  const $ = (sel) => document.querySelector(sel);
  const content = $('#content');
  const statusEl = $('#status');
  const modeOverlay = $('#mode-overlay');
  const listOverlay = $('#list-overlay');
  const autoBtn = $('#btn-auto');

  // ── Traductions ──────────────────────────────────────────────────────────
  const EN = (navigator.language || '').toLowerCase().startsWith('en');
  const T = EN ? {
    offline: 'Offline', online: 'Connected', waiting: 'Waiting for the prompter…',
    noSongs: 'No songs loaded', modeQuestion: 'How will you use this screen?',
    follower: 'Follower', followerDesc: 'Shows the text, in sync with the Mac',
    commands: 'Remote', commandsDesc: 'Shows the text and controls the prompter',
    modeHint: 'Use the Mode button, bottom right, to switch at any time',
    changeMode: 'Change mode', modeFollower: 'Follower', modeCommands: 'Remote',
    close: 'Close', prev: 'Previous song', up: 'Scroll up', auto: 'Auto-scroll',
    down: 'Scroll down', next: 'Next song', setlist: 'Setlist', dismiss: "Don't show again",
    pwaHint: 'Tap <strong>Share</strong> then <strong>“Add to Home Screen”</strong> to run the prompter full screen.',
  } : {
    offline: 'Hors ligne', online: 'Connecté', waiting: 'En attente du prompteur…',
    noSongs: 'Aucune chanson chargée', modeQuestion: 'Comment utiliser cet écran ?',
    follower: 'Suiveur', followerDesc: 'Affiche le texte, synchronisé avec le Mac',
    commands: 'Commandes', commandsDesc: 'Affiche le texte et pilote le prompteur',
    modeHint: 'Le bouton Mode, en bas à droite, permet de changer à tout moment',
    changeMode: 'Changer de mode', modeFollower: 'Suiveur', modeCommands: 'Commandes',
    close: 'Fermer', prev: 'Chanson précédente', up: 'Remonter', auto: 'Défilement automatique',
    down: 'Descendre', next: 'Chanson suivante', setlist: 'Setlist', dismiss: 'Ne plus afficher',
    pwaHint: 'Touchez <strong>Partager</strong> puis <strong>« Sur l’écran d’accueil »</strong> pour afficher le prompteur en plein écran.',
  };
  document.documentElement.lang = EN ? 'en' : 'fr';
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    if (T[el.dataset.i18n] !== undefined) el.textContent = T[el.dataset.i18n];
  });
  document.querySelectorAll('[data-i18n-label]').forEach((el) => {
    if (T[el.dataset.i18nLabel] !== undefined) el.setAttribute('aria-label', T[el.dataset.i18nLabel]);
  });
  // Chaînes constantes de ce fichier uniquement : jamais de donnée reçue ici.
  document.querySelectorAll('[data-i18n-html]').forEach((el) => {
    if (T[el.dataset.i18nHtml] !== undefined) el.innerHTML = T[el.dataset.i18nHtml];
  });

  // ── État ────────────────────────────────────────────────────────────────
  let titles = [];
  let currentIndex = -1;
  let songHtml = '';          // HTML brut de la chanson, pour re-découper après rotation

  // ── Mode suiveur / commandes ────────────────────────────────────────────
  const MODE_KEY = 'pl-mode';
  const isCommands = () => localStorage.getItem(MODE_KEY) === 'commands';

  const modeBtn = $('#btn-mode');
  function applyMode(mode) {
    document.body.classList.toggle('follower', mode !== 'commands');
    modeBtn.textContent = mode === 'commands' ? T.modeCommands : T.modeFollower;
  }
  function setMode(mode) {
    localStorage.setItem(MODE_KEY, mode);
    applyMode(mode);
    modeOverlay.classList.remove('open');
  }
  modeOverlay.querySelectorAll('[data-mode]').forEach((btn) =>
    btn.addEventListener('click', () => setMode(btn.dataset.mode)));

  // Suiveur par défaut : l'écran affiche directement le texte, sans question.
  applyMode(localStorage.getItem(MODE_KEY) === 'commands' ? 'commands' : 'follower');
  modeBtn.addEventListener('click', () => modeOverlay.classList.add('open'));

  // ── Plein écran / bannière iOS ──────────────────────────────────────────
  const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
                (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const isStandalone = window.navigator.standalone === true ||
                       matchMedia('(display-mode: fullscreen)').matches ||
                       matchMedia('(display-mode: standalone)').matches;
  const hint = $('#pwa-hint');

  if (!isIOS && document.fullscreenEnabled) {
    document.addEventListener('click', () => {
      if (!document.fullscreenElement)
        document.documentElement.requestFullscreen().catch(() => {});
    }, { once: true });
  } else if (isIOS && !isStandalone && !localStorage.getItem('pwa-hint-dismissed')) {
    hint.hidden = false;
  }
  $('#pwa-close').addEventListener('click', () => {
    hint.hidden = true;
    localStorage.setItem('pwa-hint-dismissed', '1');
  });

  // ── Anti-veille ─────────────────────────────────────────────────────────
  // 1) API Wake Lock (contexte sécurisé seulement) ; 2) vidéo muette d'un canvas,
  // qui marche en HTTP mais exige un geste utilisateur sur iOS. iOS met parfois
  // la vidéo en pause sans prévenir : on la relance toutes les 25 s et à chaque toucher.
  let wakeVideo = null;
  let wakeTimer = null;
  function keepVideoAlive() {
    clearTimeout(wakeTimer);
    if (wakeVideo && wakeVideo.paused) wakeVideo.play().catch(() => {});
    wakeTimer = setTimeout(keepVideoAlive, 25000);
  }
  async function requestWakeLock() {
    if (!('wakeLock' in navigator)) return;
    try { await navigator.wakeLock.request('screen'); } catch (_) { /* refus : méthode 2 */ }
  }
  function startVideoWakeLock() {
    if (wakeVideo) {
      if (wakeVideo.paused) wakeVideo.play().catch(() => {});
      return;
    }
    try {
      const c = document.createElement('canvas');
      c.width = 1; c.height = 1;
      c.getContext('2d').fillRect(0, 0, 1, 1);
      wakeVideo = document.createElement('video');
      wakeVideo.srcObject = c.captureStream(1);
      wakeVideo.muted = true;
      wakeVideo.loop = true;
      wakeVideo.setAttribute('playsinline', '');
      wakeVideo.style.cssText = 'position:fixed;top:-1px;left:-1px;width:1px;height:1px;opacity:.01;';
      document.body.appendChild(wakeVideo);
      wakeVideo.play().catch(() => {});
      keepVideoAlive();
    } catch (_) { /* navigateur sans captureStream */ }
  }
  requestWakeLock();
  document.addEventListener('pointerdown', () => { requestWakeLock(); startVideoWakeLock(); });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    requestWakeLock();
    startVideoWakeLock();
  });

  // ── Affichage ───────────────────────────────────────────────────────────
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const pad2 = (i) => String(i + 1).padStart(2, '0');

  function showPlaceholder(text) {
    songHtml = '';
    content.replaceChildren(el('p', 'placeholder', text));
  }

  function renderSetlist(songs) {
    songHtml = '';
    if (!songs.length) { showPlaceholder(T.noSongs); return; }
    const box = el('section', 'setlist');
    box.appendChild(el('h2', 'eyebrow', 'Setlist'));
    const ol = el('ol');
    songs.forEach((t, i) => {
      const li = el('li');
      li.append(el('span', 'num', pad2(i)), document.createTextNode(t));
      ol.appendChild(li);
    });
    box.appendChild(ol);
    content.replaceChildren(box);
    window.scrollTo(0, 0);
  }

  // Le HTML de chanson est produit par renderer.py, qui échappe tout le texte
  // des fichiers .prompt : c'est la seule source injectée en HTML.
  function renderSong(html, keepBlock) {
    songHtml = html;
    content.innerHTML = html;
    rechunkWrappedLines();
    if (keepBlock >= 0) scrollToBlock(keepBlock);
    else window.scrollTo(0, 0);
  }

  // Rotation / redimensionnement : les retours à la ligne changent, on
  // re-découpe à partir du HTML d'origine en gardant le bloc visible en haut.
  let resizeTimer = null;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (songHtml) renderSong(songHtml, topBlockIndex());
    }, 200);
  });

  // ── Accords au-dessus des paroles qui passent à la ligne ────────────────
  // Quand une ligne de paroles est plus large que l'écran de l'iPad, on la
  // coupe aux mêmes mots que le navigateur et on découpe la ligne d'accords
  // aux mêmes colonnes, pour garder chaque accord au-dessus de sa syllabe.

  // Coupe les enfants de `node` à `offset` caractères : `node` garde le début,
  // la fonction renvoie un nouvel élément (hors DOM) avec la suite.
  function splitAtTextOffset(node, offset) {
    const rest = node.cloneNode(false);
    let pos = 0;
    for (const child of Array.from(node.childNodes)) {
      const len = child.textContent.length;
      if (pos >= offset) {
        rest.appendChild(child);
      } else if (pos + len > offset) {
        const cut = offset - pos;
        const after = child.textContent.substring(cut);
        child.textContent = child.textContent.substring(0, cut);
        if (child.nodeType === Node.TEXT_NODE) {
          if (after) rest.appendChild(document.createTextNode(after));
        } else {
          const clone = child.cloneNode(false);
          clone.textContent = after;
          rest.appendChild(clone);
        }
      }
      pos += len;
    }
    return rest;
  }

  function lineBreakOffsets(lyricEl, maxBreaks) {
    const span = lyricEl.querySelector('span');
    if (!span || !span.firstChild || span.firstChild.nodeType !== Node.TEXT_NODE) return [];
    const textNode = span.firstChild;
    const words = textNode.textContent.split(' ');
    const breaks = [];
    let pos = 0;
    let prevTop = null;
    const range = document.createRange();
    for (let i = 0; i < words.length && breaks.length < maxBreaks; i++) {
      if (!words[i]) { pos++; continue; }
      range.setStart(textNode, pos);
      range.setEnd(textNode, pos + words[i].length);
      const top = range.getBoundingClientRect().top;
      if (prevTop !== null && top > prevTop + 1) breaks.push(pos);
      prevTop = top;
      pos += words[i].length + 1;
    }
    return breaks;
  }

  function interleave(chordEls, lyricEl, breaks) {
    const textNode = lyricEl.querySelector('span').firstChild;
    const text = textNode.textContent;
    const parent = lyricEl.parentNode;

    const parts = [];
    let last = 0;
    for (const bp of breaks) { parts.push(text.substring(last, bp).trimEnd()); last = bp; }
    parts.push(text.substring(last).trimStart());
    textNode.textContent = parts[0];

    // Plusieurs lignes d'accords : une par morceau. Une seule : découpée aux
    // mêmes colonnes que les paroles.
    const extra = [];
    if (chordEls.length > 1) {
      extra.push(...chordEls.slice(1));
    } else if (chordEls.length === 1) {
      let remainder = chordEls[0];
      let prev = 0;
      for (const bp of breaks) {
        if (bp - prev > 0) {
          remainder = splitAtTextOffset(remainder, bp - prev);
          extra.push(remainder);
        } else {
          extra.push(null);
        }
        prev = bp;
      }
    }

    let anchor = lyricEl;
    for (let k = 1; k < parts.length; k++) {
      const chordEl = extra[k - 1] || null;
      if (chordEl) { parent.insertBefore(chordEl, anchor.nextSibling); anchor = chordEl; }
      const lyric = lyricEl.cloneNode(true);
      lyric.querySelector('span').firstChild.textContent = parts[k];
      parent.insertBefore(lyric, anchor.nextSibling);
      anchor = lyric;
    }
  }

  function rechunkWrappedLines() {
    const root = content.firstElementChild;
    if (!root) return;
    // Chaque passe découpe au plus une ligne, puis on relit le DOM modifié.
    for (let guard = 0; guard < 2000; guard++) {
      const kids = Array.from(root.children);
      let changed = false;
      for (let i = 0; i < kids.length; i++) {
        if (kids[i].dataset.type !== 'chord') continue;
        let j = i;
        while (j < kids.length && kids[j].dataset.type === 'chord') j++;
        if (j >= kids.length || kids[j].dataset.type !== 'lyric') { i = j - 1; continue; }
        const lyricEl = kids[j];
        const lh = parseFloat(getComputedStyle(lyricEl).lineHeight) || 40;
        const lines = Math.max(1, Math.round(lyricEl.getBoundingClientRect().height / lh));
        if (lines >= 2) {
          const breaks = lineBreakOffsets(lyricEl, lines - 1);
          if (breaks.length) { interleave(kids.slice(i, j), lyricEl, breaks); changed = true; break; }
        }
        i = j;
      }
      if (!changed) return;
    }
  }

  // ── Défilement ──────────────────────────────────────────────────────────
  function topBlockIndex() {
    for (const p of content.querySelectorAll('p[data-block]')) {
      if (p.getBoundingClientRect().bottom > 4) return parseInt(p.dataset.block, 10);
    }
    return -1;
  }
  function scrollToBlock(index) {
    const p = content.querySelector('p[data-block="' + Number(index) + '"]');
    if (p) window.scrollTo(0, p.getBoundingClientRect().top + window.pageYOffset);
  }

  // En mode commandes, le défilement au doigt reste natif (réponse immédiate) et
  // on transmet au Mac le bloc visible en haut. Les ordres de défilement du Mac
  // sont ignorés pendant le geste et l'inertie qui suit.
  let userScrolling = false;
  let decayTimer = null;
  let relayTimer = null;
  content.addEventListener('touchstart', () => { userScrolling = true; clearTimeout(decayTimer); }, { passive: true });
  content.addEventListener('touchend', () => {
    clearTimeout(decayTimer);
    decayTimer = setTimeout(() => { userScrolling = false; }, 800);
  }, { passive: true });
  window.addEventListener('scroll', () => {
    if (!isCommands() || !userScrolling || relayTimer) return;
    relayTimer = setTimeout(() => {
      relayTimer = null;
      const idx = topBlockIndex();
      if (idx >= 0) sendCmd({ cmd: 'scroll_block', index: idx });
    }, 33);
  }, { passive: true });

  // ── Commandes ───────────────────────────────────────────────────────────
  function sendCmd(data) {
    fetch('/cmd', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
      cache: 'no-store',
    }).catch(() => {});
  }

  const ACTIONS = {
    'prev': () => sendCmd({ cmd: 'prev' }),
    'next': () => sendCmd({ cmd: 'next' }),
    'scroll-up': () => sendCmd({ cmd: 'scroll', d: 'up' }),
    'scroll-down': () => sendCmd({ cmd: 'scroll', d: 'down' }),
    'autoscroll': () => sendCmd({ cmd: 'autoscroll' }),
    'list': openList,
  };
  document.querySelectorAll('#controls [data-cmd]').forEach((btn) =>
    btn.addEventListener('click', () => ACTIONS[btn.dataset.cmd]()));

  function setAutoScroll(active) {
    autoBtn.setAttribute('aria-pressed', active ? 'true' : 'false');
  }

  // ── Setlist en surimpression ────────────────────────────────────────────
  function openList() {
    const ol = $('#list-items');
    ol.replaceChildren();
    titles.forEach((t, i) => {
      const li = el('li');
      const row = el('button', 'list-row' + (i === currentIndex ? ' current' : ''));
      row.type = 'button';
      row.append(el('span', 'num', pad2(i)), document.createTextNode(t));
      row.addEventListener('click', () => { sendCmd({ cmd: 'goto', index: i }); closeList(); });
      li.appendChild(row);
      ol.appendChild(li);
    });
    listOverlay.classList.add('open');
    const cur = ol.querySelector('.current');
    if (cur) setTimeout(() => cur.scrollIntoView({ block: 'center' }), 30);
  }
  function closeList() { listOverlay.classList.remove('open'); }
  $('#list-close').addEventListener('click', closeList);

  // ── Connexion SSE ───────────────────────────────────────────────────────
  function setOnline(on) {
    statusEl.classList.toggle('online', on);
    statusEl.querySelector('.status-text').textContent = on ? T.online : T.offline;
    statusEl.title = on ? T.online : T.offline;
  }

  const HANDLERS = {
    song: (d) => { if (typeof d.html === 'string') renderSong(d.html, -1); },
    setlist: (d) => {
      titles = Array.isArray(d.songs) ? d.songs.map(String) : [];
      currentIndex = -1;
      closeList();
      setAutoScroll(false);
      renderSetlist(titles);
    },
    navigate: (d) => {
      currentIndex = Number.isInteger(d.index) ? d.index : -1;
      if (Array.isArray(d.titles) && d.titles.length) titles = d.titles.map(String);
    },
    scroll_line: (d) => { if (!userScrolling && Number.isInteger(d.index)) scrollToBlock(d.index); },
    autoscroll: (d) => setAutoScroll(!!d.active),
  };

  function connect() {
    const es = new EventSource('/events');
    es.onopen = () => setOnline(true);
    es.onmessage = (e) => {
      let d;
      try { d = JSON.parse(e.data); } catch (_) { return; }
      const handler = d && HANDLERS[d.type];
      if (handler) handler(d);
    };
    es.onerror = () => {
      setOnline(false);
      es.close();
      setTimeout(connect, 2000);
    };
  }

  showPlaceholder(T.waiting);
  setOnline(false);
  connect();
})();
