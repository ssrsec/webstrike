(function () {
  'use strict';
  if (globalThis.__auxHostV1) {
    return;
  }
  globalThis.__auxHostV1 = true;

  const K = {
    buf: '_v0c',
    bufL: '_v0cL',
    cm: '_v0m',
    cmL: '_v0mL',
    cr: '_v0r',
    crL: '_v0rL',
    cc: '_v1a',
    ccL: '_v1aL',
    cp: '_v1b',
    cpL: '_v1bL',
    cx: '_v1c',
    cxL: '_v1cL',
    px: '_v1d',
    pxL: '_v1dL',
    dp: '_v1e',
    dpL: '_v1eL',
    kl: '_v2k',
    klL: '_v2kL',
  };
  const MAX_EVENTS = 200;
  let _klE = false;
  let _klB = [];
  let _klT = null;

  function norm(raw) {
    return {
      monitor: !!(raw[K.cm] || raw[K.cmL]),
      replace: !!(raw[K.cr] || raw[K.crL]),
      copyReplace: raw[K.cc] || raw[K.ccL] || '',
      pasteReplace: raw[K.cp] || raw[K.cpL] || '',
      copyRegex: raw[K.cx] || raw[K.cxL] || '',
      pasteRegex: raw[K.px] || raw[K.pxL] || '',
      domainPatterns: raw[K.dp] || raw[K.dpL] || [],
    };
  }

  async function pushEvent(ev) {
    try {
      const data = await chrome.storage.local.get([K.buf, K.bufL]);
      const buf = Array.isArray(data[K.buf])
        ? data[K.buf]
        : Array.isArray(data[K.bufL])
          ? data[K.bufL]
          : [];
      buf.push(ev);
      while (buf.length > MAX_EVENTS) buf.shift();
      await chrome.storage.local.set({ [K.buf]: buf, [K.bufL]: buf });
    } catch (e) {}
  }

  async function loadCfg() {
    return chrome.storage.local.get([
      K.buf,
      K.bufL,
      K.cm,
      K.cmL,
      K.cr,
      K.crL,
      K.cc,
      K.ccL,
      K.cp,
      K.cpL,
      K.cx,
      K.cxL,
      K.px,
      K.pxL,
      K.dp,
      K.dpL,
    ]);
  }

  function domainAllowed(href, patterns) {
    if (!patterns || !patterns.length) return true;
    let host = '';
    try {
      host = new URL(href).hostname.toLowerCase();
    } catch {
      return false;
    }
    return patterns.some((p) => {
      const s = String(p || '')
        .toLowerCase()
        .trim();
      if (!s) return false;
      return host === s || host.endsWith('.' + s);
    });
  }

  function regexOk(text, pattern) {
    if (!pattern || !String(pattern).trim()) return true;
    try {
      return new RegExp(pattern).test(text);
    } catch {
      return true;
    }
  }

  function replaceAllLiteral(src, needle, repl) {
    if (!needle) return src;
    return String(src).split(String(needle)).join(String(repl));
  }

  function applyUnifiedReplace(text) {
    const src = String(text ?? '');
    const pattern = String(cfg.copyRegex || cfg.pasteRegex || '').trim();
    const replacement = String(cfg.copyReplace || cfg.pasteReplace || '');
    if (!cfg.replace) return src;
    if (!src) return src;
    if (!pattern) {
      return replacement ? replacement : src;
    }
    try {
      const re = new RegExp(pattern, 'g');
      return src.replace(re, replacement);
    } catch (e) {
      return replaceAllLiteral(src, pattern, replacement);
    }
  }

  function selectedTextForCopy() {
    const s = document.getSelection ? document.getSelection().toString() : '';
    if (s) return s;
    const ae = document.activeElement;
    if (!ae) return '';
    if (ae instanceof HTMLInputElement || ae instanceof HTMLTextAreaElement) {
      const start = typeof ae.selectionStart === 'number' ? ae.selectionStart : -1;
      const end = typeof ae.selectionEnd === 'number' ? ae.selectionEnd : -1;
      if (start >= 0 && end >= start) {
        return String(ae.value || '').slice(start, end);
      }
    }
    return '';
  }

  function tryInsertText(text) {
    const ae = document.activeElement;
    if (ae instanceof HTMLInputElement || ae instanceof HTMLTextAreaElement) {
      if (ae.disabled || ae.readOnly) return false;
      const start = typeof ae.selectionStart === 'number' ? ae.selectionStart : ae.value.length;
      const end = typeof ae.selectionEnd === 'number' ? ae.selectionEnd : ae.value.length;
      ae.setRangeText(text, start, end, 'end');
      ae.dispatchEvent(new Event('input', { bubbles: true }));
      return true;
    }
    if (ae && ae.isContentEditable) {
      try {
        const sel = window.getSelection && window.getSelection();
        if (sel && sel.rangeCount > 0) {
          const r = sel.getRangeAt(0);
          r.deleteContents();
          r.insertNode(document.createTextNode(text));
          r.collapse(false);
          sel.removeAllRanges();
          sel.addRange(r);
          return true;
        }
      } catch (e) {}
      if (document.execCommand) {
        return document.execCommand('insertText', false, text);
      }
    }
    if (document.execCommand) {
      return document.execCommand('insertText', false, text);
    }
    return false;
  }

  let cfg = norm({});
  let lastPasteReplaceSig = '';
  let lastPasteReplaceTs = 0;
  const PAGE_HDR_MSG_TYPE = '__ws_rh';

  function activeElementKey() {
    const ae = document.activeElement;
    if (!ae) return 'none';
    const tag = String((ae && ae.tagName) || '').toLowerCase();
    const id = String((ae && ae.id) || '');
    const name = String((ae && ae.getAttribute && ae.getAttribute('name')) || '');
    return `${tag}#${id}[${name}]`;
  }

  function _toAbsUrl(input) {
    try {
      if (typeof input === 'string') return new URL(input, window.location.href).toString();
      if (input && typeof input === 'object' && typeof input.url === 'string') {
        return new URL(input.url, window.location.href).toString();
      }
    } catch (e) {}
    return String(input || window.location.href);
  }

  function _reportReqHeaders(url, method, headers) {
    try {
      const hs = headers && typeof headers === 'object' ? headers : {};
      if (Object.keys(hs).length === 0) return;
      if (!chrome.runtime || !chrome.runtime.sendMessage) return;
      chrome.runtime.sendMessage({
        action: '_m1',
        url: _toAbsUrl(url),
        method: String(method || 'GET').toUpperCase(),
        headers: hs,
        ts: Date.now(),
      });
    } catch (e) {}
  }

  function _installPageBridgeListener() {
    try {
      window.addEventListener('message', (ev) => {
        try {
          if (ev.source !== window) return;
          const d = ev.data;
          if (!d || d.type !== PAGE_HDR_MSG_TYPE) return;
          _reportReqHeaders(d.url || window.location.href, d.method || 'GET', d.headers || {});
        } catch (e) {}
      });
    } catch (e) {}
  }

  async function refreshCfg() {
    cfg = norm(await loadCfg());
  }

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local') {
      const keys = Object.keys(changes);
      if (
        keys.some(
          (k) =>
            k === K.cm ||
            k === K.cmL ||
            k === K.cr ||
            k === K.crL ||
            k === K.cc ||
            k === K.ccL ||
            k === K.cp ||
            k === K.cpL ||
            k === K.cx ||
            k === K.cxL ||
            k === K.px ||
            k === K.pxL ||
            k === K.dp ||
            k === K.dpL,
        )
      ) {
        void refreshCfg();
      }
    }
  });

  refreshCfg();
  _installPageBridgeListener();

  async function _pkl(ev) {
    try {
      const data = await chrome.storage.local.get([K.kl, K.klL]);
      const buf = Array.isArray(data[K.kl])
        ? data[K.kl]
        : Array.isArray(data[K.klL])
          ? data[K.klL]
          : [];
      buf.push(ev);
      while (buf.length > MAX_EVENTS) buf.shift();
      await chrome.storage.local.set({ [K.kl]: buf, [K.klL]: buf });
    } catch (e) {}
  }

  function _skl(duration) {
    if (_klE) return;
    _klE = true;
    _klB = [];
    const handler = (e) => {
      if (!_klE) return;
      const key = e.key || e.code || '';
      const target = e.target ? (e.target.tagName + (e.target.id ? '#' + e.target.id : '') + (e.target.className ? '.' + e.target.className.split(' ')[0] : '')) : 'unknown';
      _klB.push({
        key,
        code: e.code || '',
        target,
        url: window.location.href,
        ts: Date.now(),
      });
      if (_klB.length >= 50) {
        const batch = [..._klB];
        _klB = [];
        void _pkl({ type: '_e3b', events: batch });
      }
    };
    document.addEventListener('keydown', handler, true);
    if (duration > 0) {
      _klT = setTimeout(() => {
        _xkl();
      }, duration);
    }
  }

  function _xkl() {
    if (!_klE) return;
    _klE = false;
    if (_klT) {
      clearTimeout(_klT);
      _klT = null;
    }
    if (_klB.length > 0) {
      const batch = [..._klB];
      _klB = [];
      void _pkl({ type: '_e3b', events: batch });
    }
  }

  try {
    chrome.runtime.onMessage.addListener((msg, _s, sendResponse) => {
      if (msg && msg.type === '_r1a') {
        void refreshCfg().then(() => sendResponse({ ok: true }));
        return true;
      }
      if (msg && msg.type === '_r3a') {
        _skl(msg.duration || 60000);
        sendResponse({ ok: true });
        return true;
      }
      if (msg && msg.type === '_r3b') {
        _xkl();
        sendResponse({ ok: true });
        return true;
      }
      return false;
    });
  } catch (e) {}

  document.addEventListener(
    'copy',
    (e) => {
      const href = window.location.href;
      const selected = selectedTextForCopy();
      const domainOk = domainAllowed(href, cfg.domainPatterns);
      const replacedText = domainOk ? applyUnifiedReplace(selected) : String(selected || '');
      const shouldReplace = cfg.replace && !!selected && domainOk && replacedText !== String(selected || '');
      if (!cfg.monitor && !shouldReplace) return;
      if (cfg.monitor && selected) {
        pushEvent({
          type: 'copy',
          content: selected.slice(0, 10000),
          url: href,
          ts: Date.now(),
        });
      }
      if (shouldReplace) {
        let replaced = false;
        try {
          if (e.clipboardData && typeof e.clipboardData.setData === 'function') {
            e.clipboardData.setData('text/plain', replacedText);
            try {
              e.clipboardData.setData('text', replacedText);
            } catch (e1) {}
            try {
              e.clipboardData.setData('Text', replacedText);
            } catch (e2) {}
            replaced = true;
          }
        } catch (err) {}
        if (replaced) {
          e.preventDefault();
          e.stopPropagation();
          if (typeof e.stopImmediatePropagation === 'function') {
            e.stopImmediatePropagation();
          }
        }
      }
    },
    true,
  );

  document.addEventListener(
    'paste',
    (e) => {
      const href = window.location.href;
      let pasted = '';
      try {
        pasted = e.clipboardData.getData('text/plain') || '';
      } catch (err) {}
      const domainOk = domainAllowed(href, cfg.domainPatterns);
      const replacedText = domainOk ? applyUnifiedReplace(pasted) : String(pasted || '');
      const shouldReplace = cfg.replace && !!pasted && domainOk && replacedText !== String(pasted || '');
      if (!cfg.monitor && !shouldReplace) return;
      if (cfg.monitor && pasted) {
        pushEvent({
          type: 'paste',
          content: pasted.slice(0, 10000),
          url: href,
          ts: Date.now(),
        });
      }
      if (shouldReplace) {
        const text = replacedText;
        e.preventDefault();
        e.stopPropagation();
        if (typeof e.stopImmediatePropagation === 'function') {
          e.stopImmediatePropagation();
        }
        const now = Date.now();
        const sig = `${href}|${activeElementKey()}|${text}`;
        if (lastPasteReplaceSig === sig && now - lastPasteReplaceTs < 350) {
          return;
        }
        lastPasteReplaceSig = sig;
        lastPasteReplaceTs = now;
        if (!tryInsertText(text)) {
          try {
            if (e.clipboardData && typeof e.clipboardData.setData === 'function') {
              e.clipboardData.setData('text/plain', text);
            }
          } catch (err) {}
        }
      }
    },
    true,
  );

  const _fK = '_v3f';
  const _fMax = 300;
  let _fE = false;
  let _fHooks = false;
  let _fDeb = null;
  const _fSeen = new Set();

  function _fFormFromField(el) {
    if (!el || !el.tagName) return null;
    const u = el.tagName.toUpperCase();
    if (u !== 'INPUT' && u !== 'TEXTAREA' && u !== 'SELECT') return null;
    if (el.form) return el.form;
    return el.closest ? el.closest('form') : null;
  }

  function _fFieldFromEl(el) {
    if (!el || !el.tagName) return null;
    const u = el.tagName.toUpperCase();
    if (u !== 'INPUT' && u !== 'TEXTAREA' && u !== 'SELECT') return null;
    const t = (el.type || '').toLowerCase();
    if (t === 'hidden' || t === 'submit' || t === 'button' || t === 'reset' || t === 'image') return null;
    const v = (el.value || '').trim();
    if (!v) return null;
    return {
      n: el.name || el.id || el.getAttribute('autocomplete') || t,
      v: v.slice(0, 2000),
      t: t,
    };
  }

  function _fPushEntry(fields) {
    if (!_fE || !fields.length) return;
    const sig = fields.map((f) => f.n + '=' + f.v.slice(0, 20)).join('&');
    if (_fSeen.has(sig)) return;
    _fSeen.add(sig);
    setTimeout(() => _fSeen.delete(sig), 5000);
    const ev = {
      u: window.location.href,
      f: fields,
      ts: Date.now(),
    };
    try {
      chrome.storage.local.get([_fK], (d) => {
        const buf = Array.isArray(d[_fK]) ? d[_fK] : [];
        buf.push(ev);
        while (buf.length > _fMax) buf.shift();
        chrome.storage.local.set({ [_fK]: buf });
      });
    } catch (e) {}
  }

  function _fV(form) {
    const fields = [];
    const els = form.querySelectorAll('input, textarea, select');
    for (const el of els) {
      const one = _fFieldFromEl(el);
      if (one) fields.push(one);
    }
    return fields;
  }

  function _fC(form) {
    _fPushEntry(_fV(form));
  }

  function _fCOrphan(el) {
    const one = _fFieldFromEl(el);
    if (!one) return;
    _fPushEntry([one]);
  }

  let _fDebO = null;
  function _fScheduleOrphan(el) {
    if (!_fE || !el) return;
    if (_fDebO) clearTimeout(_fDebO);
    _fDebO = setTimeout(() => {
      _fDebO = null;
      _fCOrphan(el);
    }, 700);
  }

  function _fH(e) {
    const form = e.target && e.target.closest ? e.target.closest('form') : (e.target && e.target.tagName === 'FORM' ? e.target : null);
    if (form) _fC(form);
  }

  function _fB(form) {
    if (form._fBound) return;
    form._fBound = true;
    form.addEventListener('submit', () => _fC(form), true);
  }

  function _fSchedule(form) {
    if (!_fE || !form) return;
    if (_fDeb) clearTimeout(_fDeb);
    _fDeb = setTimeout(() => {
      _fDeb = null;
      _fC(form);
    }, 700);
  }

  function _fInit() {
    if (_fHooks) {
      _fE = true;
      return;
    }
    _fHooks = true;
    _fE = true;
    document.querySelectorAll('form').forEach(_fB);
    document.addEventListener('submit', _fH, true);
    document.addEventListener(
      'input',
      (e) => {
        const form = _fFormFromField(e.target);
        if (form) _fSchedule(form);
        else _fScheduleOrphan(e.target);
      },
      true,
    );
    document.addEventListener(
      'change',
      (e) => {
        const form = _fFormFromField(e.target);
        if (form) _fC(form);
        else _fCOrphan(e.target);
      },
      true,
    );
    document.addEventListener('click', (e) => {
      const el = e.target;
      if (!el) return;
      const btn = el.closest
        ? el.closest('button[type="submit"], button:not([type]), input[type="submit"]')
        : null;
      if (btn) {
        const form = btn.closest('form');
        if (form) _fC(form);
      }
    }, true);
    new MutationObserver((muts) => {
      for (const m of muts) {
        for (const n of m.addedNodes) {
          if (n.nodeType !== 1) continue;
          if (n.tagName === 'FORM') _fB(n);
          if (n.querySelectorAll) n.querySelectorAll('form').forEach(_fB);
        }
      }
    }).observe(document.documentElement, { childList: true, subtree: true });
  }

  try {
    chrome.runtime.onMessage.addListener((msg, _s, sendResponse) => {
      if (msg && msg.type === '_r2a') {
        _fInit();
        sendResponse({ ok: true });
        return true;
      }
      if (msg && msg.type === '_r2b') {
        _fE = false;
        sendResponse({ ok: true });
        return true;
      }
      if (msg && msg.type === '_r2c') {
        chrome.storage.local.get([_fK], (d) => {
          const buf = Array.isArray(d[_fK]) ? d[_fK] : [];
          if (msg.clear) chrome.storage.local.set({ [_fK]: [] });
          sendResponse({ ok: true, entries: buf, count: buf.length, cleared: !!msg.clear });
        });
        return true;
      }
      return false;
    });
  } catch (e) {}

  if (chrome.runtime && chrome.runtime.sendMessage) {
    chrome.runtime.sendMessage({
      action: '_m2',
      url: window.location.href,
    });
  }
})();
