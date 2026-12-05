# Записка test_author

## Выяснено
- Раскладка: AC-1..3 — функции, дописанные в конец tests/test_artel.py (pytest, фикстура
  tmp_root); AC-4 — метод `ZoneLockTest::test_ac4_…` в tests/test_zone_lock.py; AC-8 — новый
  tests/test_config.py; AC-5..7 — пометки `ci` и AC-9 (разовый) — в
  acceptance_tests/test_ac9_hints_offer_reason.py.
- Справка artel.py — модульный докстринг `artel.__doc__`.
- AC-9 на базе находит 16 мест (вердикт «НЕТ»): fsm.py — 2, auto.py — 2, config.py — 2,
  hung_test_watchdog.py — 1, справка artel.py — 7, docs/operator-session.md — 2. Абзацы
  документа с `--no-answer "<основание>"` и `zone-release <id> --reason` должны упоминать «журнал»
  (пункт списка Markdown либо абзац вокруг вхождения).
- AC-4: подготовка «как в test_operator_release_after_boundary_lifts_conflict» конфликта
  не даёт вовсе (занявшая задача не стартовала, `blocking_conflict` = None и без release).
  Добавлен `self._mark_already_started(occupier)` и явная проверка «конфликт есть» до вызовов.
- Стаб корректной реализации: все 5 новых тестов и планка зелёные; красные только 4 функции
  test_zone_lock требования 9 (их правит разработчик). Стаб откачен, рабочая копия чиста кроме
  тестов. Preflight пройден.

## Не сработало
- `_pult.CODE_ROOT` — строка, не Path: нужен `Path(_pult.CODE_ROOT)`.

## Где остановился
- Шаг завершён. Карту `docs/codebase-map.md` не регенерировал: правка вне tests/ у роли
  откатывается пультом — регенерирует разработчик.

## Чего не хватило
- Что подготовка соседнего теста AC-4 сама не создаёт конфликта — выяснилось только прогоном стаба.
