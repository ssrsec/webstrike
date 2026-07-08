/**
 * WebStrike 操作员扩展：把控制端选中的 Cookie 写入本机 Chrome 并打开目标 URL
 *（等价于手动复制 Cookie 到开发者工具，此处自动化完成）
 */

const RESTORE_ALARM = '_rpa_restore';

/** @type {((details: chrome.webRequest.WebAuthenticationChallengeDetails, callback: (response?: chrome.webRequest.BlockingResponse) => void) => void) | null} */
let currentAuthListener = null;

function normalizeSameSite(v) {
  const s = String(v || 'unspecified').toLowerCase();
  if (s === 'lax' || s === 'strict' || s === 'no_restriction' || s === 'unspecified')
    return s;
  if (s === 'none') return 'no_restriction';
  return 'unspecified';
}

/** 批量 chrome.cookies.set 后立即导航时，偶发首包未带上新 Cookie；短暂让步给浏览器落盘。 */
function sleepMs(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

/**
 * @param {unknown[]} cookies
 * @param {string} preferredProto
 * @param {string|undefined} storeId 可选 Cookie 分区（默认当前配置）
 */
async function setCookiesFromPayload(cookies, preferredProto, storeId) {
  const proto = preferredProto === 'http' ? 'http' : 'https';
  /** @type {string[]} */
  const errors = [];
  if (!Array.isArray(cookies)) return errors;
  for (const c of cookies) {
    try {
      const name = String(c.name || '').trim();
      if (!name) continue;
      const domainRaw = (c.domain || '').trim();
      if (!domainRaw) continue;
      const host = domainRaw.startsWith('.') ? domainRaw.slice(1) : domainRaw;
      const isHostPrefix = name.startsWith('__Host-');
      const isSecurePrefix = name.startsWith('__Secure-');
      const path = isHostPrefix
        ? '/'
        : c.path && String(c.path).startsWith('/')
          ? c.path
          : '/';
      const secure = isHostPrefix || isSecurePrefix ? true : !!c.secure;
      const useProto = secure ? 'https' : proto;
      const url = `${useProto}://${host}${path}`;
      /** @type {chrome.cookies.SetDetails} */
      const details = {
        url,
        name,
        value: c.value != null ? String(c.value) : '',
        path,
        secure,
        httpOnly: !!c.httpOnly,
        expirationDate:
          typeof c.expirationDate === 'number' && c.expirationDate > 0
            ? c.expirationDate
            : undefined,
        sameSite: normalizeSameSite(c.sameSite),
      };
      // __Host- Cookie 必须是 host-only（不能带 Domain 属性）
      if (!isHostPrefix) {
        details.domain = domainRaw;
      }
      if (storeId) details.storeId = storeId;
      await chrome.cookies.set(details);
    } catch (e) {
      errors.push(`${c && c.name}: ${e.message || e}`);
    }
  }
  return errors;
}

/** @param {Record<string, unknown>|null|undefined} profile */
function buildAcceptLanguageFromProfile(profile) {
  const pre = String(profile?.accept_language || '').trim();
  if (pre) return pre;
  const lang = String(profile?.language || '').trim();
  if (!lang) return '';
  if (lang.includes(',')) return lang;
  return `${lang},en;q=0.9`;
}

/** @param {Record<string, unknown>|null|undefined} profile */
function hasAgentProfileForHeaders(profile) {
  if (!profile || typeof profile !== 'object') return false;
  if (String(profile.user_agent || '').trim()) return true;
  if (String(profile.accept_language || '').trim()) return true;
  if (String(profile.language || '').trim()) return true;
  return false;
}

/** @param {Record<string, unknown>|null|undefined} headers */
function normalizeReplayRequestHeaders(headers) {
  if (!headers || typeof headers !== 'object') return {};
  const blocked = new Set([
    'host',
    'connection',
    'content-length',
    'proxy-authorization',
    'proxy-authenticate',
    'transfer-encoding',
    // 由浏览器 Cookie Jar 管理，强行改写常导致 Gmail/Outlook 判定异常
    'cookie',
    // 这两项在跨站鉴权链路中应由浏览器根据真实导航自动生成
    'origin',
    'referer',
  ]);
  /** @type {Record<string, string>} */
  const out = {};
  const validHeaderName = /^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$/;
  for (const [k, v] of Object.entries(headers)) {
    const key = String(k || '').trim();
    if (!key) continue;
    if (!validHeaderName.test(key)) continue;
    const lk = key.toLowerCase();
    if (blocked.has(lk)) continue;
    const val = String(v ?? '')
      .replace(/[\r\n]+/g, ' ')
      .trim();
    if (!val) continue;
    const outKey =
      lk === 'authorization'
        ? 'Authorization'
        : lk === 'user-agent'
          ? 'User-Agent'
          : lk === 'accept-language'
            ? 'Accept-Language'
            : key;
    out[outKey] = val;
  }
  return out;
}

async function nextAvailableSessionRuleId() {
  if (!chrome.declarativeNetRequest.getSessionRules) {
    throw new Error('get_session_rules_not_supported');
  }
  const rules = await chrome.declarativeNetRequest.getSessionRules();
  let max = 2000000;
  for (const r of rules) {
    if (r.id > max) max = r.id;
  }
  return max + 1;
}

/**
 * 仅对指定 tab 改写 UA / Accept-Language 等；标签关闭时移除规则。
 * @param {number} tabId
 * @param {Record<string, unknown>} profile
 * @param {Record<string, unknown>|null|undefined} replayHeaders
 * @returns {Promise<number|null>}
 */
async function installAgentProfileRulesForTab(tabId, profile, replayHeaders) {
  if (!tabId) return { ruleId: null, error: 'tab_id_empty', appliedHeaderCount: 0 };

  const ua = String(profile.user_agent || '').trim();
  const acceptLang = buildAcceptLanguageFromProfile(profile);
  const platRaw = String(profile.platform || '').trim();
  const normalizedReplayHeaders = normalizeReplayRequestHeaders(replayHeaders);

  /** @type {chrome.declarativeNetRequest.ModifyHeaderInfo[]} */
  const requestHeaders = [];
  for (const [k, v] of Object.entries(normalizedReplayHeaders)) {
    requestHeaders.push({ header: k, operation: 'set', value: v });
  }
  if (ua) {
    requestHeaders.push({ header: 'User-Agent', operation: 'set', value: ua });
  }
  if (acceptLang) {
    requestHeaders.push({
      header: 'Accept-Language',
      operation: 'set',
      value: acceptLang,
    });
  }
  if (platRaw) {
    const escaped = platRaw.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
    requestHeaders.push({
      header: 'Sec-CH-UA-Platform',
      operation: 'set',
      value: `"${escaped}"`,
    });
  }

  if (requestHeaders.length === 0) {
    return { ruleId: null, error: 'no_headers_to_apply', appliedHeaderCount: 0 };
  }

  let ruleId;
  try {
    ruleId = await nextAvailableSessionRuleId();
  } catch (e) {
    console.warn('[WebStrike Operator] getSessionRules 失败:', e);
    return {
      ruleId: null,
      error: `get_session_rules_failed:${e && e.message ? e.message : String(e)}`,
      appliedHeaderCount: requestHeaders.length,
    };
  }

  const RESOURCE_TYPES = [
    'main_frame',
    'sub_frame',
    'stylesheet',
    'script',
    'xmlhttprequest',
    'image',
    'font',
    'websocket',
    'other',
  ];

  /** @type {chrome.declarativeNetRequest.Rule} */
  const rule = {
    id: ruleId,
    priority: 100000,
    action: {
      type: 'modifyHeaders',
      requestHeaders,
    },
    condition: {
      tabIds: [tabId],
      resourceTypes: RESOURCE_TYPES,
    },
  };

  try {
    if (!chrome.declarativeNetRequest.updateSessionRules) {
      throw new Error('update_session_rules_not_supported');
    }
    await chrome.declarativeNetRequest.updateSessionRules({
      addRules: [rule],
    });
  } catch (e) {
    console.warn(
      '[WebStrike Operator] DNR 会话规则未生效（需支持 updateSessionRules + tabIds）:',
      e,
    );
    return {
      ruleId: null,
      error: `update_session_rules_failed:${e && e.message ? e.message : String(e)}`,
      appliedHeaderCount: requestHeaders.length,
    };
  }

  const onRemoved = (closedTabId) => {
    if (closedTabId !== tabId) return;
    try {
      chrome.tabs.onRemoved.removeListener(onRemoved);
    } catch (_) {
      /* ignore */
    }
    if (chrome.declarativeNetRequest.updateSessionRules) {
      chrome.declarativeNetRequest
        .updateSessionRules({ removeRuleIds: [ruleId] })
        .catch(() => {});
    }
  };
  chrome.tabs.onRemoved.addListener(onRemoved);

  return { ruleId, error: '', appliedHeaderCount: requestHeaders.length };
}

function tabsCreateBlank() {
  return new Promise((resolve, reject) => {
    chrome.tabs.create({ url: 'about:blank', active: true }, (tab) => {
      const err = chrome.runtime.lastError;
      if (err) reject(new Error(err.message));
      else resolve(tab);
    });
  });
}

function tabsUpdateUrl(tabId, url) {
  return new Promise((resolve, reject) => {
    chrome.tabs.update(tabId, { url }, () => {
      const err = chrome.runtime.lastError;
      if (err) reject(new Error(err.message));
      else resolve();
    });
  });
}

function tabsCreateUrl(url) {
  return new Promise((resolve, reject) => {
    chrome.tabs.create({ url, active: true }, () => {
      const err = chrome.runtime.lastError;
      if (err) reject(new Error(err.message));
      else resolve();
    });
  });
}

function normalizeStorageSnapshot(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const localRaw = raw.localStorage;
  const sessionRaw = raw.sessionStorage;
  /** @type {Record<string, string>} */
  const localStorage = {};
  /** @type {Record<string, string>} */
  const sessionStorage = {};
  if (localRaw && typeof localRaw === 'object') {
    for (const [k, v] of Object.entries(localRaw)) {
      localStorage[String(k)] = String(v ?? '');
    }
  }
  if (sessionRaw && typeof sessionRaw === 'object') {
    for (const [k, v] of Object.entries(sessionRaw)) {
      sessionStorage[String(k)] = String(v ?? '');
    }
  }
  if (Object.keys(localStorage).length === 0 && Object.keys(sessionStorage).length === 0) {
    return null;
  }
  return { localStorage, sessionStorage };
}

function tabsWaitComplete(tabId, timeoutMs = 12000) {
  return new Promise((resolve) => {
    let done = false;
    const timer = setTimeout(() => {
      if (done) return;
      done = true;
      try {
        chrome.tabs.onUpdated.removeListener(onUpdated);
      } catch (_) {
        /* ignore */
      }
      resolve(false);
    }, timeoutMs);
    const onUpdated = (updatedTabId, changeInfo) => {
      if (updatedTabId !== tabId) return;
      if (changeInfo.status !== 'complete') return;
      if (done) return;
      done = true;
      clearTimeout(timer);
      try {
        chrome.tabs.onUpdated.removeListener(onUpdated);
      } catch (_) {
        /* ignore */
      }
      resolve(true);
    };
    chrome.tabs.onUpdated.addListener(onUpdated);
  });
}

async function applyStorageInTab(tabId, storageSnapshot) {
  if (!storageSnapshot) {
    return { applied: false, localCount: 0, sessionCount: 0 };
  }
  if (!chrome.scripting || !chrome.scripting.executeScript) {
    return { applied: false, error: 'scripting_api_not_available', localCount: 0, sessionCount: 0 };
  }
  const localStorageMap = storageSnapshot.localStorage || {};
  const sessionStorageMap = storageSnapshot.sessionStorage || {};
  const localCount = Object.keys(localStorageMap).length;
  const sessionCount = Object.keys(sessionStorageMap).length;
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      func: (localMap, sessionMap) => {
        try {
          for (const [k, v] of Object.entries(localMap || {})) {
            localStorage.setItem(String(k), String(v ?? ''));
          }
        } catch (e) {
          /* ignore */
        }
        try {
          for (const [k, v] of Object.entries(sessionMap || {})) {
            sessionStorage.setItem(String(k), String(v ?? ''));
          }
        } catch (e) {
          /* ignore */
        }
      },
      args: [localStorageMap, sessionStorageMap],
    });
    return { applied: true, localCount, sessionCount };
  } catch (e) {
    return {
      applied: false,
      error: e && e.message ? e.message : String(e),
      localCount,
      sessionCount,
    };
  }
}

