"""Логотипы клиентов в блоке «Нам доверяют свои проекты» (home.json → reviews → clients).

Файлы — официальные логотипы без изменений в static/img/clients/ (источники — SOURCES.md там же).
Справа от заголовка на компьютере, под ним на узком экране; запись без logo — заглушка, на сайте её нет.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from app import create_app
from app.content import validate_content
from app.portfolio import placeholder_notes
from app.content import load_content
from tests.test_reviews import with_reviews

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static"
LOGOS = STATIC / "img" / "clients"
CSS = (STATIC / "css" / "style.css").read_text(encoding="utf-8")
WORKING = json.loads((ROOT / "content" / "home.json").read_text(encoding="utf-8"))
CLIENTS = next(s for s in WORKING["sections"] if s.get("type") == "reviews")["clients"]


def with_clients(content_dir, clients=CLIENTS):
    path = content_dir / "home.json"
    home = json.loads(path.read_text(encoding="utf-8"))
    next(s for s in home["sections"] if s.get("type") == "reviews")["clients"] = clients
    path.write_text(json.dumps(home, ensure_ascii=False), encoding="utf-8")


def head_of(html):
    return re.search(r'<div class="reviews-head[^"]*">.*?</ul>\s*</div>', html, re.S).group(0)


@pytest.fixture
def content_dir(make_content):
    content = make_content()
    with_reviews(content)
    with_clients(content)
    return content


def page(content_dir, **config):
    app = create_app({"TESTING": True, "CONTENT_DIR": str(content_dir), **config})
    return app.test_client().get("/").get_data(as_text=True)


def test_working_content_lists_the_requested_clients():
    assert [c["name"] for c in CLIENTS] == ["Avito Auto", "Мираторг", "ИНТЭК", "ALCOPACK", "EvroPac",
                                            "DECOMASTER", "NORGAU", "UMG"]
    assert "logo" not in CLIENTS[0]                                  # официальный логотип не найден


def test_logo_files_are_local_and_recorded_with_sources():
    sources = (LOGOS / "SOURCES.md").read_text(encoding="utf-8")
    for c in CLIENTS:
        if not c.get("logo"):
            assert c["name"] in sources                              # заглушка описана
            continue
        file = STATIC / c["logo"].removeprefix("static/")
        assert c["logo"].startswith("static/img/clients/") and file.is_file()
        row = next(line for line in sources.splitlines() if line.startswith(f"| `{file.name}`"))
        assert re.search(r"\| https://\S+ \|", row), row                # адрес, откуда взят файл
        assert hashlib.sha256(file.read_bytes()).hexdigest() in row     # файл не менялся


def test_logos_sit_beside_the_heading_with_names_sizes_and_shapes(content_dir):
    head = head_of(page(content_dir))
    assert 'class="reviews-head has-clients"' in head
    assert head.index('class="section-head"') < head.index('class="client-logos"')
    items = re.findall(r'<li class="client-logo([^"]*)"><img src="([^"]+)" alt="([^"]+)" width="(\d+)" height="(\d+)"', head)
    assert [alt for _, _, alt, _, _ in items] == [c["name"] for c in CLIENTS if c.get("logo")]
    assert all(src.startswith("/static/img/clients/") for _, src, _, _, _ in items)
    shapes = {alt: cls.split() for cls, _, alt, _, _ in items}
    assert shapes["Мираторг"] == ["is-compact"] and shapes["UMG"] == ["is-long", "is-wide"]
    assert "is-dark" in shapes["ALCOPACK"]                          # светлый логотип — на тёмной плашке
    sizes = {alt: (int(w), int(h)) for _, _, alt, w, h in items}
    assert sizes["Мираторг"] == (540, 248) and sizes["UMG"] == (476, 52) and sizes["ИНТЭК"] == (760, 104)
    assert "Avito Auto" not in head and "data-placeholder" not in head


def test_placeholder_is_visible_only_in_preview_mode(content_dir):
    head = head_of(page(content_dir, SHOW_PLACEHOLDERS=True))
    assert '<li class="client-logo is-placeholder" data-placeholder>Avito Auto: логотип не задан</li>' in head
    notes = placeholder_notes(load_content(content_dir), content_dir, STATIC)
    assert "home.json, блок «reviews»: логотип «Avito Auto» не задан" in notes


def test_without_clients_the_heading_stays_as_before(make_content):
    content = make_content()
    with_reviews(content)
    html = page(content)
    assert '<div class="reviews-head">' in html and "client-logos" not in html


def test_video_cards_and_copy_are_unchanged(content_dir):
    html = page(content_dir)
    reviews = re.search(r'<section class="section reviews.*?</section>', html, re.S).group(0)
    assert '<ul class="review-grid">' in reviews and reviews.count('class="review-card"') == 3
    assert '<h2 class="section-title" id="reviews-title">' in reviews


@pytest.mark.parametrize("client, message", [
    ({"name": "X", "logo": "static/img/clients/nope.svg"}, "не найден"),
    ({"name": "X", "logo": "../.env"}, "без .."),
    ({"name": ""}, "name"),
    ({"name": "X", "logo": "static/img/clients/umg.png", "plate": "red"}, "plate"),
])
def test_check_content_explains_client_mistakes(content_dir, client, message):
    with_clients(content_dir, [client])
    errors = validate_content(content_dir, STATIC)
    assert any("клиент 1" in e and message in e for e in errors), errors


def test_working_content_passes_check():
    assert not [e for e in validate_content(ROOT / "content", STATIC) if "клиент" in e]


def test_layout_reflows_without_overflow():
    start = CSS.index("/* Логотипы клиентов: на телефоне")
    block = CSS[start:CSS.index("\n.review-grid {", start)]
    assert "grid-template-columns: repeat(auto-fill, minmax(min(100%, var(--client-tile-min)), 1fr));" in block
    assert "max-width: 100%;" in block and "object-fit: contain;" in block and "min-width: 0;" in block
    assert re.search(r"@media \(min-width: 1024px\) \{\n  \.reviews-head\.has-clients \{\n    grid-template-columns: "
                     r"minmax\(0, 1fr\) minmax\(0, 36rem\);", block)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", block), "цвета — только через custom properties"
