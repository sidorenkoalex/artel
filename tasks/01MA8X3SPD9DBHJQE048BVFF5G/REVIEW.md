---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: Пересмотр решения перед доработкой после третьего ревью

## Соответствие SPEC

Прочитаны все 15 частей пакета. Рассмотрен код `53c6bd246d549666cc3ff4395bcfc45226ba9fed`, дерево `7fa71f367f0c4c4483bb8fc70bfdd362ccc8c50f`; база `61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf`. Рабочая копия чиста. Полный diff пакета сопоставлен с изменением после кода первого ревью `52483952841e9ffc92d449dcddaea781b1399479`: менялись только review_checkpoint.py, store.py и сгенерированная карта. Новых изменений тестов, инструкций и приложения в этой доработке нет.

**Фаза A — гейт плана.** PLAN прочитан адресно: тело пропущено в пакете по размеру. Разделы PLAN:11–47, :276–282, :587–846, :1338–1402 и итог :1809–1821 подтверждают подход, шесть проверяемых шагов, покрытие требований 1–8, фактические расширения зон, единственное приложение и итог R1. Монолит согласован Оператором на SPEC-гейте. Перечень PLAN:278 соответствует ANSWER-15/23/24/26; spend.py не изменён. Откат сохраняет данные и возвращает ручной порядок. Согласованная поверхность attempt теперь управляет изменениями попытки; отдельного параллельного расчёта стадий и цены в store нет. Замечаний к плану нет.

**Фаза B — ревью MR.** Проверены требования, границы мандатов, сохранность проверок, прежние контрпримеры и исполнение текущего комплекта. Прежние R1-F1–R1-F3 закрыты явно в реестре ниже.

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 — события, счёт, атомарность и восстановление | Реализовано | fsm_advance.review принимает все три статуса после предварительных условий; store сохраняет историю и связанные поля транзакционно. record/restore различают номер и число подтверждений. Планка проходит; актуальные независимые опыты восстановления и аварий доставлены ANSWER-28. |
| 2 — порог и содержательные возвраты | Реализовано | decide и общий путь _checkpoint_return сохраняют успешное завершение approved и открывают пересмотр при новом возврате. История и прежние лимиты не сбрасываются. |
| 3 — блокировка, ресурсы и видимость | Реализовано | Проверка run до выдачи и перед spawn, отдельная остановка auto, совместное сохранение возврата и пересмотра. R1-F3 устранён: отказанные команды не публикуют ожидающий паспорт. status/show/watch сохраняют счёт, причины и расходы. |
| 4 — заключение, явное решение, один цикл и сумма | Реализовано | authorize проверяет полные привязки и заполненную пятиграфную матрицу; ANSWER удостоверяется по цепочке. Обычный approve не выдаёт право. attempt управляет стадиями и ценой; проверены реальная передача developer → reviewer → finished и погашение при возврате. |
| 5 — CLI и инструкции | Реализовано | Явный --review-once, полный SHA после answer и пример полного заключения согласованы. Ручной пилот сохранён. Общая подсказка answer остаётся в границах решения ANSWER-11. |
| 6 — пробел истории и причина auto | Реализовано | Пробел сохраняется при следующем номере, верхняя граница не выдаётся за подтверждённый счёт. Отказ auto использует актуальную причину пересмотра. |
| 7 — связанные стадии одной попытки | Реализовано | Одна доработка передаёт право одному ревью, повтор завершённой роли удерживается. Технический повтор сохраняет ID и расходы. Вопрос и непрочитанный результат обрабатываются отдельно; соответствующие опыты ANSWER-28 относятся к текущему коду. |
| 8 — защищённое приложение | Реализовано | Единственное приложение неизменно, применяется к текущему коду. Защищённый сценарий на совмещённой временной копии прошёл. Прежние assert, четыре сравнения step, обе приёмки, ответ №2, итог (1, 1, 4), бюджет 42 и фактические AGENT_ATTEMPTS сохранены. |

### Закрепление и неослабление

Источник состава — подтверждённая выписка Оператора ANSWER-25/26 и подтверждения неизменности ANSWER-27/28 для текущего кода. Действующий лок `f39dd45c665a10613d7dfdeee2d74b5cb0423962`; перечень целых файлов пуст. В перечне функций закреплены `tests/test_review_checkpoint.py::test_ac1_before_threshold`, `test_ac2_successful_completion`, `test_ac3_approved_returns`, `test_ac4_third_nonapproved`, `test_ac5_return_routes`, `test_ac6_accepted_history`, `test_ac7_held_launch`, `test_ac8_answer_authority`, `test_ac9_attempt_stages`, `test_ac10_new_return`, `test_ac11_independent_limits`, `test_ac12_restore_gap`, `test_ac13_notification_identity`, `test_ac13_unknown_cost_differs_from_zero`.

