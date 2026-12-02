---
task: 01M8WA24FQVXAAG8VJ1P7D3KW9
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_brief.py::FreshMapTextTest::test_regeneration_restores_the_working_tree_after_reading, tests/test_brief.py::FreshMapTextTest::test_stale_map_is_regenerated_and_the_new_text_is_used, tests/test_brief.py::FreshMapTextTest::test_failed_regeneration_marks_the_text_and_raises_an_alert, tests/test_brief.py::FreshMapTextTest::test_no_regeneration_call_when_map_is_fresh, tests/test_brief.py::FreshMapTextTest::test_failed_restore_after_regeneration_raises_an_alert, tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py::BriefMapInterpreterTest::test_ac3_brief_gets_regenerated_map_with_fake_python3; в) пути-признаки (тесты): tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py, tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py, tests/test_brief.py, tests/test_codebase_map.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: bf7f9578776032bda4cb3c60bca83baea0acb3b1
schema_version: 5
---

# SPEC-AUDIT: сборка брифа не пишет карту кодовой базы в главную копию

## ТЗ и SPEC
- Требования 1–5 ТЗ перенесены в SPEC требования 1–5 без потерь, правило
  источника `content_without_sha` (fsm_postmerge, не CI) сохранено (SPEC
  треб. 2). Требование 6 SPEC — пересказ раздела «Критерии приёмки» ТЗ
  (мандат, малые тесты), не новое требование.
- AC-1…AC-9 соответствуют ТЗ; расширения AC-3 (случай 2), AC-6 (сверка с
  `render`), AC-7 (`hasattr`), AC-8 (построенный текст отличен; шпионы
  `subprocess.run`/`checkout`) — по решениям гейта №1.1–1.4 и №2.1, все
  отражены в разделах «Решения Оператора на гейте SPEC».
- Мандат ANSWER-1 (пять правок, одно удаление) и запрет на код уровня
  модуля отражены в «Правке долгоживущих тестов».
- Бюджет $45 против «Рамки: $25» ТЗ — обосновано калибровкой и оставлено на
  решение Оператора (SPEC «Оценка объёма»); не отклонение.

## Факты против кода
Сверено по рабочему каталогу (HEAD 4d336523a):
- `orchestrator/brief.py:331` `_stale_paths` — `gitcmd.in_repo(config.ROOT, "diff", "--name-only", base_sha, "HEAD", ...)` — да.
- `orchestrator/brief.py:353` `_regenerate_map`; `:377` `subprocess.run([sys.executable, "scripts/codebase_map.py"], cwd=config.ROOT)`; `:379` отказ при ненулевом коде; `:382` `read_text`; `:383` `checkout --`; `:387` алерт `brief.codebase_map_restore` — да.
- `orchestrator/brief.py:403` `_fresh_map_text_and_note`; вызовы `:1239`, `:1327`, `:1625` — да.
- `scripts/codebase_map.py:316–317` `render` начинает с `---`, затем `built_at_sha: {sha}` — да; `:349` `main`, `:357` `write_text` — да.
- Решение №2.1: база в песочнице без генератора отдаёт закоммиченный текст с пометкой — верно для `BriefUnitTest` (config.ROOT — tmp без `scripts/`) и для `_real_git_template`; даже при шпионе `subprocess.run` на `MagicMock` `returncode != 0` истинно → пометка. Краснота AC-8 обоснована верно.
- Не подтверждается дословно: AC-8 «каждая из трёх ролей получает именно построенный текст» — все три входа отдают роли не текст карты, а `codebase_map.project_for_brief(map_text)`: `orchestrator/brief.py:1240` (разработчик), `:1328–1330` (аудитор SPEC), `:1625` (аналитик). Проекция удаляет блоки «**Импортируется:**», которые `render` пишет в каждый раздел (`scripts/codebase_map.py:341–343`), и секции `tests/*` (`scripts/codebase_map.py:279–295`). См. отклонение 1.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | генератор процессом/запись файла; оставлен `checkout --` (байты файла, шпион git и `subprocess.run`) |
| AC-2 | да | всегда построенный текст; сравнение с учётом `built_at_sha`; второй случай отделён от кэша сбросом/другим sha |
| AC-3 | да | исключение проглочено/уронило бриф; отказ или пустой вывод `rev-parse HEAD` проигнорирован (`fake_git_for` без ключа `rev-parse` отвечает `(0,"","")`, `tests/sandbox.py:916`, — поэтому sha задаётся явно, как и требует SPEC) |
| AC-4 | да | сборка на каждом брифе |
| AC-5 | да | дочерний процесс/запись в дерево; `## orchestrator/m0.py` есть при любом зерне (`range(randint(1,3))` даёт m0); построенный текст отличен от «прежняя карта» (`tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py:56–66`). В шаге роли красен на любом коде из-за обёртки git (SPEC «Материалы») — вне роли проходит |
| AC-6 | да | `build_text` расходится с `render`/теряет sha; `content_without_sha` снимает лишнее/ничего |
| AC-7 | да | нет кэша; ключ без HEAD; сбой в кэше |
| AC-8 | да, с оговоркой (отклонение 1) | одна из ролей идёт старым путём; читает файл мимо сверки |
| AC-9 | да | сборка в памяти до развилки по проекту |

