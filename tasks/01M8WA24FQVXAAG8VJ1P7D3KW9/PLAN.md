---
task: 01M8WA24FQVXAAG8VJ1P7D3KW9
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: сборка брифа не пишет карту кодовой базы в главную копию

## Подход
Дочерний запуск генератора с записью `docs/codebase-map.md` и откатом
`git checkout --` (`brief._regenerate_map`) заменяется сборкой текста карты
в памяти: генератор получает публичную `build_text(root, sha)` (ровно
`render(*build_modules(root), sha)`, ею же теперь пишет `main` — вывод байт
в байт прежний) и `content_without_sha(text)` (правило
`fsm_postmerge._map_content_without_sha`). Бриф при расхождении по git
читает HEAD главной копии `gitcmd.in_repo(config.ROOT, "rev-parse", "HEAD")`,
строит карту через `_built_map_text` с кэшем `_MAP_BUILD_CACHE[(str(root), sha)]`
и выбирает текст по сравнению содержимого без `built_at_sha`: совпало —
закоммиченный, отличается — построенный. Отказ/пустой вывод `rev-parse` и
любое исключение сборки — закоммиченный текст, прежняя пометка
`_stale_note` и алерт `brief.codebase_map`; сбой в кэш не попадает (кладётся
только возвращённый текст). Развилка по внешнему проекту стоит выше
`_fresh_map_text_and_note` и не менялась — задача внешнего проекта карту
пульта не строит.

## Шаги
1. `scripts/codebase_map.py`: `build_text`, `content_without_sha`; `main`
   через `build_text`. Новых импортов нет.
2. `orchestrator/brief.py`: удалены `_regenerate_map`, алерт
   `brief.codebase_map_restore`, неиспользуемый `import subprocess`;
   добавлены `_MAP_BUILD_CACHE`, `reset_map_build_cache`, `_built_map_text`,
   `_root_head_sha`; ветки требования 3 в `_fresh_map_text_and_note`;
   докстринги про «регенерацию» приведены к сборке в памяти.
3. Мандатные тесты (ANSWER-1): `tests/test_brief.py::FreshMapTextTest` —
   четыре функции переписаны под `codebase_map.build_text` (импорт внутри
   функции, код уровня модуля не тронут), у каждой своя заглушка
   `fake_git_for` с ответом на `rev-parse`; второй случай AC-2 и случай 2
   AC-3 (код ≠ 0 и пустой вывод) добавлены;
   `test_failed_restore_after_regeneration_raises_an_alert` удалён по
   мандату. `tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py::…::test_ac3_…`
   — раздел `## orchestrator/m0.py`, нет пометки, пустой `git status --porcelain`.
4. Карта `docs/codebase-map.md` регенерирована.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 2, 3 |
| 2 | 1 |
| 3 | 2, 3 |
| 4 | 2 |
| 5 | 2 (опись, проекция и порядок пометки не тронуты) |
| 6 | 3 (AC-6 — тесты test_author в tests/test_codebase_map.py) |

## Влияние на систему
- Главная копия пульта больше не пишется сборкой брифа — снимается источник
  грязного дерева (канарейка, база веток `new`) и алерт
  `brief.codebase_map_restore` больше не заводится.
- Свойство «свежая карта либо пометка и алерт» сохранено во всех ветках
  (AC-3, `test_failed_freshness_check_…` без правки). Ослабление тестов —
  только по мандату ANSWER-1 и в его рамках; строки «Ловит мутацию»
  правленых функций сохранены под новый механизм.
- Проверка: `plank-run` — 11 passed; `pytest tests/test_brief.py
  tests/test_codebase_map.py tests/test_fsm_map_regen.py
  tests/test_01m4g8kpp8dvnbcpgcapsvmakz_codebase_map_root.py
  tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py` — 88 passed.
  Временные мутации (без сверки содержимым, игнор отказа `rev-parse`,
  проглоченное исключение, сборка без расхождения) — каждая красит
  `FreshMapTextTest`, код возвращён.
- Откат — revert коммитов задачи.

## Риски
- Первая сборка брифа при новом HEAD в процессе — разбор всех модулей
  (~3 с), вместо дочернего процесса; кэш снимает только повторы (SPEC «Не входит»).
- Мандатный тест AC-5 в шаге роли красен на любом коде: обёртка
  `orchestrator/role_bin/git` исполняет `python3`, а тест ставит подложный
  `python3` первым в PATH (наблюдение аудита SPEC). Без подмены PATH тест
  зелёный (прогон с отключённым `put_fake_python3_first`), в `plank-run` —
  зелёный.

## Предложения системе
- `tests/test_brief.py`: помощник `fake_git_checkout_fails` после удаления
  теста отката без пользователей — убрать отдельной правкой (код уровня
  модуля, мандатом не покрыт).
- `orchestrator/fsm_postmerge.py:94` ссылается на удалённый
  `brief._regenerate_map`, а `_map_content_without_sha` дублирует
  `codebase_map.content_without_sha` — перевести на общую функцию.
- `tests/sandbox.py::fake_git_for` — докстринг упоминает регенерацию карты в
  tests/test_brief.py; устарел.
