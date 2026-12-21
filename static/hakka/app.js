/* 客庄食光地圖｜苗栗縣  互動小功能（不需要任何套件） */
(function () {
  "use strict";

  // 手機選單
  var btn = document.querySelector(".menu-btn");
  var nav = document.getElementById("nav");
  if (btn && nav) {
    btn.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // 問答頁：點範例問題就填進輸入框並送出
  document.querySelectorAll("[data-ask]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      var input = document.querySelector(".chat-form input[name=question]");
      if (!input) return;
      input.value = chip.textContent.trim();
      input.form.submit();
    });
  });
  var log = document.querySelector(".chat-log");
  if (log) log.scrollTop = log.scrollHeight;

  // ---------------- 美食地圖 ----------------
  var svg = document.querySelector(".mlmap");
  if (!svg) return;

  var panel = document.querySelector(".map-panel");
  var pDefault = panel.querySelector(".panel-default");
  var pTown = panel.querySelector(".panel-town");
  var pTitle = panel.querySelector(".panel-title");
  var pNote = panel.querySelector(".panel-note");
  var pEmpty = panel.querySelector(".panel-empty");
  var cards = panel.querySelectorAll(".panel-cards .fcard");
  var tip = document.querySelector(".map-tip");
  var towns = svg.querySelectorAll(".town");
  var pins = svg.querySelectorAll(".pin");

  function townByShort(s) {
    for (var i = 0; i < towns.length; i++) {
      var t = towns[i];
      if (t.dataset.short === s || t.dataset.town === s || t.dataset.town.indexOf(s) === 0) return t;
    }
    return null;
  }

  function pick(short) {
    var t = townByShort(short);
    var full = t ? t.dataset.town : short;
    towns.forEach(function (x) { x.classList.toggle("sel", x === t); });
    pins.forEach(function (p) { p.classList.toggle("sel", p.dataset.short === short); });
    svg.classList.add("picking");
    var n = 0;
    cards.forEach(function (c) {
      var r = c.dataset.region || "";
      var hit = r === short || r === full || (r && full.indexOf(r) === 0);
      c.hidden = !hit;
      if (hit) n++;
    });
    pTitle.textContent = "📍 苗栗縣・" + full;
    pNote.textContent = t ? t.dataset.note : "";
    pEmpty.hidden = n > 0;
    pDefault.hidden = true;
    pTown.hidden = false;
    if (history.replaceState) history.replaceState(null, "", "#" + short);
    if (window.innerWidth < 900) panel.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function reset() {
    towns.forEach(function (x) { x.classList.remove("sel"); });
    pins.forEach(function (p) { p.classList.remove("sel"); });
    svg.classList.remove("picking");
    pDefault.hidden = false;
    pTown.hidden = true;
    if (history.replaceState) history.replaceState(null, "", location.pathname + location.search);
  }

  towns.forEach(function (t) {
    t.addEventListener("click", function () { pick(t.dataset.short); });
    t.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(t.dataset.short); } });
    t.addEventListener("mousemove", function (e) {
      if (!tip) return;
      var box = svg.parentNode.getBoundingClientRect();
      tip.hidden = false;
      tip.innerHTML = "<b>" + t.dataset.town + "</b>　" + t.dataset.note;
      tip.style.left = (e.clientX - box.left) + "px";
      tip.style.top = (e.clientY - box.top) + "px";
    });
    t.addEventListener("mouseleave", function () { if (tip) tip.hidden = true; });
  });
  pins.forEach(function (p) {
    p.addEventListener("click", function () { pick(p.dataset.short); });
    p.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(p.dataset.short); } });
  });
  panel.querySelectorAll("[data-pick]").forEach(function (b) {
    b.addEventListener("click", function () { pick(b.dataset.pick); });
  });
  var close = panel.querySelector(".panel-close");
  if (close) close.addEventListener("click", reset);

  if (location.hash.length > 1) {
    try { pick(decodeURIComponent(location.hash.slice(1))); } catch (e) { /* 忽略 */ }
  }

  // 插畫 / 真實地形 切換（真實地形用免費的 OpenTopoMap 底圖，第一次點才載入）
  var realReady = false;
  document.querySelectorAll(".map-tabs button").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".map-tabs button").forEach(function (x) {
        x.classList.toggle("on", x === b);
        x.setAttribute("aria-selected", x === b ? "true" : "false");
      });
      document.querySelectorAll(".map-view").forEach(function (v) {
        v.classList.toggle("on", v.classList.contains("view-" + b.dataset.view));
      });
      if (b.dataset.view === "real" && !realReady) initReal();
    });
  });

  function initReal() {
    var el = document.getElementById("realmap");
    if (!el || !window.L) {
      if (el) el.innerHTML = "<p style='padding:20px'>真實地形圖載入失敗，請確認網路連線後重新整理。</p>";
      return;
    }
    realReady = true;
    var map = L.map(el, { scrollWheelZoom: false }).setView([24.49, 120.93], 10);
    L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      maxZoom: 15,
      attribution: "© OpenStreetMap 貢獻者, SRTM | 樣式 © OpenTopoMap (CC-BY-SA)"
    }).addTo(map);
    var pts = [];
    try { pts = JSON.parse(el.dataset.points || "[]"); } catch (e) { pts = []; }
    var groups = {};
    pts.forEach(function (p) {
      var k = p.region_name;
      (groups[k] = groups[k] || { lat: p.lat, lng: p.lng, items: [] }).items.push(p);
    });
    Object.keys(groups).forEach(function (k) {
      var g = groups[k];
      var icon = L.divIcon({ className: "", html: "<span class='lf-pin'>📍 " + k + " ×" + g.items.length + "</span>", iconSize: null });
      var html = "<b>苗栗縣・" + k + "</b><br>" + g.items.map(function (i) {
        return "<a href='/foods/" + i.food_slug + "'>" + i.name + "</a>";
      }).join("<br>");
      L.marker([g.lat, g.lng], { icon: icon }).addTo(map).bindPopup(html);
    });
    setTimeout(function () { map.invalidateSize(); }, 50);
  }
})();
