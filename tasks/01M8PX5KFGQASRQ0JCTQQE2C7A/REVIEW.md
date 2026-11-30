---
task: 01M8PX5KFGQASRQ0JCTQQE2C7A
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Раннер compose: `extends` на файл под `no_paths` разрешён, `include` по-прежнему запрещён

## Фаза A: план
- Таблица покрытия полна (требования 1–6 → шаг 1). Шаг один, но по
  обоснованию монолита SPEC (разрез снимает защитное свойство) единица
  «один MR» честная.
- Подход (один помощник разбора блока на правило ключей и перечень
  ссылок; обход цепочки после всех проверок `compose_file`) не
  конфликтует с архитектурой SPEC 01M70S13: переиспользуются
  `_field_protection`, `_regular_file_problem`, `_ComposeGit.file_refusal`.
- «Влияние на систему» совпадает с diff: изменён только
  `orchestrator/acceptance.py` (+ регенерированная карта); откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_compose_extends_blocks` (`orchestrator/acceptance.py:1956`) — единственный разбор; `compose_key_refusal` (`:1988`) отказывает на ключе `extends` (по `_ref_key_at`) вне множества строк помощника, `compose_extends_refs` (`:2013`) возвращает его пары — согласие по построению. Голова — `fullmatch` `( *)extends:[ \t]*`; тело — все непустые строки большего отступа, ровно 2, `file`/`service` по разу, один отступ; значение без кавычек, `$`, `#`, пробелов, `:`, потоковых символов. Тексты отказов — дословно по решению 5; `name` по умолчанию `compose_file`. |
| 2 | OK | `compose_extends_path` (`:2021`): абсолютный → отказ; `posixpath.normpath(join(dirname(ref_rel), value))`, `..`/`../…` → отказ. Затем в `_compose_extends_refusal` — защищённость по realpath, обычный файл, строгое UTF-8, правило ключей, `git.file_refusal` — порядок как у `compose_file` (`:2303-2320`). |
| 3 | OK | Цикл по текущей цепочке `chain` (включая сам файл) — раньше глубины; глубина: отказ, если `len(chain) >= 5` при новой ссылке (6-й файл). Запоминание: `checked[target] = remaining` после успешной проверки всей подцепочки; пропуск только при `checked <= remaining`, повторная проверка даёт меньший остаток — хранится наименьший. Ссылки перечисляются только `compose_extends_refs`. |
| 4 | OK | «ссылка extends в <rel>, строка <n>: <причина>»; метки `extends.file`, причины — выводы тех же проверок; публичные обёртки `compose_field_protection`/`compose_regular_file_problem`/`compose_git_file_refusal` (`:2230-2248`) дают тот же вывод. Общая шапка/хвост — путь возврата `_compose_paths_refusal`. |
| 5 | OK | Версия 4 → 5, «ссылки include/extends запрещены» заменено; слова, требуемые существующими тестами правила, сохранены (тесты зелёные). |
| 6 | OK | Для `compose_file` `compose_key_refusal(text)` с одним аргументом; обход ссылок — последним звеном той же цепочки `or` после `git.file_refusal("compose_file", …)`. Прочие отказы не тронуты. |

## Замечания

Замечаний blocker/major/minor нет.

Наблюдения (не замечания):
- Строка комментария с бо́льшим отступом внутри блока `extends` попадает
  в тело и даёт отказ «форма не разрешена» (проверено исполнением) —
  консервативно и совпадает с буквой требования 1 («следующие непустые
  строки»).
- Строка `extends:` внутри блочного скаляра (`command: |`) с похожими
  строками следом будет принята за ссылку — это лишь добавляет проверку
  файла, ослаблением не является.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8PX5KFGQASRQ0JCTQQE2C7A` — «планки нет: … нет
  файлов test_*.py; pytest не запускался»: все тесты задачи долгоживущие,
  в `tests/`.
- `python3 -m pytest -p no:cacheprovider -q
  tests/test_01m8px5kfgqasrq0jctqqe2c7a_extends_rules.py
  tests/test_01m8px5kfgqasrq0jctqqe2c7a_extends_runner.py
  tests/test_01m70s13qh8bae8jet84dpza7b_protection_rules.py
  tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py
  tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py
  tests/test_01m70s01r1h22m9eeyc2atxsng_override_rule.py` — 342 passed за
  391.92 с (AC-8: существующие тесты SPEC 01M70S13 и тесты строки правила
  зелёные без правок).
- Временная мутация `orchestrator/acceptance.py:2271`: `checked.get(target,
  _COMPOSE_EXTENDS_DEPTH + 1) <= remaining` → `checked.get(target, -1) >=
  remaining` (сравнение перевёрнуто), прогон `-k "uneven_rhombus or
  rhombus_runs"` — 1 failed
  (`test_ac6_uneven_rhombus_depth_independent_of_order[3-True-False]`:
  цепочка из 6 файлов прошла при порядке s1, s2), 4 passed; код возвращён,
  `git status` чист.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` —
  расхождений нет (карта свежая); файл восстановлен.
- Прямые вызовы: блок с комментарием-строкой внутри — отказ «форма не
  разрешена», `compose_extends_refs` → `[]`; порядок `service:` → `file:` с
  `name='deploy/q.yml'` — отказа нет, `[(3, '../x/a.yml')]`;
  `compose_extends_path('deploy/q.yml', '../../a')` → `('', 'путь ../../a
  выходит за дерево прогона')`.

## Предложения системе
- `artel.py plank-run` на задаче без планки (все тесты долгоживущие)
  отвечает «отказ — планки нет»; формулировка звучит как сбой, хотя для
  таких задач это штатный исход — стоит различать «планка не
  зафиксирована» и «планка пуста по составу задачи».