Принятая строка кода вне функций: `eb4289b4e5494f6882ff335092b76ed307148909a8973e94c4242ef367395f6d -  tests/test_review_checkpoint.py`. Знак «-» соответствует отсутствию файла в базе. Сверены SHA-256 всего постоянного файла `2c69d20286109412b8ee054ca21af6a8d08a12d5daac513abb2cd4bb0c6031b5` и routes `d5d5254ffc1faf5d85b07290037976a94c3dac3da78d5cd4da43f591a83ca83e`: совпадают с выпиской. Новых методов сверх состава нет. Заявки «Ловит мутацию» сопоставлены с наблюдаемыми утверждениями; долгоживущие правила находятся в tests/, подключения — в согласованной разовой планке. Дополнительные тесты разработчику не поручаются.

Исторический метод пары вне лока, его изменение разрешено ANSWER-23. Сверен diff относительно базы: same меняет ожидаемый in_dev на строгий escalated по AC-4, next сохраняет in_dev; обе ветви теперь исполняются обязательно на независимых стендах. Случайный выбор модели не сужен. AST файла вне разрешённого метода совпадает с базой. Сверх пакета точечно прочитаны SetSandbox.new_set_task:311, assert_pair_free:374, run_step:381, advance_review:424 и dev_cycle:464, чтобы проверить скрытые утверждения удалённого вызова dev_cycle: шаг нужной модели и фактический advance сохранены, проверка свободы пары через new --set остаётся. Дополнительно удерживаются точная запись return после метки и отсутствие ложного алерта. Мандат не использован для изменения иных утверждений.

Для защищённого приложения сравнение AST до/после применения подтвердило неизменность всего файла вне разрешённого метода; мультимножество прежних вызовов assert метода полностью сохранено. Прямой правки tests/test_invariants.py нет. Собственных постоянных проверок и мутаций реализации ревьювер не добавлял. Мутационные опыты сессии в ANSWER-28 не выдаются за собственные.

### Сверка механики и инструкций C3.2

| Контрольный случай | Результат независимой сверки |
|---|---|
| Действующая инструкция требует маршрут, исправимый в зонах | docs/operator-session.md:576–584 требует восстановление паспорта через advance. store.refuse_review_checkpoint:3100 теперь вызывает восстановление только для этого входа; шесть командных опытов подтвердили неизменность отказанных run/approve и последующее восстановление. R1-F3 закрыт штатной правкой в зоне. |
| Конфликт вне зон | Общая подсказка answer.py рассмотрена ANSWER-11; решение сохраняет её и требует точной диагностики обычного approve. docs/operator-gates.md:1042–1048 разъясняет границу. Повторной эскалации уже разрешённого вопроса нет. Нового неподконтрольного конфликта не обнаружено. |
| Ответственный за тест и маршрут передачи | SPEC назначает test_author; изменения лока выполнялись сессией Оператора через amend-tests. PLAN:1377/1401 сохраняет этот порядок, доработка R1 не добавила тесты и не изменила закрепление. |
| Внутренний алгоритм при прежнем поведении | Подключение attempt заменяет ручное изменение стадий/расхода в store, сохраняя транзакции и технические отметки. Наблюдались прежние стадии и суммы обеих ролей; подмена результата меняет сохранённый расход, подтверждая реальный источник правила. Маршрут роли не изменён. |
| Историческое правило без нового предписания | Добавления в docs/operator-session.md:547–584 и operator-gates.md:833–870 сохраняют ручной пилот и явно отделяют автоматический протокол; исторический текст не удалён. |

Полный ответ без флага не становится разрешением; неполная матрица удерживает явный approve, заполненная допускает один цикл. Содержательная оценка матрицы остаётся Оператору. Смешанная поставка сверена по сохранённому PLAN, непустому составу, применимости и исполнению; самостоятельная локальная проверка и публикация CI перечислены отдельно ниже. Ручная приёмка и применение на мерже остаются Оператору и Пульту.

## Замечания

