# Записка test_author

## Выяснено
- SPEC велит все тесты — в долгоживущих файлах; планка acceptance_tests/ пуста
  (plank-run поэтому отказывает «планки нет» — это ожидаемо; preflight пройдена целиком).
- Файлы (не закоммичены, коммитит пульт):
  - tests/test_01m8sn4vvy3ta738nmxwejd04r_sent_line.py — small, AC-1 (`notes.sent_line`).
  - tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py — medium, AC-2…AC-6 на
    `real_git` + `add_synced_origin` + `clone_artel_from_origin`; отказ push —
    `pre-push` с exit 1 в своём `core.hooksPath` клона; гейт набора —
    monkeypatch `acceptance.run_full_suite`.
- Красная фаза: 14 красных (AC-1 — нет атрибута; AC-2 и успех AC-4 — строки нет),
  19 зелёных (AC-3, отказы AC-4, AC-5, AC-6 — прежнее поведение).
- Стаб (rename `_sent_line`→`sent_line`, печать в `_run` для заметок и после
  `_attempt` в `_flush_pending`) — 33/33 зелёные; стаб снят (`git checkout`).
  Мутация «печать в `_run` для всех видов» роняет AC-6 (3 теста).
- Строка для doc-commit во флаше: `sent_line(record, record["path"], sha)`.

## Не сработало
- Прошлая попытка шага не оставила файлов вовсе.

## Где остановился
Готово: preflight пройдена, файлы написаны.

## Чего не хватило
Как устроен вывод `cmd_note`/`_run` и флаша конфигурации — читал notes.py :1546-2167.
