---
task: 01M8SN4VVY3TA738NMXWEJD04R
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: note печатает строку итога при успешной отправке

## Фаза A — план
- Таблица покрытия PLAN.md охватывает требования 1–4; шаг один, но размером
  с MR (переименование + две точки печати в `orchestrator/notes.py`), не
  микрооперация и не «сделать всё».
- Подход (печать в `_run` для видов заметок, где известен `section_key`;
  печать во флаше правки конфигурации только при `sha is not None`) не
  конфликтует с архитектурой: SPEC требование 1 прямо отдаёт выбор места
  печати разработчику.
- «Влияние на систему» совпадает с diff: изменён только `orchestrator/notes.py`
  (+ перестроенная карта); тесты, гейты, лимиты не тронуты.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/notes.py:1896-1898` — печать `sent_line(request, section_key, sha)` после `_commit_and_push`, вернувшего sha; `section_key` — из `_fetch_and_build` (раздел строки ключа у видов по ключу). Все семь вызовов `cmd_note` (`:2008-2028`) идут через `_run`. Удержание (`return None` до коммита) и отказ (`sys.exit`) строку не печатают. |
| 2 | OK | `orchestrator/notes.py:1848-1850` — печать только в ветке `sha is not None`; `SystemExit`/`OSError` уходят в `continue` до печати. `_attempt` (`:1546`) сам ничего не печатает и `_run` не зовёт — двойной строки нет. |
| 3 | OK | Doc-commit и `--apply` исключены в `_run` условием по виду (`:1897`) — их строки печатает прежний вызывающий код (`:1999`, `:2150`), задвоения нет (проверено мутацией, см. ниже). Пакетный флаш (`_flush_batch`) изменён только переименованием вызова, вывод прежний. Код выхода, коммиты, журнал, тексты удержания/отказа — не тронуты. |
| 4 | OK | `_sent_line` → публичная `sent_line` (`:1642`) с прежней сигнатурой; `git grep _sent_line` по `orchestrator/ scripts/ tests/` — ссылок на старое имя нет (только упоминание в докстринге теста задачи). |

Тесты задачи (`tests/test_01m8sn4vvy3ta738nmxwejd04r_sent_line.py`,
`tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py`) — долгоживущие, в
`tests/`, закрывают AC-1..AC-6; свои тесты разработчик не добавлял, повтора
долгоживущих нет. Существующие тесты в diff не изменены. Ветка под литералы
планки отсутствует — условие по виду записи общее.

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8SN4VVY3TA738NMXWEJD04R` — отказ «планки нет»: в
  `refs/artifacts/…` нет `test_*.py`; критерии закрыты долгоживущими файлами
  в `tests/`, их прогнал напрямую.
- `python3 -m pytest tests/test_01m8sn4vvy3ta738nmxwejd04r_sent_line.py tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py -p no:cacheprovider -q` — 33 passed.
- Временная мутация (возвращена, `git status` чистый): условие печати в `_run`
  заменено на `if True` (строка и у doc-commit/`--apply`) и печать во флаше
  вынесена из-под `if sha is not None` — `-k "ac6 or ac4"`: 5 failed
  (AC-6 ×3: задвоение; AC-4 push_refused ×2: «…: None»), 4 passed. Заявки
  «Ловит мутацию» AC-4/AC-6 подтверждены.
- `python3 -m pytest tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py tests/test_doc_commit_module.py -p no:cacheprovider -q` — 104 passed (вывод пакетного флаша и doc-commit не изменился).
- `python3 scripts/codebase_map.py` + `git diff docs/codebase-map.md` без
  `built_at_sha` — расхождений нет, карта свежая (возвращена checkout).

## Предложения системе
- `plank-run` на задаче, где все критерии сразу легли долгоживущими файлами
  в `tests/` (планки в артефактной ветке нет), отвечает отказом; миссии
  ревьювера стоит подсказывать прогон перечня лока вместо планки в таком случае.