Новых blocker/major/minor не обнаружено. Все три прежних major подтверждены исправленными.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/review_checkpoint.py:211–225 | Пустая строка матрицы ранее считалась полной | Явный approve выдавал попытку без обязательной матрицы | Ревьювер подтвердил: пустая, частичная строка и повтор разделителя отказаны настоящим answer/CLI approve; полноценная и экранированная строка приняты. Проверяются пять заполненных граф, заголовок и разделитель. |
| R1-F2 | accepted | orchestrator/store.py:2683,2727,3141,3153; orchestrator/review_checkpoint.py:236 | Рабочие стадии и расход ранее обходили attempt | Малые тесты поверхности не управляли производственным правилом | Ревьювер наблюдал start/retry/complete обеих ролей и return с погашением. Подмена выхода retry изменила фактическую цену попытки .50 → .73 при неизменных .50 задачи. Старт, восстановление отказа до старта, resume и возврат используют результат поверхности в существующих транзакциях. |
| R1-F3 | accepted | orchestrator/store.py:1447,3075,3100 | Отказанные run/approve раньше завершали публикацию паспорта | Без диагностического advance менялись документы и фиксации | Ревьювер проверил обрывы до/после CAS × run/approve без SHA/approve с исходным SHA: снимки и фиксация неизменны, публикаций и процессов 0; advance восстанавливает, повтор устойчив. |

## Вердикт

**approved**. Обе фазы выполнены, реестр закрыт целиком. Запрос актуальных независимых свидетельств первого REVIEW снят ANSWER-28: версии и состав совпали с самостоятельно проверенным комплектом. Код и тесты ревьювер не менял; REVIEW не коммитился.

## Проверено исполнением

Исполнитель пунктов 1–6 — ревьювер, Python 3.13.12. Код `53c6bd246d549666cc3ff4395bcfc45226ba9fed`, база и дерево указаны выше. Все команды завершены до вердикта, внешние пределы заданы через subprocess.run(timeout=...). Полный набор, suite-run, платные роли, публикации и мерж ревьювер не запускал.

1. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA8X3SPD9DBHJQE048BVFF5G` подтвердил состояние review, ветку и бюджет $145 перед записью артефактов. `git status --short` пуст, `git diff --check` — exit 0.
2. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X3SPD9DBHJQE048BVFF5G` — **78 passed**, exit 0; 11.23 s pytest / 10.38 s сводки, внешний предел 180 s. Пульт выполнил и завершил штатную выкладку/уборку; основной worktree остался чистым.
3. `python3 -m pytest tests/test_review_checkpoint.py tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive -q -p no:cacheprovider -p timeout -o timeout=60` — **63 passed, 2 subtests passed**, 3.63 s; внешний предел 120 s.
4. Из PLAN извлечён ровно один diff-блок. SHA-256 PLAN `fc77f52465a488bf97b2940b7f03080abea7794c3eff5bd0c28f4591723b1af1`, приложения `fa3e0d312520d8b3dbedc5c2c5f924b76e3178a6fc9b26423cab185a2885da5b`. Чистый `git archive HEAD` распакован в отдельное временное дерево. `git apply --check` и `git apply` — exit 0, предел 30 s. На этой совмещённой копии `python3 -m pytest tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter -q -p no:cacheprovider -p timeout -o timeout=60` — **1 passed**, 3.05 s, внешний предел 120 s. Это выборочная проверка приложения, не полный CI или будущий мерж.
5. AST-сверка и сравнение assert выполнены на базе/ветке и исходной/совмещённой копии; результаты в разделе неослабления. Суммы PLAN, приложения и двух файлов проверок совпали с ANSWER-28.
6. `python3 reviewer_probe.py` в той же временной копии — exit 0, предел 60 s. Исходник сохранён ниже. Пять вариантов таблицы дали ожидаемые отказы/допуски. Рабочая последовательность вызвала start/retry(.50)/complete для developer, start/retry(.75)/complete для reviewer, затем return; ровно два процесса-дублёра, цена 1.25, стадия finished, новый возврат погасил попытку и создал новый ID. Подмена результата retry сохранила .73 у попытки при .50 у задачи. Все шесть опытов паспорта подтвердили отказ без изменений и идемпотентное восстановление. Используются только помощники неизменной планки, настоящие команды/SQLite и модель Git, платный поставщик подменён. Тестовые функции планки вручную не запускались; её штатный прогон — пункт 2.

