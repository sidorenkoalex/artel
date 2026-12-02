---
task: 01M8WA24FQVXAAG8VJ1P7D3KW9
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: сборка брифа не пишет карту кодовой базы в главную копию

## Фаза A — план
- Таблица покрытия PLAN полна: требования 1–6 → шаги 1–4; шаги размера MR.
- Подход (сборка в памяти функцией генератора, кэш по (корень, HEAD), сверка
  содержимым без `built_at_sha`) не конфликтует с архитектурой; развилка
  внешнего проекта выше `_fresh_map_text_and_note` не тронута.
- «Влияние на систему» = фактический diff: `orchestrator/brief.py`,
  `scripts/codebase_map.py`, мандатные функции двух файлов тестов, малые
  тесты AC-6, карта. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_regenerate_map`, откат `git checkout --`, алерт `brief.codebase_map_restore`, `import subprocess` удалены (brief.py:353–388 базы); `sys` остаётся в употреблении (brief.py:521). |
| 2 | OK | `build_text`/`content_without_sha` без новых импортов; `main` пишет `build_text(root, sha)`. Правило `content_without_sha` текстуально совпадает с `fsm_postmerge._map_content_without_sha` (fsm_postmerge.py:56–57). |
| 3а | OK | `if not stale: return text, ""` без сборки. |
| 3б | OK | `_root_head_sha` → `gitcmd.in_repo(config.ROOT, "rev-parse", "HEAD")`; сборка `_built_map_text(config.ROOT, sha)`; выбор по `content_without_sha` (brief.py:445–448). |
| 3в | OK | Ненулевой код / пустой вывод `rev-parse` и любое исключение сборки → закоммиченный текст + `_stale_note` (пометка и алерт `brief.codebase_map`). |
| 4 | OK | `_MAP_BUILD_CACHE[(str(root), sha)]`, исключение до присваивания — сбой не кэшируется; `reset_map_build_cache()` публична. |
| 5 | OK | Проекция, опись, порядок пометки не тронуты (меняются только докстринги на 1229/1623). |
| 6 | OK | Правки пяти функций и удаление шестой — ровно перечень ANSWER-1; код уровня модуля (`fake_git_stale`, `fake_git_checkout_fails`, `MAP_FRESH`, `setUp`, докстринг файла interpreter) не тронут; новый долгоживущий код — только два малых теста в `tests/test_codebase_map.py`. |

Мандатные правки сверены с ANSWER-1 п.1: AC-1 — байты карты, нет `checkout`,
`subprocess.run` не зван; AC-2 — второй случай со сбросом кэша; AC-3 —
прежние утверждения о пометке/пути/алерте сохранены, добавлен случай 2 (код
128 и пустой вывод, шпион `build_text` не зван); AC-4 — предмет
`assert_not_called` сменён; AC-5 — раздел `## orchestrator/m0.py`, нет
пометки, пустой `git status --porcelain`. Строки «Ловит мутацию» у всех
правленых функций есть и описаны под новый механизм (наблюдаемое
расхождение названо). Гейт исходов: исчезнувший
`test_failed_restore_after_regeneration_raises_an_alert` покрыт мандатом.

## Замечания
Нет замечаний уровня blocker/major/minor.

Наблюдения для Оператора (не замечания разработчику):
- Свойство требования 4 (кэш по HEAD, сбой не кэшируется) и AC-9 (внешний
  проект не строит карту) после мержа держит только разовая планка — так
  задано SPEC (требование 6 ограничивает новый долгоживущий код малыми
  тестами генератора; AC-9 — риск, принятый в матрице ANSWER-1). Временная
  мутация «кэш без sha в ключе» долгоживущими тестами не поймается.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8WA24FQVXAAG8VJ1P7D3KW9` — 11 passed, код выхода 0.
- `python3 -m pytest -q -p no:cacheprovider tests/test_brief.py tests/test_codebase_map.py tests/test_fsm_map_regen.py tests/test_01m4g8kpp8dvnbcpgcapsvmakz_codebase_map_root.py tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py` — 88 passed, 36 subtests passed.
- Временная мутация 1: удалена сверка `content_without_sha` в
  `_fresh_map_text_and_note` (всегда построенный текст) → красный
  `FreshMapTextTest::test_stale_map_is_regenerated_and_the_new_text_is_used`; код возвращён `git checkout --`.
- Временная мутация 2: ветка отказа `rev-parse` (`if not sha`) отключена →
  красный `FreshMapTextTest::test_failed_regeneration_marks_the_text_and_raises_an_alert`; код возвращён.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` —
  отличие только в строке `built_at_sha` (карта свежа по содержимому);
  файл возвращён, `git status --porcelain` пуст.

## Предложения системе
- `tests/test_brief.py:33` `fake_git_checkout_fails` и
  `orchestrator/fsm_postmerge.py:94`/`_map_content_without_sha` — поддерживаю
  предложения PLAN: уборка мёртвого помощника и перевод postmerge на
  `codebase_map.content_without_sha` отдельной задачей.
- Класс «свойство кода закрыто только разовой планкой по ограничению SPEC»
  (здесь — кэш требования 4): стоит при аудите SPEC явно отмечать такие
  свойства как оставшиеся без сторожа после мержа.
