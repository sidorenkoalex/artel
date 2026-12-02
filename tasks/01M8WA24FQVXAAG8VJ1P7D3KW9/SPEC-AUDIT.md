---
task: 01M8WA24FQVXAAG8VJ1P7D3KW9
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_brief.py::FreshMapTextTest::test_regeneration_restores_the_working_tree_after_reading, tests/test_brief.py::FreshMapTextTest::test_stale_map_is_regenerated_and_the_new_text_is_used, tests/test_brief.py::FreshMapTextTest::test_failed_regeneration_marks_the_text_and_raises_an_alert, tests/test_brief.py::FreshMapTextTest::test_no_regeneration_call_when_map_is_fresh, tests/test_brief.py::FreshMapTextTest::test_failed_restore_after_regeneration_raises_an_alert, tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py::BriefMapInterpreterTest::test_ac3_brief_gets_regenerated_map_with_fake_python3; в) пути-признаки (тесты): tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py, tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py, tests/test_brief.py, tests/test_codebase_map.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: f1582d073da92ad3efb3fe489da53a1dbb006b32
schema_version: 5
---

# SPEC-AUDIT: сборка брифа не пишет карту кодовой базы в главную копию

Визит 4: редакция SPEC после решения Оператора на гейте SPEC №3 (AC-8 —
проекция построенного текста). Код сверен на 4d336523a.

## ТЗ и SPEC
- Требования 1–5 ТЗ — требования 1–5 SPEC без потерь: `build_text`/
  `content_without_sha` без новых импортов, правило — как у
  `fsm_postmerge._map_content_without_sha`; `rev-parse HEAD` через
  `gitcmd.in_repo(config.ROOT, …)`; ветки 3а/3б/3в; кэш
  `_MAP_BUILD_CACHE` по (корень, HEAD), сбой не кэшируется,
  `reset_map_build_cache()`; инварианты п.5.
- Требование 6 SPEC — пересказ раздела «Критерии приёмки» ТЗ (мандат,
  малые тесты), новых требований не вносит.
- AC-1–AC-9 соответствуют ТЗ; отличия — только по решениям гейта:
  1.1 (AC-6, совпадение с `render`), 1.2 (`hasattr` для трёх новых имён),
  1.3 (AC-3 случай 2), 1.4 → 2.1 → 3.1 (AC-8). Решение 3.1 перенесено
  дословно по смыслу: «проекция построенного текста
  `project_for_brief(build_text(...))`, а не проекция закоммиченной;
  пометки нет»; утверждения 2.1 (`subprocess.run` с генератором не зван,
  `checkout` нет) сохранены.
- ANSWER-1 (мандат, матрица, «что не разрешено») отражён в разделе
  «Правка долгоживущих тестов»; удаление
  `test_failed_restore_after_regeneration_raises_an_alert` и
  неприкосновенность кода уровня модуля (`fake_git_checkout_fails`,
  докстринг файла) совпадают с ANSWER-1 п.2.
- «Не входит» ТЗ перенесён полностью; добавлена строка «ускорение первой
  сборки» — следует из абзаца «Приоритет» ТЗ, не новое требование.
- Бюджет 45 при рамке ТЗ $25 — SPEC объясняет (калибровка, рамка — подсказка
  `new`), решение о сужении оставлено Оператору; не отклонение.

## Факты против кода
Подтверждено:
- `orchestrator/brief.py:331` `_stale_paths`, `:353` `_regenerate_map`,
  `:377` `subprocess.run([sys.executable, "scripts/codebase_map.py"], cwd=config.ROOT)`,
  `:379` отказ при ненулевом коде, `:382` `read_text`, `:383`
  `git checkout --`, `:387` алерт `brief.codebase_map_restore`, `:403`
  `_fresh_map_text_and_note`.
- Три роли берут проекцию: разработчик — `brief.py:1239–1240`
  (`project_for_brief(map_text)`), аудитор SPEC — `brief.py:1327–1330`,
  аналитик — `brief.py:1625` (`project_for_brief(fresh_map_text(...))`;
  при пустой пометке это проекция самого текста). Решение 3.1 верно.
- `scripts/codebase_map.py:279` `project_for_brief` (снимает
  «Импортируется», секции `tests/*` целиком); `:316–317` `render(modules,
  resolved_imports, imported_by, sha)`, первая строка `---`; `:164`
  `build_modules` возвращает тройку — запись `render(*build_modules(root), sha)`
  в AC-6 корректна; `:349–357` `main` = `repo_root` + `git_head_sha` +
  `build_modules` + `render` + `write_text`; импорты `ast, re, subprocess,
  sys, pathlib` (`:25–29`) — двум новым функциям новых не нужно.
- `orchestrator/fsm_postmerge.py:50` `_map_content_without_sha`, `:114` — сравнение.
- `tests/sandbox.py:904` `fake_git_for`: неуказанная подкоманда отвечает
  `rc=0` с пустым выводом. Значит `fake_git_stale` (`tests/test_brief.py:23`)
  отвечает на `rev-parse` пустой строкой — по требованию 3в это сбой; SPEC
  поэтому верно требует в AC-1–AC-3 свой словарь с фиксированным sha.
- `scripts/codebase_map.py:31` `MODULE_DIRS = ("orchestrator","scripts","tests")`,
  `__init__.py` не требуется — в песочнице AC-5
  (`tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py:64–67`)
  `orchestrator/m0.py` попадает в построенную карту при любом зерне
  (`randint(1, 3)`, нумерация с 0). Утверждение обоснования А2 верно.
- Наблюдение «Материалы» про `orchestrator/role_bin/git` с `exec python3`
  — повтор вывода прошлого визита, не перепроверял.

