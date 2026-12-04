const dot = document.getElementById("dot");
const txt = document.getElementById("txt");
const msg = document.getElementById("msg");
const cb = document.getElementById("intercept");

function setStatus(ok, base) {
  dot.className = "dot " + (ok ? "on" : "off");
  txt.textContent = ok ? "已连接 · " + base.replace("http://", "") : "未连接(下载器没开)";
}

chrome.runtime.sendMessage({ type: "status" }, (r) => {
  setStatus(!!(r && r.ok), (r && r.base) || "");
});

chrome.storage.local.get({ intercept: true }, (cfg) => {
  cb.checked = !!cfg.intercept;
});
cb.addEventListener("change", () => {
  chrome.storage.local.set({ intercept: cb.checked });
  msg.textContent = cb.checked ? "已开启接管" : "已关闭接管";
});

document.getElementById("send").addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.url) {
    msg.textContent = "拿不到当前页面地址";
    return;
  }
  chrome.runtime.sendMessage(
    { type: "push", payload: { url: tab.url, referrer: tab.url } },
    (r) => {
      msg.textContent = r && r.ok ? "已发送到下载器" : "发送失败:" + ((r && r.err) || "");
    }
  );
});

document.getElementById("recheck").addEventListener("click", () => {
  msg.textContent = "重新检测…";
  chrome.runtime.sendMessage({ type: "status" }, (r) => {
    setStatus(!!(r && r.ok), (r && r.base) || "");
    msg.textContent = r && r.ok
      ? "连接正常,可以用了"
      : "没连上。先双击 启动下载器.bat,并勾上程序里的「浏览器接管」";
  });
});
