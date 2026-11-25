"use strict";

/* Предварительная оценка стоимости для конфигуратора — единственное место, где считается цена.
   Только чистые функции без DOM: их использует main.js и проверяет tests/test_stand_price.py в Node.
   Числа — не здесь, а в content/home.json → блок configurator → pricing (описание — content/README.md).
   Это предложение на согласование, а не прайс: всё, что в нём не решено, — «индивидуальный расчёт»,
   а не подобранное число.

   Расчёт (S — площадь, м²), только при S > small_area.max:
     диапазон за м²   уровень.rate_min … уровень.rate_max (без скидки за большую площадь);
     конфигурация     × open_sides[число открытых сторон].factor (линейный +10 % и т. п.);
     итог             S × ставка × коэффициент + опции kind "fixed" (LED-экран за штуку),
                      если опция не входит в пакет уровня (level.includes), округление до pricing.round ₽.
   Индивидуальный расчёт (итога нет) — если площадь ≤ small_area.max, коэффициент конфигурации не
   утверждён (individual: true или уровень в individual_levels), выбрана опция kind "individual"
   (второй этаж, срок меньше недели). Опции kind "info" (подвесные точки — цена за точку) в итог не
   входят: их цена показывается отдельно. У уровня с open_ended верхняя граница ориентировочная —
   итог может быть выше. */

(function (root) {
  const RATE_STEP = 100;
  // Неразрывный пробел: сумма не переносится посреди числа
  const NBSP = "\u00a0";

  function positive(n) {
    return typeof n === "number" && isFinite(n) && n > 0;
  }

  function nonNegative(n) {
    return typeof n === "number" && isFinite(n) && n >= 0;
  }

  function roundTo(n, step) {
    return Math.round(n / step) * step;
  }

  function validLevels(p) {
    return (Array.isArray(p.levels) ? p.levels : [])
      .filter((l) => l && positive(l.rate_min) && positive(l.rate_max) && l.rate_max >= l.rate_min);
  }

  // Оценка по выбору в конфигураторе: input = {area, openSides, level (id), extras: [id…]}.
  // Неизвестный уровень — первый из списка, неизвестное число сторон — 1, неизвестные
  // и повторные опции не считаются. null — площадь или параметры цены неверны.
  function estimate(input, pricing) {
    const p = pricing || {};
    const s = input || {};
    const levels = validLevels(p);
    if (!positive(s.area) || !levels.length) return null;

    const level = levels.find((l) => l.id === s.level) || levels[0];
    const sides = p.open_sides || {};
    const layout = sides[String(s.openSides)] || sides["1"] || {};
    const wanted = Array.isArray(s.extras) ? s.extras : [];
    const extras = (Array.isArray(p.extras) ? p.extras : []).filter((e) => e && wanted.includes(e.id));
    const included = Array.isArray(level.includes) ? level.includes : [];

    // Что требует индивидуального расчёта и почему
    const reasons = [];
    const small = p.small_area || {};
    if (positive(small.max) && s.area <= small.max) reasons.push({ kind: "small", max: small.max });
    const layoutIndividual = layout.individual === true ||
      (Array.isArray(layout.individual_levels) && layout.individual_levels.includes(level.id));
    if (layoutIndividual) reasons.push({ kind: "layout" });
    if (!layoutIndividual && !positive(layout.factor)) return null;
    const individualExtras = extras.filter((e) => e.kind === "individual").map((e) => e.name);
    if (individualExtras.length) reasons.push({ kind: "extras", names: individualExtras });

    const fixed = extras.filter((e) => e.kind === "fixed" && nonNegative(e.min) && e.max >= e.min);
    const info = extras.filter((e) => e.kind === "info" && nonNegative(e.min) && e.max >= e.min)
      .map((e) => ({ name: e.name, min: e.min, max: e.max, unit: e.unit || "", note: e.note || "" }));
    const result = {
      area: s.area,
      level: level.name,
      extras: extras.map((e) => e.name),
      included: fixed.filter((e) => included.includes(e.id)).map((e) => e.name),
      info,
      individual: reasons.length > 0,
      reasons,
      openEnded: Boolean(level.open_ended),
      factor: layoutIndividual ? null : layout.factor,
      rateMin: null,
      rateMax: null,
      totalMin: null,
      totalMax: null,
    };
    if (result.individual) return result;

    const step = positive(p.round) ? p.round : 10000;
    let low = s.area * level.rate_min * layout.factor;
    let high = s.area * level.rate_max * layout.factor;
    result.rateMin = roundTo(level.rate_min * layout.factor, RATE_STEP);
    result.rateMax = roundTo(level.rate_max * layout.factor, RATE_STEP);
    fixed.filter((e) => !included.includes(e.id)).forEach((e) => { low += e.min; high += e.max; });
    result.totalMin = roundTo(low, step);
    result.totalMax = Math.max(result.totalMin, roundTo(high, step));
    return result;
  }

  // 1450000 → «1 450 000 ₽» с неразрывными пробелами, как принято в русском тексте
  function formatRub(n) {
    return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, NBSP) + NBSP + "₽";
  }

  // Диапазон «1 450 000 – 1 870 000 ₽»; open — верхняя граница ориентировочная: «… – 10 000 000+ ₽»
  function formatRange(min, max, open) {
    if (max === null || max === undefined) return "от " + formatRub(min);
    const top = formatRub(max);
    return formatRub(min).replace(NBSP + "₽", "") + " – " + (open ? top.replace(NBSP + "₽", "+" + NBSP + "₽") : top);
  }

  const api = { estimate, formatRub, formatRange };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.CRVUStandPrice = api;
})(typeof window === "undefined" ? globalThis : window);