Не подтверждённых утверждений нет.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация / до кода |
|---|---|---|
| AC-1 | да | запись файла генератором, `git checkout --`, дочерний запуск. До кода: `subprocess.run` зван — провал проверки (а подмена `build_text` идёт после `hasattr`). |
| AC-2 | да | всегда построенный текст; сравнение с учётом `built_at_sha`. До кода: `hasattr(codebase_map,"build_text")` — провал. `MAP_FRESH` (`tests/test_brief.py:19`) с хвостовым `\n` — `content_without_sha` снимает хвост у обоих, второй случай исполним. |
| AC-3 | да | исключение проглочено / уронило бриф; пустой или ненулевой `rev-parse` проигнорирован. До кода: `hasattr` — провал. |
| AC-4 | да | сборка на каждом брифе. До кода: `hasattr` — провал. |
| AC-5 | да | дочерний процесс (раздела `m0` нет в тексте заглушки), запись в рабочее дерево (`status --porcelain` не пуст). До кода: метка заглушки вместо раздела — провал. Рекурсии/порождения процессов нет. |
| AC-6 | да | `build_text` ≠ `render`, без sha; `content_without_sha` снимает лишнее/ничего. Поверхность решения задана двумя строками. |
| AC-7 | да | кэша нет, ключ без HEAD, сбой в кэше. До кода: `hasattr` — провал. |
| AC-8 | да | генератор процессом / запись+откат; роль получает проекцию закоммиченной карты. До кода: `hasattr` — провал; без него — пометка (генератора в песочнице нет). Проекция по решению 3.1 совпадает с тем, что реально лежит в брифе (`brief.py:1240, 1330, 1625`); карта песочницы мала — деления компонента на части нет. |
| AC-9 | да | сборка в памяти до развилки по проекту. На базе без `hasattr` прошёл бы — общее правило делает его красным провалом проверки. В `brief.py`/`role_prompt.py` других `rev-parse HEAD` в корне пульта нет (grep) — утверждение исполнимо на новом коде. |

Раздел «Зелёный с рождения» отсутствует; все AC на базе красны провалом
проверки (общее правило `hasattr`), так что перечень пуст — верно.
Критерии-правила без поверхности объяснены строкой у каждого AC.

## Зоны
Шесть путей зоны покрывают всё: `brief.py` (требования 1, 3, 4),
`codebase_map.py` (2), три файла тестов (мандат и AC-6), карта
(регенерация по `conventions-core`). Защищённых путей
(`skills/`, `templates/`, `gates.yaml`, `roles.yaml`, `.github/`) задача не
меняет; песочница ролей не расширяется. Файлы, ссылающиеся на удаляемое
(`fsm_postmerge.py:94` комментарий, докстринг `fake_git_for`), — в «Не
входит» по ТЗ; `orchestrator/pull.py` пользуется генератором сам, не
`_regenerate_map` — не затронут.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `test_regeneration_restores_the_working_tree_after_reading` (`tests/test_brief.py:161`) | главная копия не остаётся грязной | да, сильнее | AC-1, AC-5 | мандат ANSWER-1 |
| `test_stale_map_is_regenerated_and_the_new_text_is_used` (`:100`) | стухшая карта заменяется свежей | да | AC-2, AC-6 | мандат |
| `test_failed_regeneration_marks_the_text_and_raises_an_alert` (`:115`) | сбой — пометка и алерт | да, плюс ветка `rev-parse` | AC-3; `test_failed_freshness_check…` (`:141`) | мандат |
| `test_no_regeneration_call_when_map_is_fresh` (`:134`) | свежая карта не пересобирается | да | AC-4 | мандат |
| `test_ac3_brief_gets_regenerated_map_with_fake_python3` (`…interpreter.py:98`) | свежая карта при подложном `python3` | да | AC-5 | мандат |
| `test_failed_restore_after_regeneration_raises_an_alert` (`:189`) — удаление | алерт неудачного отката | снимается вместе с откатом | замещено AC-1, AC-5 | мандат |
| `PultMapUntouchedTest::test_ac11…` (`external_brief.py:670`) — часть про дочерний запуск | внешняя задача не строит карту пульта | частично пусто | разовый AC-9; долгоживущим не покрыто | риск принят ANSWER-1 |

Немандатные тесты, вызывающие меняемый код, проверены по коду:
`test_fresh_map_returns_the_file_as_is` (`fake_git`, пустой diff → ветка 3а),
`test_failed_freshness_check…` и `DeveloperBriefStaleMapManifestTest`
(`fake_git_diff_fails` → ветка 3в до сборки), `DeveloperBriefTest`,
`AnalystMapComponentTest` (`fake_git` → 3а), `PultMapUntouchedTest` (развилка
до карты) — не ломаются. Других пользователей `_regenerate_map`/
`fresh_map_text` в `tests/` нет (grep). Раздел «Меняемое поведение» не
нужен: литералы не меняются, меняется подменяемый объект — под мандатом.

## Пути обхода гейтов
- Кэш уровня модуля переживает тесты одного процесса; изоляцию держат
  разные корни `TmpRootTest` в ключе, а AC-2 и AC-7 сбрасывают кэш явно.
  Обхода нет.
- AC-8/AC-9 разовые: после слияния «внешняя задача не строит карту в
  памяти» долгоживущим тестом не держится — принято Оператором (ANSWER-1,
  последняя строка матрицы).
Других путей не найдено.

## Вердикт
pass — отклонений нет. Отклонение прошлого визита (AC-8: роль получает
проекцию, `orchestrator/brief.py:1240`, `:1330`, `:1625`) снято решением
№3.1 и перенесено в SPEC; факты решений 1.1–3.1 подтверждены по коду
(`scripts/codebase_map.py:279`, `:317`; `orchestrator/brief.py:377`, `:379`,
`:383`), противоречий между решениями нет.
