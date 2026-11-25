# Логотипы клиентов — источники

Логотипы блока «Нам доверяют свои проекты» (`content/home.json` → блок `reviews` → `clients`).
Файлы скачаны 19.11.2026 с официальных сайтов компаний и сохранены **без изменений**: тот же формат,
пропорции и прозрачность, байт в байт (SHA-256 ниже). Не перерисовывать, не обрезать и не
перекрашивать; новая версия — заменить файл и обновить строку здесь.

| Файл | Компания | Источник файла | Официальный сайт | Формат | SHA-256 |
|---|---|---|---|---|---|
| `miratorg.webp` | Мираторг | https://miratorg.ru/local/templates/miratorg_2025/img/logo_redB.webp | https://miratorg.ru/ | WebP 540 × 248, без прозрачности (красная плашка) | `f6aabab7ec459b94f9d8e4028559152c5cce84035137a575d6707ce97b6d4a54` |
| `intec.svg` | ИНТЭК (на стенде — INTEC) | https://intec.ru/images/site/1_1-2.svg | https://intec.ru/ | SVG | `1cfec7480b2f291c99738a6e05a652675049dd23730361557bdade7d99b50184` |
| `alcopack.png` | ALCOPACK | https://alcopack.by/files/logo-en.png | https://alcopack.by/ | PNG 600 × 110, прозрачный | `f65e26af45ac3229804eae8bff7be4b405ca4595c2e908d98b68381c5077a0f9` |
| `evropac.svg` | EvroPac (Европак) | https://evropac.ru/wp-content/themes/evropac_wp_theme/assets/icon/logo.svg | https://evropac.ru/ | SVG | `631f51f04dbab561d8dd6f52113ccf88c5a1ad82de810ca2f49670fae246f40d` |
| `decomaster.jpg` | DECOMASTER | https://decomaster.su/upload/CMax/0ff/5g89okgwlw48f33wg9ck46nlftwwoims.jpg | https://decomaster.su/ | JPEG 720 × 109, белый фон | `fce0ca1c7848703b2be26647bf108aedac16d8a77743aef85d86f4d6bbf220c6` |
| `norgau.svg` | NORGAU | https://norgau.com/upload/service/logo_norgau.svg | https://norgau.com/ | SVG | `3bb9ae1d59d779fb0c1688e91f640a93a883e39934d2a0a126d47ff520bb4c52` |
| `umg.png` | UMG | https://umg-sdm.com/include/img/logo_new8.1.png | https://umg-sdm.com/ | PNG 476 × 52, прозрачный (с подписью «Российский производитель…») | `0e8eed6f66001c9951ad81c2b5d8991437abf5a20c19293bd64fdede19186b5b` |

## Как определены компании

- **Мираторг, ALCOPACK, EvroPac** — по фото стендов в портфолио (`miratorg-2026`, `alkopak-2026`,
  `evropak-2026`): написание и вид логотипа на стенде совпадают с логотипом на сайте.
- **ИНТЭК** — стенд `intek-2026` подписан латиницей «INTEC», рядом — «АирТехСервис». ИНТЭК (intec.ru,
  решения для авиации) и АирТехСервис вместе участвовали в НАИС-2026. На сайте компании логотип
  кириллицей «ИНТЭК»; латинской версии на официальном сайте не найдено — **уточнить у клиента**,
  какой вариант показывать.
- **UMG** — по видеоотзыву (стенд со спецтехникой и логотипом UMG); официальный сайт — umg-sdm.com.
  Версии логотипа без подписи на сайте нет.
- **NORGAU, DECOMASTER** — в портфолио проектов нет; взяты логотипы официальных сайтов бренда.

## Нет логотипа — заглушка

- **Avito Auto** — официальный файл не получен: avito.ru отвечает на автоматические запросы
  ошибкой 429, отдельного пресс-кита «Авито Авто» не найдено. В `clients` — запись без `logo`
  (на сайте не показывается; видна только при `CRVU_SHOW_PLACEHOLDERS=1`, `check-content`
  напоминает о ней). Нужен файл от клиента или из официального пресс-кита Авито.
