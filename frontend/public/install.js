// SaleRadar: "Install app" banner + service worker register
(function () {
  try {
    if ("serviceWorker" in navigator && location.protocol === "https:") {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
  } catch (e) {}

  var KEY = "saleradar-install-dismissed";
  var DAYS14 = 14 * 24 * 3600 * 1000;
  function dismissedRecently() {
    try {
      var t = Number(localStorage.getItem(KEY) || 0);
      return t && Date.now() - t < DAYS14;
    } catch (e) { return false; }
  }
  function standalone() {
    return (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) || window.navigator.standalone === true;
  }
  // Banner sirf phone/tablet par (desktop par nahi)
  var isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || "") ||
    (window.matchMedia && window.matchMedia("(pointer: coarse) and (max-width: 900px)").matches);
  if (!isMobile) return;
  if (standalone() || dismissedRecently()) return;

  var deferred = null;
  function banner(text, actionLabel, onAction) {
    if (document.getElementById("saleradar-install")) return;
    var bar = document.createElement("div");
    bar.id = "saleradar-install";
    bar.style.cssText = "position:fixed;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom,0px));z-index:9999;" +
      "display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:14px;background:#1d1b19;color:#fff;" +
      "font:500 14px/1.35 system-ui,sans-serif;box-shadow:0 8px 28px rgba(0,0,0,.28)";
    var img = document.createElement("img");
    img.src = "/icons/icon-192.png"; img.alt = ""; img.width = 36; img.height = 36; img.style.borderRadius = "8px";
    var span = document.createElement("span");
    span.style.flex = "1"; span.textContent = text;
    bar.appendChild(img); bar.appendChild(span);
    if (actionLabel) {
      var go = document.createElement("button");
      go.textContent = actionLabel;
      go.style.cssText = "border:0;border-radius:10px;padding:8px 12px;background:#e4161f;color:#fff;font:700 13px system-ui,sans-serif;cursor:pointer";
      go.onclick = function () { onAction(); bar.remove(); };
      bar.appendChild(go);
    }
    var x = document.createElement("button");
    x.setAttribute("aria-label", "Close"); x.textContent = "×";
    x.style.cssText = "border:0;background:none;color:#fff;font-size:22px;line-height:1;cursor:pointer;padding:0 4px";
    x.onclick = function () {
      try { localStorage.setItem(KEY, String(Date.now())); } catch (e) {}
      bar.remove();
    };
    bar.appendChild(x);
    document.body.appendChild(bar);
  }

  // Android / desktop Chrome
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault();
    deferred = e;
    setTimeout(function () {
      banner("Install SaleRadar on your phone", "Install", function () {
        if (!deferred) return;
        deferred.prompt();
        deferred = null;
      });
    }, 3000);
  });

  // iPhone Safari: install ka button nahi hota, sirf hint
  var ua = navigator.userAgent || "";
  var isIos = /iPhone|iPad|iPod/i.test(ua);
  var isSafari = /Safari/i.test(ua) && !/CriOS|FxiOS|EdgiOS/i.test(ua);
  if (isIos && isSafari) {
    setTimeout(function () {
      banner("Install: tap Share, then Add to Home Screen", "", null);
    }, 3000);
  }
})();
