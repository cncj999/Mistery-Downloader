// Mistery Downloader 接管扩展
// 作用:把浏览器里点下载的文件、以及右键的链接/媒体,转给本机 GUI 下载器
// 关键点:顺带把 Cookie 和 Referer 一起传过去 —— 登录后才给下载的资源全靠这个

const PORTS = [45871, 45872, 45873];   // 与 Python 端 PORTS 保持一致
let apiBase = null;

async function findApi() {
  if (apiBase) {
    try {
      // from=ext 让下载器知道"扩展真的在浏览器里跑起来了",界面会显示扩展在线
      const r = await fetch(apiBase + "/ping?from=ext", { cache: "no-store" });
      if (r.ok) return apiBase;
    } catch (e) { /* 掉线了,重新探测 */ }
    apiBase = null;
  }
  for (const p of PORTS) {
    try {
      const r = await fetch(`http://127.0.0.1:${p}/ping?from=ext`, { cache: "no-store" });
      if (r.ok) {
        apiBase = `http://127.0.0.1:${p}`;
        return apiBase;
      }
    } catch (e) { /* 该端口没起 */ }
  }
  return null;
}

async function cookieHeader(url) {
  try {
    const cs = await chrome.cookies.getAll({ url });
    if (!cs || !cs.length) return "";
    return cs.map(c => `${c.name}=${c.value}`).join("; ");
  } catch (e) {
    return "";
  }
}

function badge(text, color) {
  try {
    chrome.action.setBadgeText({ text });
    if (color) chrome.action.setBadgeBackgroundColor({ color });
  } catch (e) { /* 忽略 */ }
}

async function push(payload) {
  const base = await findApi();
  if (!base) {
    badge("!", "#b91c1c");
    return { ok: false, err: "下载器未运行或未开启接管" };
  }
  try {
    const body = {
      url: payload.url,
      referrer: payload.referrer || "",
      filename: payload.filename || "",
      ua: navigator.userAgent,
      cookie: await cookieHeader(payload.url)
    };
    const r = await fetch(base + "/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
    const j = await r.json();
    badge(j.ok ? "OK" : "!", j.ok ? "#15803d" : "#b91c1c");
    setTimeout(() => badge(""), 2500);
    return j;
  } catch (e) {
    badge("!", "#b91c1c");
    return { ok: false, err: String(e) };
  }
}

// ---------------- 右键菜单 ----------------
function buildMenus() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: "mistery-link",
      title: "用 Mistery 下载此链接",
      contexts: ["link", "video", "audio", "image"]
    });
    chrome.contextMenus.create({
      id: "mistery-page",
      title: "用 Mistery 下载当前页面",
      contexts: ["page"]
    });
  });
}

chrome.runtime.onInstalled.addListener(() => {
  buildMenus();
  findApi();          // 装好或更新时立刻报到,下载器界面会显示"扩展在线"
});
chrome.runtime.onStartup.addListener(() => {
  buildMenus();
  findApi();
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  let url = "";
  if (info.menuItemId === "mistery-link") {
    url = info.linkUrl || info.srcUrl || "";
  } else {
    url = (tab && tab.url) || "";
  }
  if (!url) return;
  await push({ url, referrer: (tab && tab.url) || "" });
});

// ---------------- 接管浏览器原生下载 ----------------
chrome.downloads.onCreated.addListener(async (item) => {
  const cfg = await chrome.storage.local.get({ intercept: true });
  if (!cfg.intercept) return;
  if (item.byExtensionId) return;                  // 别拦自己
  const u = item.url || "";
  if (!u || u.startsWith("blob:") || u.startsWith("data:")) return;
  if (item.state !== "in_progress") return;

  // 下载器没开就别取消,否则用户的文件就白丢了
  const base = await findApi();
  if (!base) {
    badge("!", "#b91c1c");
    return;
  }

  try {
    await chrome.downloads.cancel(item.id);
    await chrome.downloads.erase({ id: item.id });
  } catch (e) { /* 已经结束就算了 */ }

  await push({ url: u, referrer: item.referrer || "", filename: item.filename || "" });
});

// 供 popup 调用
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (msg && msg.type === "push") {
    push(msg.payload).then(reply);
    return true;
  }
  if (msg && msg.type === "status") {
    findApi().then(base => reply({ ok: !!base, base }));
    return true;
  }
});