function attachProxyAuthListener(user, pass) {
  detachProxyAuthListener();
  if (!user) return;
  const fn = (details, callback) => {
    callback({
      authCredentials: { username: user, password: pass || '' },
    });
  };
  currentAuthListener = fn;
  chrome.webRequest.onAuthRequired.addListener(fn, { urls: ['<all_urls>'] }, [
    'asyncBlocking',
  ]);
}

function detachProxyAuthListener() {
  if (currentAuthListener) {
    try {
      chrome.webRequest.onAuthRequired.removeListener(currentAuthListener);
    } catch (_) {
      /* ignore */
    }
    currentAuthListener = null;
  }
}

async function restoreProxyState(reason) {
  detachProxyAuthListener();
  try {
    await chrome.alarms.clear(RESTORE_ALARM);
  } catch (_) {
    /* ignore */
  }
  const { _op_prev_proxy } = await chrome.storage.local.get([
    '_op_prev_proxy',
  ]);
  await chrome.storage.local.remove([
    '_op_prev_proxy',
    '_op_auth_listener_active',
  ]);
  const val =
    _op_prev_proxy != null ? _op_prev_proxy : { mode: 'system' };
  await new Promise((resolve) => {
    chrome.proxy.settings.set({ value: val, scope: 'regular' }, resolve);
  });
  console.log('[WebStrike Operator] 代理已恢复:', reason || '');
}