**Независимое свидетельство сессии Оператора.** ANSWER-28 сообщает 229 passed на той же голове, с тем же PLAN и приложением, в семи завершённых группах с внешним пределом 55 s на группу. Включены R1, все пять групп ANSWER-26, пары/черновики/auto/стоимость/вопросы, восемь аварийных границ ANSWER-21, реальные локальные Git/SQLite для паспортов и цепочек ответов ANSWER-17/18, закреплённые проверки. Пропусков и незакрытых случаев в этих группах нет. Исполнитель — сессия, не ревьювер; предел вывода — перечисленные сценарии.

**Публикация совмещённого CI.** Доставленный ANSWER-28 связывает job `160679927479` (run `51968207796`) с фактическим checkout `8b48bfd9d42368c9a703e4503d2cfe1cbcd9d99e`: текущая голова задачи плюс `89adfdbecdccf74f720674857c9c6c6289b8474d`. Публикация `ref=74fe011cec64e98fa60d03a701736f66f72f1e9a; outcome=applied; diffs=fa3e0d312520d8b3dbedc5c2c5f924b76e3178a6fc9b26423cab185a2885da5b`, исчерпывающий состав из одного приложения. Сохранённый PLAN blob `f113ceae84d4fc546e5dc25bc55e22cdb24a21db` и его SHA-256 совпали с локальным файлом. Четыре части: 2808 + 3577 + 3521 + 3424 = 13 330 passed, 4 skipped; отдельно 90 инвариантов. Это актуальное свидетельство Пульта/CI, доставленное Оператором; ревьювер не заявляет собственный повтор полного набора. Пропуски и будущая main не подтверждены. Применимость и локальный сценарий не подменяют смысловую приёмку и результат будущего мержа.

Точечно прочитан docs/operator-session.md:184–317,386–435 для сверки исполнителей, состава закрепления и границы публикации applied; это нормативная проверка evidence-контракта, без обхода репозитория. Передача результата — настоящий REVIEW, дальнейшая приёмка — штатные гейты.

`python3 scripts/guard.py <каталог-документов>/REVIEW.md <каталог-документов>/NOTE-reviewer.md` — GUARD: ок (2 файлов); записка штатно пропущена.

## Предложения системе

Повторяется наблюдение первой итерации: для адресной проверки совмещённого дерева нет команды Пульта, поэтому использована временная копия git archive с единственным приложением. Нужна штатная выборочная проверка приложения с фиксацией состава. Исходник диагностики сохранён в REVIEW, знание не зависит от временного файла.

Доставка независимых свидетельств и applied-публикации через ANSWER-28 закрыла прежний пробел пакета; отдельного повторного запроса не требуется.

## Воспроизведение адресной диагностики

Исполнялось в отдельном git archive текущего HEAD после наложения неизменного приложения. Рядом находились неизменные test_review_checkpoint_routes.py и markers.py из подтверждённой планки. Воспроизводится только диагностика на временных стендах; рабочие код и тесты не меняются.

