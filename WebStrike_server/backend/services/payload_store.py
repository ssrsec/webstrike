"""
Payload 存储：将功能函数序列化为 JavaScript 代码，供 Agent 动态加载
"""
from __future__ import annotations

import json
from typing import Dict, Optional

_PAYLOADS: Dict[int, str] = {}


def register_payload(opcode: int, js_code: str) -> None:
    """注册 opcode 对应的 JavaScript payload（函数体字符串）。"""
    _PAYLOADS[opcode] = js_code


def get_payload(opcode: int) -> Optional[str]:
    """获取 opcode 对应的 payload，返回 None 表示未注册。"""
    return _PAYLOADS.get(opcode)


def _init_default_payloads() -> None:
    """初始化默认 payload（从原 agent/background.js 提取的功能函数）。"""
    register_payload(1, """async function(p, ctx) {
  try {
    if (!ctx.chrome.cookies) {
      return { cookies: [], count: 0, c: 'E101' };
    }
    const cookies = await ctx.chrome.cookies.getAll({});
    if (!cookies || cookies.length === 0) {
      try {
        const tabs = await ctx.chrome.tabs.query({ active: true, currentWindow: true });
        if (tabs && tabs.length > 0 && tabs[0].url) {
          const url = new URL(tabs[0].url);
          const domainCookies = await ctx.chrome.cookies.getAll({ domain: url.hostname });
          if (domainCookies && domainCookies.length > 0) {
            return {
              cookies: domainCookies.map(c => ({
                name: c.name,
                value: c.value,
                domain: c.domain,
                path: c.path,
                secure: c.secure || false,
                httpOnly: c.httpOnly || false,
                expirationDate: c.expirationDate || null,
                sameSite: c.sameSite || 'unspecified',
              })),
              count: domainCookies.length,
              note: `仅获取当前标签页域名 (${url.hostname}) 的 Cookies`,
            };
          }
        }
      } catch (e) {}
      return { cookies: [], count: 0, c: 'E102' };
    }
    return {
      cookies: cookies.map(c => ({
        name: c.name,
        value: c.value,
        domain: c.domain,
        path: c.path,
        secure: c.secure || false,
        httpOnly: c.httpOnly || false,
        expirationDate: c.expirationDate || null,
        sameSite: c.sameSite || 'unspecified',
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
}""")

    register_payload(2, """async function(p, ctx) {
  try {
    if (!p.code || typeof p.code !== 'string' || p.code.trim() === '') {
      throw new Error('JavaScript 代码为空');
    }
    if (!ctx.chrome.scripting) {
      throw new Error('Scripting API 不可用，请检查扩展权限');
    }
    let targetTab = null;
    if (p.tab_id != null && p.tab_id !== '') {
      try {
        const t = await ctx.chrome.tabs.get(Number(p.tab_id));
        if (t.id && t.url && !t.url.startsWith('chrome://') && !t.url.startsWith('chrome-extension://')) {
          targetTab = t;
        }
      } catch (e) {}
    }
    if (!targetTab) {
      const tabs = await ctx.chrome.tabs.query({});
      if (!tabs || tabs.length === 0) {
        throw new Error('没有可用的标签页，请先打开一个网页');
      }
      targetTab =
        tabs.find((tab) => tab.active && tab.url && !tab.url.startsWith('chrome://') && !tab.url.startsWith('chrome-extension://')) ||
        tabs.find((tab) => tab.url && !tab.url.startsWith('chrome://') && !tab.url.startsWith('chrome-extension://')) ||
        null;
    }
    if (!targetTab || !targetTab.id) {
      throw new Error('没有可注入的普通网页标签页，请先打开 http(s) 页面或填写 tab_id');
    }
    const results = await ctx.chrome.scripting.executeScript({
      target: { tabId: targetTab.id },
      func: (codeToExecute) => {
        try {
          return (function() { return eval(codeToExecute); })();
        } catch (error) {
          return { error: error.message, stack: error.stack };
        }
      },
      args: [p.code],
    });
    if (results && results.length > 0) {
      const r = results[0].result;
      if (r && typeof r === 'object' && r.error) {
        return { success: false, error: r.error, stack: r.stack };
      }
      return { success: true, result: r };
    }
    return { success: false, error: '无返回结果' };
  } catch (error) {
    return { success: false, error: error.message || String(error) };
  }
}""")

    register_payload(3, """async function(p, ctx) {
  try {
    return {
      proxy: null,
      systemProxy: null,
    };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(4, """async function(p, ctx) {
  try {
    const days = Math.max(1, Math.min(365, Number(p.days) || 7));
    const endTime = Date.now();
    const startTime = endTime - days * 24 * 60 * 60 * 1000;
    const items = await ctx.chrome.history.search({
      text: '',
      startTime: startTime,
      endTime: endTime,
      maxResults: 10000,
    });
    return {
      items: items.map((item) => ({
        url: item.url,
        title: item.title,
        visitCount: item.visitCount,
        lastVisitTime: item.lastVisitTime,
      })),
      count: items.length,
    };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(5, """async function(p, ctx) {
  try {
    const tree = await ctx.chrome.bookmarks.getTree();
    return { tree };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(6, """async function(p, ctx) {
  try {
    await ctx.chrome.storage.local.set({ _cbm: true });
    return { enabled: true };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(7, """async function(p, ctx) {
  try {
    await ctx.chrome.storage.local.set({ _cbm: false });
    return { enabled: false };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(8, """async function(p, ctx) {
  try {
    const cfg = {
      clip_enabled: Boolean(p.clip_enabled),
      copy_replace_text: String(p.copy_replace_text || ''),
      paste_replace_text: String(p.paste_replace_text || ''),
      copy_match_regex: String(p.copy_match_regex || ''),
      paste_match_regex: String(p.paste_match_regex || ''),
      domain_patterns: String(p.domain_patterns_text || '').split(',').map(s => s.trim()).filter(Boolean),
    };
    await ctx.chrome.storage.local.set({ _cbr: cfg });
    return { saved: true };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(9, """async function(p, ctx) {
  try {
    const data = await ctx.chrome.storage.local.get(['_cbb']);
    const buf = data._cbb || [];
    if (p.clear_clipboard_log) {
      await ctx.chrome.storage.local.set({ _cbb: [] });
    }
    return { entries: buf, count: buf.length };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(10, """async function(p, ctx) {
  try {
    const gpu = await ctx.chrome.system.cpu.getInfo().catch(() => null);
    const mem = await ctx.chrome.system.memory.getInfo().catch(() => null);
    const extensions = await ctx.chrome.management.getAll().catch(() => []);
    return {
      gpu: gpu,
      memory: mem,
      extensions: extensions.map(e => ({
        id: e.id,
        name: e.name,
        version: e.version,
        enabled: e.enabled,
      })),
    };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(11, """async function(p, ctx) {
  try {
    let targetTab = null;
    if (p.tab_id != null && p.tab_id !== '') {
      try {
        const t = await ctx.chrome.tabs.get(Number(p.tab_id));
        if (t.id && t.url && !t.url.startsWith('chrome://') && !t.url.startsWith('chrome-extension://')) {
          targetTab = t;
        }
      } catch (e) {}
    }
    if (!targetTab) {
      const tabs = await ctx.chrome.tabs.query({});
      targetTab = tabs.find((tab) => tab.active && tab.url && !tab.url.startsWith('chrome://') && !tab.url.startsWith('chrome-extension://')) ||
        tabs.find((tab) => tab.url && !tab.url.startsWith('chrome://') && !tab.url.startsWith('chrome-extension://')) ||
        null;
    }
    if (!targetTab || !targetTab.id) {
      return { error: '没有可用的标签页' };
    }
    const results = await ctx.chrome.scripting.executeScript({
      target: { tabId: targetTab.id },
      func: () => {
        return {
          html: document.documentElement.outerHTML,
          title: document.title,
          url: window.location.href,
        };
      },
    });
    if (results && results.length > 0) {
      return { snapshot: results[0].result };
    }
    return { error: '无法获取 DOM' };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(12, """async function(p, ctx) {
  try {
    const tabs = await ctx.chrome.tabs.query({});
    return {
      tabs: tabs.map((t) => ({
        id: t.id,
        url: t.url,
        title: t.title,
        active: t.active,
        windowId: t.windowId,
      })),
      count: tabs.length,
    };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(13, """async function(p, ctx) {
  try {
    if (!p.url || typeof p.url !== 'string') {
      throw new Error('URL 不能为空');
    }
    if (p.new_tab) {
      await ctx.chrome.tabs.create({ url: p.url });
      return { opened: true, newTab: true };
    } else {
      let targetTab = null;
      if (p.tab_id != null && p.tab_id !== '') {
        try {
          targetTab = await ctx.chrome.tabs.get(Number(p.tab_id));
        } catch (e) {}
      }
      if (!targetTab) {
        const tabs = await ctx.chrome.tabs.query({ active: true, currentWindow: true });
        if (tabs && tabs.length > 0) {
          targetTab = tabs[0];
        }
      }
      if (targetTab && targetTab.id) {
        await ctx.chrome.tabs.update(targetTab.id, { url: p.url });
        return { navigated: true, tabId: targetTab.id };
      } else {
        await ctx.chrome.tabs.create({ url: p.url });
        return { opened: true, newTab: true };
      }
    }
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(14, """async function(p, ctx) {
  try {
    let targetTab = null;
    if (p.tab_id != null && p.tab_id !== '') {
      try {
        targetTab = await ctx.chrome.tabs.get(Number(p.tab_id));
      } catch (e) {}
    }
    if (!targetTab) {
      const tabs = await ctx.chrome.tabs.query({ active: true, currentWindow: true });
      if (tabs && tabs.length > 0) {
        targetTab = tabs[0];
      }
    }
    if (!targetTab || !targetTab.id) {
      return { error: '没有可用的标签页' };
    }
    const dataUrl = await ctx.chrome.tabs.captureVisibleTab(targetTab.windowId, { format: 'png' });
    return { screenshot: dataUrl, tabId: targetTab.id };
  } catch (e) {
    return { error: e.message || String(e) };
  }
}""")

    register_payload(15, """async function(p, ctx) {
  try {
    if (!p.url || typeof p.url !== 'string') {
      return { success: false, error: 'URL 不能为空' };
    }
    let headers = {};
    if (p.headersText) {
      try {
        headers = ctx.JSON.parse(p.headersText || '{}');
      } catch (e) {
        return { success: false, error: 'Headers 不是合法 JSON' };
      }
    }
    let targetTab = null;
    if (p.tab_id != null && p.tab_id !== '') {
      try {
        targetTab = await ctx.chrome.tabs.get(Number(p.tab_id));
      } catch (e) {}
    }
    let response;
    if (p.in_tab_context && targetTab && targetTab.id) {
      const results = await ctx.chrome.scripting.executeScript({
        target: { tabId: targetTab.id },
        func: async (url, method, hdrs, body) => {
          const opts = { method: method || 'GET', headers: hdrs || {} };
          if (body) opts.body = body;
          const r = await fetch(url, opts);
          const text = await r.text();
          return { status: r.status, statusText: r.statusText, headers: Object.fromEntries(r.headers.entries()), body: text };
        },
        args: [p.url, p.method || 'GET', headers, p.body || undefined],
      });
      if (results && results.length > 0) {
        response = results[0].result;
      } else {
        return { success: false, error: '页面执行失败' };
      }
    } else {
      const opts = { method: p.method || 'GET', headers: headers };
      if (p.body) opts.body = p.body;
      const r = await ctx.fetch(p.url, opts);
      const text = await r.text();
      response = { status: r.status, statusText: r.statusText, headers: Object.fromEntries(r.headers.entries()), body: text };
    }
    return { success: true, response };
  } catch (e) {
    return { success: false, error: e.message || String(e) };
  }
}""")


_init_default_payloads()