/**
 * @param {object} payload
 */
async function replaySession(payload) {
  const targetUrl = String(payload.targetUrl || '').trim();
  if (!targetUrl) {
    return { success: false, error: '缺少 targetUrl' };
  }
  let targetProto = 'https';
  try {
    targetProto = new URL(targetUrl).protocol.replace(':', '') || 'https';
  } catch (e) {
    return { success: false, error: 'targetUrl 无效' };
  }

  const cookies = payload.cookies || [];
  const requestHeaders = payload.requestHeaders || {};
  const proxy = payload.proxy || null;
  const storageSnapshot = normalizeStorageSnapshot(payload.storageSnapshot || payload.storage_snapshot);
  const restoreAfterMs = Math.min(
    Math.max(Number(payload.restoreProxyAfterMs) || 90000, 15000),
    600000,
  );

  /** @type {string[]} */
  let cookieErrors = [];
  let previousProxyConfig = null;
  let proxyApplied = false;
  let storageApplyResult = { applied: false, localCount: 0, sessionCount: 0 };

  try {
    if (proxy && proxy.host && proxy.port) {
      previousProxyConfig = await new Promise((resolve) => {
        chrome.proxy.settings.get({}, (d) => resolve(d && d.value));
      });
      attachProxyAuthListener(proxy.auth_user, proxy.auth_password || '');
      await new Promise((resolve, reject) => {
        chrome.proxy.settings.set(
          {
            value: {
              mode: 'fixed_servers',
              rules: {
                singleProxy: {
                  scheme: 'http',
                  host: String(proxy.host),
                  port: parseInt(proxy.port, 10),
                },
                bypassList: ['localhost', '127.0.0.1', '<local>'],
              },
            },
            scope: 'regular',
          },
          () => {
            const err = chrome.runtime.lastError;
            if (err) reject(new Error(err.message));
            else resolve();
          },
        );
      });
      await chrome.storage.local.set({
        _op_prev_proxy: previousProxyConfig,
      });
      const delayMin = Math.max(restoreAfterMs / 60000, 1 / 60);
      await chrome.alarms.create(RESTORE_ALARM, { delayInMinutes: delayMin });
      proxyApplied = true;
    }

    cookieErrors = await setCookiesFromPayload(
      cookies,
      targetProto,
      undefined,
    );
    if (Array.isArray(cookies) && cookies.length > 0) {
      await sleepMs(150);
    }

    const agentProfile = payload.agentProfile || null;
    const requireReplayHeaders = Object.keys(requestHeaders || {}).length > 0;
    const needStorageReplay = !!storageSnapshot;
    const needBlankFlow =
      hasAgentProfileForHeaders(agentProfile) ||
      Object.keys(requestHeaders || {}).length > 0 ||
      needStorageReplay;
    // 先 about:blank 再 DNR(tabIds) 再导航，避免首包未套用与 Agent 一致的 UA / 语言
    if (needBlankFlow) {
      let blankTab = null;
      let dnrRuleId = null;
      let appliedRequestHeadersCount = 0;
      let dnrError = '';
      try {
        blankTab = await tabsCreateBlank();
      } catch (e) {
        if (requireReplayHeaders) {
          if (proxyApplied) await restoreProxyState('dnr_blank_tab_failed');
          return {
            success: false,
            error: '请求头规则安装失败: create_blank_tab_failed',
            cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
            appliedRequestHeadersCount: 0,
          };
        }
        await tabsCreateUrl(targetUrl);
      }
      if (blankTab && blankTab.id) {
        const tid = blankTab.id;
        if (hasAgentProfileForHeaders(agentProfile) || Object.keys(requestHeaders || {}).length > 0) {
          const installResult = await installAgentProfileRulesForTab(
            tid,
            agentProfile || {},
            requestHeaders,
          );
          dnrRuleId = installResult && installResult.ruleId ? installResult.ruleId : null;
          appliedRequestHeadersCount =
            installResult && typeof installResult.appliedHeaderCount === 'number'
              ? installResult.appliedHeaderCount
              : 0;
          dnrError = installResult && installResult.error ? String(installResult.error) : '';
          if (!dnrRuleId) {
            await chrome.tabs.remove(tid).catch(() => {});
            if (proxyApplied) await restoreProxyState('dnr_rule_failed');
            return {
              success: false,
              error: `请求头规则安装失败: ${dnrError || 'dnr_rule_not_created'}`,
              cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
              appliedRequestHeadersCount,
            };
          }
        }

        if (needStorageReplay) {
          let stageUrl = targetUrl;
          try {
            const u = new URL(targetUrl);
            stageUrl = `${u.protocol}//${u.host}/`;
          } catch (_) {
            stageUrl = targetUrl;
          }
          await tabsUpdateUrl(tid, stageUrl);
          await tabsWaitComplete(tid, 10000);
          storageApplyResult = await applyStorageInTab(tid, storageSnapshot);
        }
        await tabsUpdateUrl(tid, targetUrl);
        return {
          success: true,
          cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
          proxyScheduledRestoreMs: proxy && proxy.host ? restoreAfterMs : undefined,
          appliedRequestHeadersCount,
          dnrRuleId,
          storageApplied: storageApplyResult.applied,
          storageLocalCount: storageApplyResult.localCount || 0,
          storageSessionCount: storageApplyResult.sessionCount || 0,
          storageError: storageApplyResult.error || '',
        };
      } else if (blankTab && !blankTab.id) {
        if (requireReplayHeaders) {
          if (proxyApplied) await restoreProxyState('dnr_blank_tab_no_id');
          return {
            success: false,
            error: '请求头规则安装失败: blank_tab_no_id',
            cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
            appliedRequestHeadersCount: 0,
          };
        }
        await tabsCreateUrl(targetUrl);
      }
    } else {
      await tabsCreateUrl(targetUrl);
    }
  } catch (e) {
    if (proxyApplied) await restoreProxyState('error_cleanup');
    return {
      success: false,
      error: e.message || String(e),
      cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
    };
  }

  return {
    success: true,
    cookieWarnings: cookieErrors.length ? cookieErrors : undefined,
    proxyScheduledRestoreMs: proxy && proxy.host ? restoreAfterMs : undefined,
    appliedRequestHeadersCount: 0,
    storageApplied: storageApplyResult.applied,
    storageLocalCount: storageApplyResult.localCount || 0,
    storageSessionCount: storageApplyResult.sessionCount || 0,
    storageError: storageApplyResult.error || '',
  };
}

chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === RESTORE_ALARM) {
    restoreProxyState('timer');
  }
});

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.clear(RESTORE_ALARM);
});

chrome.runtime.onMessageExternal.addListener((request, _sender, sendResponse) => {
  if (!request || typeof request !== 'object') {
    sendResponse({ success: false, error: '无效请求' });
    return false;
  }
  if (request.action === 'replaySession') {
    replaySession(request)
      .then((r) => sendResponse(r))
      .catch((e) =>
        sendResponse({ success: false, error: e.message || String(e) }),
      );
    return true;
  }
  if (request.action === 'restoreProxyNow') {
    restoreProxyState('manual')
      .then(() => sendResponse({ success: true }))
      .catch((e) =>
        sendResponse({ success: false, error: e.message || String(e) }),
      );
    return true;
  }
  sendResponse({ success: false, error: 'unknown_action' });
  return false;
});