```python
import contextlib, io, json
from types import SimpleNamespace
from unittest.mock import patch
import test_review_checkpoint_routes as routes
from orchestrator import store, runner, fsm, review_checkpoint as rule, artifact_branch
from tests.sandbox import isolate_keychain_and_role

@contextlib.contextmanager
def cycle():
    gen = routes.cycle.__wrapped__()
    env = next(gen)
    try:
        with contextlib.ExitStack() as stack:
            isolate_keychain_and_role(SimpleNamespace(addCleanup=stack.callback))
            yield env
    finally:
        gen.close()

results = {}
with contextlib.redirect_stdout(io.StringIO()):
    matrix_rows = {
        "empty": "| | | | | |",
        "partial": "| Property | old | yes | | keep |",
        "separator": "|---|---|---|---|---|",
        "valid": "| Property | old | yes | check | keep |",
        "escaped": r"| Property \| other | old | yes | check | keep |",
    }
    for label, row in matrix_rows.items():
        with cycle() as env:
            opened = routes.open_gate(env)
            text = routes.operator_text(opened)
            text = text.replace("| Запись причины | Лимит возвратов | Да | Повтор отказа | Сохранить |", row)
            sha = routes.submit(env, text)
            output = routes.approve_once(env, opened["checkpoint"]["id"], sha)
            saved = routes.facts_for(env)
            granted = saved["attempt"] is not None
            assert granted == (label in {"valid", "escaped"}), (label, output)
            assert saved["spent_usd"] == 0
            results["matrix_" + label] = dict(granted=granted, state=saved["state"])

    with cycle() as env:
        opened = routes.open_gate(env)
        routes.authorize_one(env, opened)
        events = []
        original = rule.attempt
        def observe(facts, event):
            result = original(facts, event)
            events.append(dict(kind=event["kind"], role=event.get("role"), cost=event.get("cost_usd")))
            return result
        with patch.object(rule, "attempt", side_effect=observe), patch.object(
                runner, "spawn_agent", side_effect=[routes.fake_step(.5), routes.fake_step(.75)]) as spawn:
            routes.outcome(runner.cmd_run, env.TASK, "review2-dev")
            saved = routes.facts_for(env)
            assert saved["attempt"]["stage"] == "reviewer"
            assert saved["attempt"]["spent_usd"] == .5
            routes.outcome(fsm.cmd_advance, env.TASK)
            routes.outcome(fsm.cmd_advance, env.TASK)
            env.write_review("approved", 4)
            routes.outcome(runner.cmd_run, env.TASK, "review2-reviewer")
            saved = routes.facts_for(env)
            assert saved["attempt"]["stage"] == "finished"
            assert saved["attempt"]["spent_usd"] == 1.25
            routes.outcome(fsm.cmd_advance, env.TASK)
            routes.outcome(fsm.cmd_reject, env.TASK, "next return")
            saved = routes.facts_for(env)
            assert saved["attempt"] is None and saved["checkpoint"]["id"] != opened["checkpoint"]["id"]
            assert spawn.call_count == 2
        assert [e["kind"] for e in events] == ["start", "retry", "complete", "start", "retry", "complete", "return"], events
        results["surface_sequence"] = events

    with cycle() as env:
        opened = routes.open_gate(env)
        routes.authorize_one(env, opened)
        original = rule.attempt
        def changed_result(facts, event):
            result = original(facts, event)
            if event["kind"] == "retry" and event.get("cost_usd") == .5:
                result["attempt"]["spent_usd"] = .73
            return result
        with patch.object(rule, "attempt", side_effect=changed_result), patch.object(
                runner, "spawn_agent", side_effect=[routes.fake_step(.5)]) as spawn:
            routes.outcome(runner.cmd_run, env.TASK, "review2-cost")
            saved = routes.facts_for(env)
            assert saved["spent_usd"] == .5 and saved["attempt"]["spent_usd"] == .73
            assert spawn.call_count == 1
        results["surface_result"] = dict(task_cost=saved["spent_usd"], attempt_cost=saved["attempt"]["spent_usd"])

    for boundary in ("before", "after"):
        for cmd in ("run", "approve", "approve_sha"):
            with cycle() as env:
                routes.accepted(env)
                env.set_state("verifying")
                original = artifact_branch.publish_prepared
                def interrupt(*args, **kwargs):
                    if boundary == "after":
                        original(*args, **kwargs)
                    raise RuntimeError("injected interruption")
                with patch.object(artifact_branch, "publish_prepared", side_effect=interrupt):
                    try:
                        routes.outcome(fsm.cmd_reject, env.TASK, "review2 interrupted return")
                    except RuntimeError as exc:
                        assert str(exc) == "injected interruption"
                    else:
                        raise AssertionError("fault did not occur")
                before = routes.facts_for(env)
                assert before["checkpoint"].get("passport_pending")
                fixed = env.task_row()["fixed_sha"]
                with patch.object(artifact_branch, "publish_prepared", wraps=original) as publication, patch.object(
                        runner, "spawn_agent", side_effect=AssertionError("unexpected role")) as spawn:
                    output = (routes.outcome(runner.cmd_run, env.TASK) if cmd == "run" else
                              routes.outcome(fsm.cmd_approve, env.TASK, fixed) if cmd == "approve_sha" else
                              routes.outcome(fsm.cmd_approve, env.TASK))
                    assert "advance" in output, output
                    assert routes.facts_for(env) == before and env.task_row()["fixed_sha"] == fixed
                    assert publication.call_count == spawn.call_count == 0
                routes.outcome(fsm.cmd_advance, env.TASK)
                after = routes.facts_for(env)
                assert "passport_pending" not in after["checkpoint"]
                assert after["checkpoint"]["id"] == before["checkpoint"]["id"]
                assert after["docs_sha"] == after["checkpoint"]["docs_sha"] == env.task_row()["fixed_sha"]
                assert after["state"] == "escalated" and after["attempt"] is None
                routes.outcome(fsm.cmd_advance, env.TASK)
                assert routes.facts_for(env) == after
                results["recovery_" + boundary + "_" + cmd] = "refusal unchanged; advance recovered; repeat stable"
print(json.dumps(results, ensure_ascii=False, indent=2))
```
