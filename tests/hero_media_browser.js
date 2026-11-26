"use strict";

/* Видео первого экрана в настоящем Chrome — для tests/test_hero_media.py.

   Сборка стенда (assembly.mp4, ≈3 с) один раз → петля готового стенда (pre-video.mp4) с совпадающего кадра.
   Chrome без окна управляется по DevTools Protocol через встроенный в Node WebSocket (Node 22+);
   зависимостей нет. Запуск: node hero_media_browser.js <адрес сайта> <порт DevTools> [папка для снимков].
   Результат — одна строка JSON в stdout: значения шагов сценария, проверяет их pytest. */

const fs = require("fs");
const path = require("path");
const [base, port, shots] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Журнал событий видео — ставится до загрузки страницы (перехват на document, фаза захвата)
const PROBE = `(() => {
  const log = window.__hero = { assemblyPlays: 0, assemblyStart: null, assemblyAt: null, loopStart: null, loopWraps: 0, lastLoop: 0, swap: null };
  const is = (el, attr) => el && el.hasAttribute && el.hasAttribute(attr);
  document.addEventListener("playing", (e) => {
    if (is(e.target, "data-hero-assembly")) { log.assemblyPlays++; if (log.assemblyStart === null) { log.assemblyStart = e.target.currentTime; log.assemblyAt = performance.now(); } }
    if (is(e.target, "data-hero-loop") && log.loopStart === null) log.loopStart = e.target.currentTime;
  }, true);
  document.addEventListener("timeupdate", (e) => {
    if (!is(e.target, "data-hero-loop")) return;
    if (e.target.currentTime < log.lastLoop - 1) log.loopWraps++;
    log.lastLoop = e.target.currentTime;
  }, true);
  document.addEventListener("DOMContentLoaded", () => {
    const media = document.querySelector("[data-hero-media]");
    if (!media) return;
    new MutationObserver(() => {
      if (log.swap || media.dataset.stage !== "loop") return;
      const a = media.querySelector("[data-hero-assembly]"), l = media.querySelector("[data-hero-loop]");
      log.swap = { at: performance.now(), assemblyT: a.currentTime, duration: a.duration, ended: a.ended, loopT: l.currentTime, loopPaused: l.paused,
                   assembling: media.classList.contains("is-assembling") };
    }).observe(media, { attributes: true });
  });
})();`;

