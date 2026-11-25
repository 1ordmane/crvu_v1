"""Предварительная оценка конфигуратора (app/static/js/stand-price.js).

Модуль — чистые функции без DOM, проверяется в Node без браузера на настоящих параметрах
из content/home.json (блок configurator → pricing) — предложения по ценам на согласование:
Эконом 25–30 тыс. ₽/м², Эксклюзив 35–55, Премиум 55–100+; до 20 м², остров, линейный Премиум,
второй этаж и срок меньше недели — индивидуальный расчёт, без суммы.
"""

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / "app" / "static" / "js" / "stand-price.js"
HOME = json.loads((ROOT / "content" / "home.json").read_text(encoding="utf-8"))
PRICING = next(s for s in HOME["sections"] if s.get("type") == "configurator")["pricing"]
NBSP = "\u00a0"
LINEAR, CORNER, PENINSULA, ISLAND = 1, 2, 3, 4          # открытые стороны

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="нужен Node.js")


def rounded(rub, step=10000):
    """Округление как Math.round в браузере: половина — вверх (round() в Python — к чётному)."""
    return math.floor(rub / step + 0.5) * step


def run(expression, pricing=PRICING):
    script = (f"const price = require({json.dumps(str(MODULE))}); const P = {json.dumps(pricing)};"
              f"process.stdout.write(JSON.stringify({expression}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20, check=True)
    return json.loads(out.stdout)


def est(area, sides=CORNER, level="economy", extras=(), pricing=PRICING):
    return run(f"price.estimate({{area: {area}, openSides: {sides}, level: {json.dumps(level)}, "
               f"extras: {json.dumps(list(extras))}}}, P)", pricing)


def test_config_holds_the_proposed_rates():
    rates = {lv["id"]: (lv["name"], lv["rate_min"], lv["rate_max"], lv.get("open_ended", False))
             for lv in PRICING["levels"]}
    assert rates == {"economy": ("Эконом", 25000, 30000, False), "exclusive": ("Эксклюзив", 35000, 55000, False),
                     "premium": ("Премиум", 55000, 100000, True)}
    assert PRICING["small_area"]["max"] == 20


@pytest.mark.parametrize("level, low, high", [("economy", 25000, 30000), ("exclusive", 35000, 55000),
                                              ("premium", 55000, 100000)])
def test_base_range_is_area_times_tier_rate(level, low, high):
    for area in (21, 36, 100, 300):
        r = est(area, CORNER, level)
        assert not r["individual"] and r["factor"] == 1
        assert r["totalMin"] == rounded(area * low)
        assert r["totalMax"] == rounded(area * high)
        assert (r["rateMin"], r["rateMax"]) == (low, high)          # без скидки за большую площадь


def test_corner_and_peninsula_use_one_and_linear_adds_ten_percent():
    for level in ("economy", "exclusive"):
        corner, peninsula, linear = (est(50, sides, level) for sides in (CORNER, PENINSULA, LINEAR))
        assert corner["totalMin"] == peninsula["totalMin"] and corner["totalMax"] == peninsula["totalMax"]
        assert linear["factor"] == 1.1
        assert linear["totalMin"] == rounded(50 * corner["rateMin"] * 1.1)
        assert linear["totalMax"] == rounded(50 * corner["rateMax"] * 1.1)


def test_premium_upper_bound_is_indicative():
    r = est(50, CORNER, "premium")
    assert r["openEnded"] and r["totalMax"] == 5000000
    assert run("price.formatRange(2750000, 5000000, true)") == f"2{NBSP}750{NBSP}000 – 5{NBSP}000{NBSP}000+{NBSP}₽"


@pytest.mark.parametrize("area, sides, level, extras, kind", [
    (20, CORNER, "economy", [], "small"),               # до 20 м² включительно
    (6, CORNER, "premium", [], "small"),
    (36, ISLAND, "economy", [], "layout"),               # коэффициент острова не утверждён
    (36, LINEAR, "premium", [], "layout"),               # +10 % для линейного Премиум не решён
    (36, CORNER, "economy", ["second_level"], "extras"),
    (36, CORNER, "exclusive", ["urgent_week"], "extras"),
])
def test_unresolved_cases_need_individual_estimate_and_show_no_total(area, sides, level, extras, kind):
    r = est(area, sides, level, extras)
    assert r["individual"] and kind in [x["kind"] for x in r["reasons"]]
    assert r["totalMin"] is None and r["totalMax"] is None and r["rateMin"] is None and r["rateMax"] is None


def test_no_price_step_or_extrapolation_below_the_threshold():
    # 20 м² — без суммы; 20,25 м² — по формуле; ниже порога формула не продолжается
    assert est(20)["totalMin"] is None and est(12)["totalMin"] is None
    assert est(20.25)["totalMin"] == rounded(20.25 * 25000)


def test_second_floor_does_not_double_the_area():
    r = est(60, CORNER, "economy", ["second_level"])
    assert r["area"] == 60 and r["individual"] and r["totalMin"] is None


def test_led_screen_adds_its_price_unless_included_in_the_package():
    base, led = est(36), est(36, extras=["led"])
    assert led["totalMin"] - base["totalMin"] == 100000 and led["totalMax"] - base["totalMax"] == 130000
    included = json.loads(json.dumps(PRICING))
    included["levels"][0]["includes"] = ["led"]
    r = est(36, extras=["led"], pricing=included)
    assert (r["totalMin"], r["totalMax"]) == (base["totalMin"], base["totalMax"])
    assert r["included"] == ["LED-экран 3 × 2 м"]


def test_suspension_points_are_priced_per_point_and_not_added_to_total():
    base, r = est(36), est(36, extras=["suspended"])
    assert (r["totalMin"], r["totalMax"]) == (base["totalMin"], base["totalMax"]) and not r["individual"]
    assert r["info"] == [{"name": "Подвесные точки", "min": 25000, "max": 150000, "unit": "за точку",
                          "note": next(e["note"] for e in PRICING["extras"] if e["id"] == "suspended")}]


def test_no_automatic_urgency_surcharge():
    assert not [e for e in PRICING["extras"] if e.get("kind") in ("percent", "urgent")]
    assert {e["id"]: e["kind"] for e in PRICING["extras"]}["urgent_week"] == "individual"


def test_duplicate_or_unknown_extras_count_once():
    assert est(36, extras=["led", "led", "nope"]) == est(36, extras=["led"])


@pytest.mark.parametrize("area", ["0", "-5", "NaN", "Infinity", "null", "'36'"])
def test_invalid_area_gives_no_estimate(area):
    assert run(f"price.estimate({{area: {area}, openSides: 2, level: 'economy', extras: []}}, P)") is None


def test_unknown_level_and_sides_fall_back_to_defaults():
    # Неизвестный уровень — первый (Эконом); неизвестное число сторон — как «1» (линейный)
    assert est(36, sides=9, level="gold") == est(36, sides=LINEAR, level="economy")


def test_totals_are_rounded():
    for area in (20.5, 36, 99.75, 300):
        r = est(area, LINEAR, "exclusive")
        assert r["totalMin"] % 10000 == 0 and r["totalMax"] % 10000 == 0 and r["rateMin"] % 100 == 0


def test_rub_format_uses_russian_grouping():
    assert NBSP == "\xa0"                              # неразрывный: сумма не переносится посреди числа
    assert run("price.formatRub(1450000)") == f"1{NBSP}450{NBSP}000{NBSP}₽"
    assert run("price.formatRange(1450000, 1870000)") == f"1{NBSP}450{NBSP}000 – 1{NBSP}870{NBSP}000{NBSP}₽"


def test_broken_pricing_gives_no_estimate():
    broken_sides = {**PRICING, "open_sides": {"2": {"factor": 0}}}
    for broken in ({}, {"levels": []}, {**PRICING, "levels": [{"id": "x", "rate_min": 5, "rate_max": 1}]}, broken_sides):
        assert run("price.estimate({area: 36, openSides: 2, level: 'economy', extras: []}, P)", broken) is None


def test_module_never_mentions_vat_or_turnkey():
    source = MODULE.read_text(encoding="utf-8").lower()
    assert "ндс" not in source and "под ключ" not in source
