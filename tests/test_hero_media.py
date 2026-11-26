"""Видео первого экрана главной: сборка стенда, затем петля готового стенда.

1) assembly.mp4 — сборка ≈3 с: пустой зал → готовый стенд, в ровном темпе (сделана из исходника video.mp4:
   медленные места ускорены сильнее); 2) pre-video.mp4 — готовый стенд по кругу, двигаются только экраны.
   Последний кадр сборки совпадает с кадром петли 0,07 с — петля продолжает с 0,1 с. Сборка — один раз за
   загрузку страницы; без JavaScript, при уменьшении движения, «экономии трафика» и запрете автозапуска —
   постер петли (готовый стенд). Сценарий в Chrome — tests/hero_media_browser.js (нет Chrome или
   Node 22+ — пропускается).
"""

import json
import re
import struct
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import urlopen

import pytest
from werkzeug.serving import make_server

from app import create_app
from tests.test_video_editor_browser import CHROME, free_port, node_has_websocket

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static"
CSS = (STATIC / "css" / "style.css").read_text(encoding="utf-8")
JS = (STATIC / "js" / "main.js").read_text(encoding="utf-8")
SCRIPT = Path(__file__).resolve().parent / "hero_media_browser.js"


@pytest.fixture
def home(make_content):
    app = create_app({"TESTING": True, "CONTENT_DIR": str(make_content())})
    return app.test_client().get("/").get_data(as_text=True)


def tag(html, attr):
    return re.search(rf"<video [^>]*{attr}[^>]*>", html).group(0)


def test_both_clips_sit_in_the_hero_and_are_decorative(home):
    hero = re.search(r'<section class="hero".*?</section>', home, re.S).group(0)
    media = re.search(r'<div class="hero-media" aria-hidden="true" data-hero-media>.*?</div>', hero, re.S).group(0)
    # Петля под сборкой (сборка — последней, сверху), текст первого экрана — после видео
    assert media.index("data-hero-loop") < media.index("data-hero-assembly")
    assert hero.index("data-hero-media") < hero.index('class="hero-copy"')
    for attr, extra in (("data-hero-assembly", ()), ("data-hero-loop", ("loop",))):
        video = tag(home, attr)
        for flag in ("muted", "playsinline", 'preload="none"', 'tabindex="-1"', "disablepictureinpicture",
                     "disableremoteplayback", *extra):
            assert re.search(rf"\s{flag}[\s>]", video), (attr, flag)
        # Файл подставляет main.js: без него, при уменьшении движения и «экономии трафика» видео не грузятся
        assert "controls" not in video and " src=" not in video and "autoplay" not in video
    assembly, loop = tag(home, "data-hero-assembly"), tag(home, "data-hero-loop")
    assert " loop" not in assembly
    assert 'data-src="/static/video/assembly.mp4"' in assembly and "data-start" not in assembly
    assert 'poster="/static/video/assembly-poster.webp"' in assembly
    assert 'data-src="/static/video/pre-video.mp4"' in loop and 'data-start="0.1"' in loop
    assert 'poster="/static/video/pre-video-poster.webp"' in loop


def test_videos_and_posters_are_static_assets():
    for name in ("assembly.mp4", "pre-video.mp4"):
        with (STATIC / "video" / name).open("rb") as f:
            assert f.read(12)[4:8] == b"ftyp", name                                # MP4
        assert (STATIC / "video" / name).stat().st_size < 15 * 1024 * 1024, name
    for name in ("assembly-poster.webp", "pre-video-poster.webp"):
        with (STATIC / "video" / name).open("rb") as f:
            head = f.read(12)
        assert head[:4] == b"RIFF" and head[8:] == b"WEBP", name


def mp4_duration(path):
    """Длительность MP4 по атомам moov/mvhd (без ffmpeg)."""
    data = path.read_bytes()
    i = data.index(b"mvhd")
    version = data[i + 4]
    if version == 1:
        scale, duration = struct.unpack(">IQ", data[i + 24:i + 36])
    else:
        scale, duration = struct.unpack(">II", data[i + 16:i + 24])
    return duration / scale


def test_assembly_is_brisk_and_the_loop_is_unchanged():
    # Сборка целиком — около 3 с (исходник video.mp4 шёл 10 с, из них 3 с — та же петля)
    assert 2.5 <= mp4_duration(STATIC / "video" / "assembly.mp4") <= 3.5
    assert mp4_duration(STATIC / "video" / "pre-video.mp4") == pytest.approx(6.2, abs=0.05)


def test_assembly_is_shown_only_while_assembling_and_both_share_one_frame():
    video = re.search(r"^\.hero-video \{(.*?)^\}", CSS, re.S | re.M).group(1)
    for prop in ("position: absolute;", "top: 0;", "right: 0;", "width: 100%;", "height: min(100%, 91.5vw);",
                 "object-fit: cover;", "object-position: 100% 50%;"):
        assert prop in video, prop
    # Без класса этапа (нет JS, уменьшение движения, запрет автозапуска) виден постер петли
    assert "visibility: hidden;" in re.search(r"^\.hero-video-assembly \{(.*?)^\}", CSS, re.S | re.M).group(1)
    assert ".hero-media.is-assembling .hero-video-assembly {\n  visibility: visible;" in CSS
    # Смена этапа мгновенная: без переходов прозрачности (кадры на стыке совпадают)
    assert "transition" not in video and "opacity" not in video