(async () => {
  const page = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));
  let id = 0;
  const pending = {};
  const errors = [];
  let requests = [];
  ws.addEventListener("message", (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pending[m.id]) { pending[m.id](m); delete pending[m.id]; }
    if (m.method === "Runtime.exceptionThrown") {
      const d = m.params.exceptionDetails;
      errors.push(d.exception ? d.exception.description : d.text);
    }
    if (m.method === "Network.requestWillBeSent") requests.push(m.params.request.url);
  });
  function send(method, params = {}) {
    return new Promise((r) => { pending[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
  }
  async function js(expr) {
    const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.result.exceptionDetails) throw new Error(expr.slice(0, 100) + " :: " + JSON.stringify(r.result.exceptionDetails).slice(0, 300));
    return r.result.result.value;
  }
  async function until(expr, ms = 15000) {
    for (let t = 0; t < ms; t += 100) {
      if (await js(expr)) return true;
      await sleep(100);
    }
    return false;
  }
  async function open(width, height, mobile, motion = "no-preference") {
    await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile });
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: motion }] });
    requests = [];
    await send("Page.navigate", { url: base + "/" });
    await sleep(300);
    await until("document.readyState === 'complete'");
  }
  async function shot(name) {
    if (!shots) return;
    const r = await send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(shots, name + ".png"), Buffer.from(r.result.data, "base64"));
  }

  const M = "document.querySelector('[data-hero-media]')";
  const A = "document.querySelector('[data-hero-assembly]')";
  const L = "document.querySelector('[data-hero-loop]')";
  const state = () => js(`({ stage: ${M}.dataset.stage || null, assembling: ${M}.classList.contains('is-assembling'),
    assemblyVisible: getComputedStyle(${A}).visibility, loopVisible: getComputedStyle(${L}).visibility,
    assemblyT: ${A}.currentTime, assemblyPaused: ${A}.paused, loopT: ${L}.currentTime, loopPaused: ${L}.paused,
    assemblySrc: ${A}.getAttribute('src'), loopSrc: ${L}.getAttribute('src'), log: window.__hero || null })`);
  const mp4 = () => requests.filter((u) => /\.mp4(#|$)/.test(u)).map((u) => u.replace(/^.*\/static\/video\//, ""));

  const out = {};
  for (const domain of ["Page", "Runtime", "Network"]) await send(domain + ".enable");
  const probe = await send("Page.addScriptToEvaluateOnNewDocument", { source: PROBE });

  // Компьютер: сразу — сборка (видна, играет с начала, без звука, без кнопок)
  await open(1440, 900, false);
  out.assembly_plays = await until(`!${A}.paused && ${A}.currentTime > 0.5`, 15000);
  out.flags = await js(`[${A}.muted, ${A}.playsInline, ${A}.controls, ${A}.loop, ${L}.muted, ${L}.playsInline, ${L}.loop]`);
  out.start = await state();
  await until(`${A}.currentTime > 1`, 10000);
  await shot("desktop-assembly");

  // Прокрутка вниз и обратно, смена размера окна — сборка не начинается заново и доигрывает
  const before = await js(`${A}.currentTime`);
  await js("scrollTo(0, innerHeight * 1.5); dispatchEvent(new Event('resize')); true");
  await sleep(400);
  await js("scrollTo(0, 0); true");
  await sleep(300);
  out.after_interaction = await state();
  out.assembly_continued = out.after_interaction.assemblyT > before;

  // Конец сборки → петля: склейка с кадра ≈ 3 с петли, сборка скрыта, петля играет по кругу
  out.swapped = await until(`${M}.dataset.stage === 'loop'`, 15000);
  await sleep(300);
  out.loop = await state();
  out.assembly_wall = (out.loop.log.swap.at - out.loop.log.assemblyAt) / 1000;
  await shot("desktop-loop");
  await sleep(6800);                                       // петля 6,2 с: от 0,1 с — до круга и дальше
  out.loop_later = await state();

  // Прокрутка вниз — петля остаётся фоном (слой неподвижен, на экране) и играет; сборка не повторяется
  await js("scrollTo(0, innerHeight * 2); true");
  await sleep(700);
  out.away_paused = await js(`${L}.paused`);
  out.away_fixed = await js(`(() => { const r = ${M}.getBoundingClientRect(); return r.top === 0 && r.height === innerHeight; })()`);
  await shot("desktop-scrolled");
  await js("scrollTo(0, 0); true");
  await sleep(700);
  out.back = await state();
  out.page_fits = await js("document.documentElement.scrollWidth <= innerWidth");
  out.desktop_requests = mp4();
  await js("scrollTo(0, innerHeight * 0.9); true");
  await sleep(600);
  await shot("desktop-below-hero");
  await js("scrollTo(0, document.documentElement.scrollHeight); true");
  await sleep(800);
  await shot("desktop-footer");

  // Телефон: видео под шапкой, стенд целиком на экране, без горизонтальной прокрутки; та же последовательность
  await open(390, 844, true);
  out.phone_assembly = await until(`!${A}.paused && ${A}.currentTime > 0.5`, 15000);
  out.phone_box = await js(`(() => { const r = ${A}.getBoundingClientRect(); const h = document.querySelector('[data-header]').getBoundingClientRect();
    const t = document.querySelector('.hero-title').getBoundingClientRect();
    return { top: Math.round(r.top), bottom: Math.round(r.bottom), header: Math.round(h.bottom), title: Math.round(t.top),
             standLeft: Math.round(r.left + r.width * 0.46), standRight: Math.round(r.right - r.width * 0.06) } })()`);
  out.phone_fits = await js("document.documentElement.scrollWidth <= innerWidth");
  await until(`${A}.currentTime > 1`, 10000);
  await shot("phone-assembly");
  out.phone_swapped = await until(`${M}.dataset.stage === 'loop'`, 15000);
  await sleep(500);
  out.phone_loop = await state();
  await shot("phone-loop");

  // Уменьшение движения: видео не грузится, виден постер петли — готовый стенд
  await open(1440, 900, false, "reduce");
  await sleep(1000);
  out.reduced = await state();
  out.reduced_requests = mp4();
  await shot("desktop-reduced-motion");

  // Браузер запретил автозапуск: сразу постер петли, сборка скрыта
  const block = await send("Page.addScriptToEvaluateOnNewDocument", {
    source: "HTMLMediaElement.prototype.play = function () { return Promise.reject(new DOMException('blocked', 'NotAllowedError')); };" });
  await open(1440, 900, false);
  await sleep(1000);
  out.blocked = await state();
  await send("Page.removeScriptToEvaluateOnNewDocument", { identifier: block.result.identifier });

  // Без JavaScript: постер петли, сборка скрыта, файлы не грузятся
  await send("Page.removeScriptToEvaluateOnNewDocument", { identifier: probe.result.identifier });
  await send("Emulation.setScriptExecutionDisabled", { value: true });
  await open(390, 844, true);
  await sleep(800);
  await send("Emulation.setScriptExecutionDisabled", { value: false });
  out.nojs = await js(`({ assemblyVisible: getComputedStyle(${A}).visibility, loopVisible: getComputedStyle(${L}).visibility,
    poster: ${L}.getAttribute('poster'), src: ${A}.hasAttribute('src') || ${L}.hasAttribute('src') })`);
  out.nojs_requests = mp4();
  await shot("phone-no-js");

  out.errors = errors;
  process.stdout.write(JSON.stringify(out) + "\n");
  ws.close();
  process.exit(0);
})().catch((err) => {
  process.stderr.write(String(err && err.stack || err) + "\n");
  process.exit(1);
});