Поверхность решения: у AC-6 две строки; у AC-2 — критерий подключения со ссылкой на поверхность AC-6; у остальных — фраза, почему строки нет. Раздела «Зелёный с рождения» нет; каждый AC на базе красен (новые имена через `hasattr`, AC-4 — `assert hasattr` до шпиона `build_text`, AC-9 — то же) — согласовано.
Безопасность красной фазы: рекурсии git, неограниченного порождения процессов, меняющих команд против настоящего репозитория нет — все тесты в песочницах (`TmpRootTest`/`RealGitSandbox`).

## Зоны
Зоны SPEC = зоны ТЗ: `orchestrator/brief.py`, `scripts/codebase_map.py`, три файла тестов, `docs/codebase-map.md`. Требования 1–4 меняют только их; защищённых путей (`config.PROTECTED_PATHS`) нет; песочница ролей не расширяется. Файлы «Только чтение» (fsm_postmerge, sandbox, external_brief и др.) правке не подлежат и требованиями не задеваются.

## Матрица неослабления
Матрица ANSWER-1 покрывает шесть элементов мандата и принятие риска по `external_brief.py:670` (замена — разовый AC-9). Существующие тесты, которые зовут `fresh_map_text`/`_fresh_map_text_and_note` без мандата, сверены:

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_fresh_map_text_and_note`, ветка «свежо» | `tests/test_brief.py:94` `test_fresh_map_returns_the_file_as_is` (`fake_git`, diff пуст) | да — ветка 3а без изменений | та же функция без правки | ок |
| ветка «сверка не удалась» | `tests/test_brief.py:141`; `DeveloperBriefStaleMapManifestTest` `tests/test_brief.py:242` (`fake_git_diff_fails`) | да — ветка 3в, до сборки | те же функции без правки | ок |
| состав брифа разработчика/аналитика | `DeveloperBriefTest`, `AnalystMapComponentTest` `tests/test_brief.py:262` (`fake_git`, карта свежая) | да | без правки | ок |
| мандатные функции (6) | см. ANSWER-1 | да / замещено сильнее | AC-1–AC-5 | ок (мандат) |

Раздел «Меняемое поведение» в SPEC отсутствует с объяснением (смена подменяемого объекта, не литерала) — допустимо, смена вида утверждений покрыта мандатом.

## Пути обхода гейтов
- AC-8 буквально («именно построенный текст») можно «исполнить» только отказом от проекции в одной из ролей — что нарушает требование 5 («проекция не меняется») и ломает `AnalystMapComponentTest`/предупреждение о размере. Либо тест сравнивает подстрокой, которую проекция не трогает, и тогда утверждение слабее заявленного. Оба исхода — следствие отклонения 1.
- Иных путей не найдено: AC-1/AC-5/AC-8 держат «нет записи» байтами файла и шпионами, AC-3 держит ветку сбоя `rev-parse`, AC-9 — развилку по проекту.

## Вердикт
concerns — одно отклонение, решаемое правкой формулировки на гейте:

1. AC-8 (SPEC, раздел «Критерии приёмки», AC-8: «каждая из трёх ролей получает именно построенный текст без пометки… а не закоммиченный»). По коду ни одна из трёх ролей не получает текст карты как есть — бриф несёт `codebase_map.project_for_brief(map_text)` (`orchestrator/brief.py:1240`, `:1328–1330`, `:1625`), а проекция всегда удаляет строки «**Импортируется:**», которые `render` пишет в каждый раздел (`scripts/codebase_map.py:341–343`, `:279–295`). Тест, утверждающий вхождение построенного текста `build_text(root, HEAD)` в бриф, будет красен и после верной реализации — разработчик не сможет его озеленить, не нарушив требование 5. Предложение: «каждая из трёх ролей получает проекцию построенного текста `codebase_map.project_for_brief(build_text(...))` (для аналитика — её же, `analyst_map_component`), а не проекцию закоммиченного; пометки «КАРТА НЕАКТУАЛЬНА» нет».

Прежние отклонения (аудиты 1 и 2) закрыты решениями гейта №1.1–1.4, №2.1 и ANSWER-1.