def test_script_plays_assembly_once_then_continues_into_the_loop():
    block = JS[JS.index("function initHeroMedia()"):JS.index("function initHeader()")]
    # Один раз за загрузку: повторный вызов ничего не перезапускает
    assert "if (!media || media.dataset.stage) return;" in block
    # Уменьшение движения и «экономия трафика» — без видео
    assert "reduceMotion" in block and "navigator.connection.saveData" in block
    # Конец сборки → петля; сборка скрывается, только когда петля заиграла (или не смогла)
    assert 'assembly.addEventListener("ended", toLoop, { once: true });' in block
    assert 'loop.addEventListener("playing", showLoop, { once: true });' in block
    assert "play(assembly, toLoop);" in block and "play(loop, showLoop);" in block
    # Петля грузится, пока играет сборка; на паузе вне экрана
    assert 'assembly.addEventListener("playing", () => source(loop), { once: true });' in block
    assert "IntersectionObserver" in block and "loop.pause()" in block
    # Сборка назад не возвращается: в коде нет перемотки сборки к началу и повторного запуска
    assert "assembly.currentTime = 0" not in block and "assembly.load()" not in block
    assert "initHeroMedia();" in JS


@pytest.fixture
def site_and_chrome(make_content, tmp_path):
    app = create_app({"TESTING": True, "CONTENT_DIR": str(make_content())})
    server = make_server("127.0.0.1", free_port(), app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    devtools = free_port()
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={devtools}",
                               f"--user-data-dir={tmp_path / 'chrome'}", "--no-first-run", "--no-default-browser-check",
                               "--autoplay-policy=no-user-gesture-required", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urlopen(f"http://127.0.0.1:{devtools}/json/version", timeout=1)
                break
            except OSError:
                time.sleep(0.25)
        yield f"http://127.0.0.1:{server.server_port}", devtools
    finally:
        chrome.terminate()
        chrome.wait(timeout=10)
        server.shutdown()


@pytest.mark.skipif(not (CHROME and node_has_websocket()), reason="нужны Chrome и Node 22+ (встроенный WebSocket)")
def test_sequence_in_a_real_browser(site_and_chrome):
    base, devtools = site_and_chrome
    run = subprocess.run(["node", str(SCRIPT), base, str(devtools)], capture_output=True, text=True, timeout=180)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout.strip().splitlines()[-1])

    # Сразу — сборка: видна, играет с начала, без звука и кнопок
    start = out["start"]
    assert out["assembly_plays"] and start["stage"] == "assembly" and start["assemblyVisible"] == "visible"
    assert out["flags"] == [True, True, False, False, True, True, True]
    assert 0 <= start["log"]["assemblyStart"] < 0.2
    # Петля подгружена заранее и ждёт на кадре 0,1 с
    assert start["loopSrc"] == "/static/video/pre-video.mp4" and start["loopPaused"]

    # Прокрутка и смена размера окна сборку не перезапускают
    assert out["assembly_continued"] and out["after_interaction"]["log"]["assemblyPlays"] == 1

    # Склейка: сборка (≈3 с) доиграла до конца, петля заиграла с ≈ 0,1 с, и только тогда сборка скрыта
    swap = out["loop"]["log"]["swap"]
    assert out["swapped"] and swap["ended"] and swap["assemblyT"] == pytest.approx(swap["duration"], abs=0.05)
    assert 2.5 <= swap["duration"] <= 3.5
    assert 0.05 <= swap["loopT"] < 0.4 and not swap["loopPaused"]
    # Вся сборка на странице — около 3 с от начала показа до петли, без пауз
    assert 2.5 <= out["assembly_wall"] <= 4.0
    assert out["loop"]["assemblyVisible"] == "hidden" and out["loop"]["loopVisible"] == "visible"
    # Петля по кругу; сборка не повторяется
    later = out["loop_later"]
    assert later["log"]["loopWraps"] >= 1 and not later["loopPaused"] and later["stage"] == "loop"
    assert later["log"]["assemblyPlays"] == 1 and later["assemblyPaused"]
    # Первый экран ушёл — петля на паузе; вернулся — играет дальше, сборка по-прежнему скрыта
    back = out["back"]
    assert out["away_paused"] and not back["loopPaused"] and back["assemblyVisible"] == "hidden"
    assert back["log"]["assemblyPlays"] == 1 and out["page_fits"]
    # Каждый файл — один ролик, других видео страница не грузит
    assert set(out["desktop_requests"]) == {"assembly.mp4", "pre-video.mp4"}

    # Телефон: видео под шапкой, стенд целиком на экране, без горизонтальной прокрутки; та же последовательность
    box = out["phone_box"]
    assert out["phone_assembly"] and box["top"] >= box["header"] - 1
    assert 0 <= box["standLeft"] and box["standRight"] <= 390 and out["phone_fits"]
    assert out["phone_swapped"] and not out["phone_loop"]["loopPaused"]
    assert out["phone_loop"]["assemblyVisible"] == "hidden" and out["phone_loop"]["log"]["assemblyPlays"] == 1

    # Уменьшение движения: видео не грузятся, виден постер петли — готовый стенд
    reduced = out["reduced"]
    assert reduced["assemblySrc"] is None and reduced["loopSrc"] is None and out["reduced_requests"] == []
    assert reduced["assemblyVisible"] == "hidden" and reduced["loopVisible"] == "visible"
    # Автозапуск запрещён: сразу этап петли, сборка скрыта
    blocked = out["blocked"]
    assert blocked["stage"] == "loop" and blocked["assemblyVisible"] == "hidden" and blocked["loopVisible"] == "visible"
    # Без JavaScript: постер петли, файлы не грузятся
    assert out["nojs"] == {"assemblyVisible": "hidden", "loopVisible": "visible",
                           "poster": "/static/video/pre-video-poster.webp", "src": False}
    assert out["nojs_requests"] == []
    assert out["errors"] == []
