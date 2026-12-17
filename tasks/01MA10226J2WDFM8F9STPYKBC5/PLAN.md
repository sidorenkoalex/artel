---
task: 01MA10226J2WDFM8F9STPYKBC5
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Согласованная проверка зон SPEC

## Подход

Добавить чистое решение spec_zone_decision и построитель события spec_zone_refusal_event в orchestrator/plan_route.py. Общий узел orchestrator/fsm.py (_spec_entry_refuses) собирает актуальные текст, ТЗ и профиль из штатного источника, вызывает единую проверку перед побочными эффектами и единожды журналирует отказ. A1 использует фактические зоны SPEC и доступные объявления приложений; готовый PLAN не требуется. Для деклараций ТЗ используется тот же разбор, что у new.

Распознавание события: соответствующее входу действие и JSON-объект steps.detail с version=1, содержащий stage, reason_code, spec_sha и explanation. spec_sha — SHA-256 точного UTF-8 текста либо null при недоступности. Чтение — json.loads (ANSWER-5). Автоматические стадии analyst_submit и operator_submit: actor=fsm, действия «переход отклонён: зоны SPEC — оформление» и «переход отклонён: зоны SPEC — решение Оператора» по классу. Ручные manual_audit, audit_return, spec_approve: actor=operator; действия соответственно «spec-audit отклонён», «approve возврата в аудит отклонён», «approve отклонён». Текст пояснения и путь не меняют действие класса. --note не входит в событие.

Приоритет A2: spec_unavailable (недоступный текст), profile_unavailable (недоступный профиль), route_unavailable (действительно недоступный маршрут на схеме, требующей зоны), empty_zones (пустые зоны схемы >=4), protected_direct (защищённые прямые зоны). Наличие допустимых прямых зон ТЗ делает их пропуск исправимым empty_zones даже при объявленном приложении; только недоступный маршрут самого ТЗ или конфликт его прямых зон остаются решением Оператора. Обязательность зон берётся из guard.requires_zones: схемы 1–3 сохраняют прежнее разрешение, 4–5 без зон отклоняются на всех пяти входах. Прежние предусловия команд (QUESTIONS, фиксация/SHA, непринятый fail, обязательный ANSWER) сохраняют приоритет. Общая обвязка проверки — место будущего подключения D2; D2/D4 здесь не реализуются.

Фактическая очередность для D2: сдача проходит QUESTIONS, чтение/статус SPEC и проверку грязной копии, затем A2, структурный guard, бюджет и переход. Если SPEC ещё никогда не создан (нет файла, фиксации и головы источника), advance остаётся в spec_writing без отказа A2 и позволяет прежним гейтам старта роли назвать свою причину. Недоступность существующего/зафиксированного источника остаётся отказом A2; для ветки вывод сохраняет имя SPEC.md и источник. Отсутствие текста ни в одном случае не разрешает переход. Ручной аудит: допустимость состояния, A2, бюджет и новый вход. Возврат: сверка SHA и условия ANSWER/снятия без ответа, A2, записи решений и снятие эскалации. Гейт SPEC: сверка SHA, непринятый fail, классификация упомянутых путей, A2, прежние проверки зависимостей/объявлений/деления и эффекты. Внутри каждой команды относительная очередность прежних проверок сохранена. resume и снятие бюджетной остановки общий рубеж не вызывают.

## Шаги

1. Реализовать чистые поверхности решения и события; добавить класс исправимого отказа в refusal_classes без изменения лимитов auto.
2. Подключить общий узел к сдаче SPEC, ручному аудиту, возврату из эскалации и одобрению гейта; сохранить штатные источники и порядок эффектов.
3. По мандату ANSWER-3 адаптировать только три названных метода: разделить ранний отказ FSM и настоящий вход аудитора, локально обеспечить SPEC для положительного возврата.
4. Исполнить закреплённые малые тесты и планку, тесты затронутых модулей и мутационные проверки адаптаций; обновить карту и проверить PLAN guard-ом.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2, 4 |
| 2 | 2, 4 |
| 3 | 2, 4 |
| 4 | 1, 2, 4 |
| 5 | 1, 2, 4 |
| 6 | 3, 4 |
| 7 | 3, 4 |
| 8 | 3, 4 |
| 9 | 2, 3, 4 |

## Влияние на систему

Отказ до бюджета, зон, нового визита и снятия эскалации. Подтверждение SHA остаётся прежде A2. При отказе A2 запись legitimize явного SHA и запись снятия без ANSWER не выполняются, поэтому фиксация сохранена и событие единственное. Если раньше A2 отказывает прежний гейт (fail, неклассифицированные пути, ANSWER), явное решение о SHA фиксируется как прежде; отказ A2 новых полномочий на такие гейты не получает. Защита путей, фиксация, существующие лимиты и счётчик возвратов не ослабляются. Старые схемы и техническое продолжение аудита сохраняются. Новые постоянные тесты AC-1–3 уже закреплены автором тестов; разработчик их не меняет и не дублирует. Именной мандат и матрица ANSWER-3 проверены; остальные тесты неизменны. Откат — revert итогового коммита задачи вместе с тремя адаптациями.

## Расширение зон

Пути: orchestrator/advance_gates/spec_audit.py

Основание — именной мандат Оператора в ANSWER-6.md: «Расширение зон разрешено: orchestrator/advance_gates/spec_audit.py». Расширение ограничено согласованием record_entry с источником проверенного SPEC: три входа передают уже проверенный текст, чтобы SHA содержимого, сигналы и глубина аудита относились к той же редакции, которую разрешила A2. Повторное чтение другой копии SPEC могло записать иной текст после успешной проверки.

Матрица неослабления ANSWER-6 сохраняется: SHA считается по содержимому, сигналы не фильтруются, новый визит отменяет прежний вердикт и записывается ровно один раз. Подтверждение — ранее завершённая матрица sources (12/12: три входа × диск/ссылка × краткий/полный), закреплённая планка (47 passed) и проверки аудита/фиксации/путей (63 passed, 15 subtests passed), описанные ниже. Новых изменений кода и тестов это оформление не вносит.

## Риски

Различие дискового и веточного источников; раннее журналирование существующих проверок; ошибочное назначение платного исправления при конфликте ТЗ. Эти границы проверяет закреплённая разовая планка AC-4–17. Полный tests/ оставлен CI и приёмке по контракту роли.

## Предложения системе

- plank-run / _pult.artifact_text: разовая проверка AC-12 читает PLAN только из ссылки документов, а первый PLAN разработчика сохраняется туда лишь после шага. Первый прогон: 25 passed, один отказ «PLAN … ещё не создан» при существующем локальном PLAN. Нужна штатная проверка новых артефактов текущего шага без ручного коммита ссылки; тест и ссылку роль не меняет.

- Песочница запрещает создание repo/.git/worktrees/<id>/index.lock: git add завершился Operation not permitted. Это штатный путь автокоммита пульта, но _pult.branch_diff читает только HEAD и не видит адаптации до конца шага. Нужна согласованная проверка диффа текущего worktree штатной командой, без обхода песочницы.

- Изолированный сбор tests/test_refusal_classes.py зависит от порядка импортов: fixation → workspace → lease → artifact_branch обращается к FIXATION_AUTHOR_NAME до определения. Предложение отдельной диагностики: проверить самостоятельный импорт fixation и убрать цикл без изменения гейтов.
- У роли нет авторизованного read-only входа для сводки всех jobs CI: gh run view отказал до запроса, публичный API через веб-инструмент также недоступен. Нужна штатная команда чтения сводки CI или её доставка в бриф возврата.

## Реализация и сохранность

| Гарантия | Фактическое место и проверка |
|---|---|
| Форма A1, актуальная защита, владелец отказа | orchestrator/plan_route.py:35; закреплённый tests/test_spec_zone_decision.py, 144 passed |
| Поля и действия события D4 | orchestrator/plan_route.py:93; JSON сохраняется orchestrator/fsm.py:1442; малые AC-3 и планка команд |
| Все пять входов, ранний отказ, бюджет/зоны/эскалация | orchestrator/fsm_advance.py:137; orchestrator/fsm.py:1500,1900,2314; test_commands и 25 поведенческих проверок test_fresh_inputs |
| Защищённый случай: ранний отказ, настоящий полный промпт, нет краткого, конкретный случайный путь | tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:908; метод прошёл и покраснел на обеих мутациях |
| Гейты: обязательный gates.yaml, ранний отказ, полный промпт/категория, случайный разрешённый путь категории | тот же файл:1076; метод прошёл и покраснел на обходе отказа и потере категории |
| Возврат: локальный валидный SPEC, исходное ненулевое число входов, прирост ровно один; без SPEC эскалация сохраняется | tests/test_spec_audit_gate.py:95; метод прошёл и покраснел на пропуске отказа/записи входа |
| Остальные методы и общие фикстуры | AST-сверка test_adaptations прошла до проверки закоммиченного diff; изменены только три разрешённых метода |
| --note не меняет отказ и не пишет указание | неизменённый test_ac8_soft_refusal_with_note_journals_same_refusal_only — 1 passed; также AC-11/12 планки |
| Старые маршруты и продолжение прежнего визита | test_legacy — 1 passed, сравнительная матрица с чистой базой |
| Ограниченный auto, сохранность лимитов и счётчика возвратов | test_auto — 6 passed, без правок auto.py и лимитов |

## Проверки первого шага (до возврата из verifying)

Все команды выполнялись в worktree задачи. Полный tests/ не запускался. Малые тесты и три существующих адаптации составляют постоянное покрытие; новых сценариев и дубликатов закреплённых тестов нет.

- `python3 -m pytest tests/test_spec_zone_decision.py tests/test_refusal_classes.py -q -p no:cacheprovider -p timeout -o timeout=120`: 147 passed, 16 subtests passed. После исправления совместимости схем повтор файла spec_zone_decision: 144 passed.
- `python3 -m pytest tests/test_spec_audit_gate.py tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py -q -p no:cacheprovider -p timeout -o timeout=120`: 35 passed, два падения адаптаций из-за подготовки без записи перехода. Подготовка исправлена внутри этих методов. Повтор только трёх адаптаций через те же файлы и `-k 'test_ac9_protected_path_switches_to_full_review or test_ac9_path_category_share0_switches_to_full_review or test_return_from_escalation_into_audit_records_a_new_entry'`: 3 passed, 32 deselected, 4 subtests passed (22.67 с).
- `python3 -m pytest tests/test_01m6kwkz8gkzzfabdg8qc9rdjf_spec_gate_note.py -k test_ac8_soft_refusal_with_note_journals_same_refusal_only -q -p no:cacheprovider -p timeout -o timeout=120`: 1 passed, 24 deselected.
- Планка запускалась только `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA10226J2WDFM8F9STPYKBC5 <файл>`: test_commands.py — 11 passed; test_fresh_inputs.py — 25 passed, 1 failed на отсутствующем в ссылке PLAN; test_auto.py — после исправления класса 6 passed; test_legacy.py — после исправления старой схемы 1 passed; test_adaptations.py — 3 failed только на отсутствии изменений в закоммиченном branch_diff. Планка и её помощники неизменны.
- Мутации — только временные mock.patch в отдельном процессе, с явными node-id трёх адаптаций в CLI и `pytest.main(sys.argv[1:])`, `-p no:cacheprovider -p timeout -o timeout=120`. Обход отказа spec_zone_decision: три ожидаемых падения (оба ранних входа и отсутствие SPEC при возврате). Скрытие конкретного пути в signals и замена имени «гейты»: два ожидаемых падения точных assertIn при сохранённом полном разборе. Удаление record_entry при возврате: ожидаемое падение `1 != 2`. Подмены сняты при завершении контекстов; файлы реализации для этих мутаций не изменялись. Первый вызов pytest.main без CLI-целей был корректно отклонён сторожем до сбора; повтор явно называл только нужные node-id, сторож не отключался.
- `python3 scripts/codebase_map.py`: карта обновлена. `git diff --check`: без замечаний. `python3 scripts/guard.py <каталог документов>/PLAN.md`: успешно на draft и ready.

Четыре локальных отказа проверок поставки не объявляются зелёными: помощник читает только сохранённую ревизию и HEAD. После штатного автокоммита пультом нужны повторные `plank-run ... test_fresh_inputs.py` и `plank-run ... test_adaptations.py`. Ручной коммит ссылки, обход песочницы, подмена _pult и правка закреплённых проверок не выполнялись.

Дополнительная проверка после переноса записи legitimize за A2: `python3 -m pytest tests/test_git_fixation.py tests/test_fsm_spec_gate_path_check.py -q -p no:cacheprovider -p timeout -o timeout=120 --tb=short` — 28 passed (63.25 с). Код оставлен незакоммиченным для штатного автокоммита пульта; git-ссылки роли не менялись, мерж не выполнялся.

## Исправление возврата из verifying

1. Восстановить совместимый вход проверки защищённых зон и прежние приоритеты диагностики до готовности SPEC.
2. Согласовать обязательность зон схем 3/4/5 с guard и исправимость пропуска прямых зон смешанного ТЗ.
3. Передать проверенный текст в record_entry на трёх входах по ANSWER-6; сохранить SHA содержания, сигналы и глубину.
4. Проверить указанные регрессии CI, закреплённую планку, раздельные источники и фиксацию SHA на ранних отказах; тесты не менять.

### Наблюдение текущего шага

gh run view 49983830509 --repo sidorenkoalex/artel --json jobs,headSha,conclusion: код 4, gh не авторизован в окружении роли. Все части удалённого CI пока не прочитаны; вход и окружение не менялись. Указанные в возврате регрессии проверяются адресно. Предложение системе: доставлять сводку всех jobs и падений CI в бриф возврата, чтобы роль могла проверить её без личной авторизации Оператора.

### Воспроизводимый разовый стенд возврата

Штатная планка неизменна. Дополнительный опыт причин возврата использует SpecAuditSandbox и публичные команды, без вызовов ролей. Скрипт сохранён ниже для повторения; временный исполняемый файл — /private/tmp/artel-a2-return-probe.py. Параметры запуска: sources, schemas, fixation, repair.

```python
"""Разовый опыт возврата A2; запускается из worktree, без платных ролей."""
import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path.cwd()))
from orchestrator import artifact_source, auto, config, fixation, fsm, gitcmd, plan_route, runner, store, yamlmini
from tests.sandbox import patch_pult_sleep
from orchestrator.advance_gates import spec_audit
from tests.test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow import SpecAuditSandbox

STAGES = {
    "analyst_submit": (fsm.cmd_advance, "spec_writing", "spec_audit"),
    "operator_submit": (fsm.cmd_advance, "spec_writing", "spec_gate"),
    "manual_audit": (fsm.cmd_spec_audit, "spec_gate", "spec_audit"),
    "audit_return": (fsm.cmd_approve, "escalated", "spec_audit"),
    "spec_approve": (fsm.cmd_approve, "spec_gate", "tests_writing"),
}

@contextlib.contextmanager
def stand():
    s = SpecAuditSandbox()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            s.setUp()
        yield s
    finally:
        s.doCleanups()


def setup(s, stage):
    task = s.new_task(tz=None if stage == "operator_submit" else "Зоны: app/core.py")
    s.set_state(task, STAGES[stage][1])
    if stage == "audit_return":
        store.update_task(store.db(), task, escalated_from="spec_audit", answer_baseline=0)
        s.add_answer(task, 1, "Продолжение согласовано.")
    return task


def invoke(s, task, stage, **kwargs):
    with mock.patch.object(runner, "cmd_run", side_effect=AssertionError("платный запуск")):
        return s.run_cmd(STAGES[stage][0], task, **kwargs)


def entries(s, task):
    return [r for r in s.steps(task) if r["action"] == spec_audit.ENTRY_ACTION]


def source_matrix():
    for stage in ("analyst_submit", "manual_audit", "audit_return"):
        for foreign in (False, True):
            for full in (False, True):
                with stand() as s:
                    task = setup(s, stage)
                    good = s.spec(task, zones="tests/unit.py" if full else "app/core.py", budget=30)
                    bad = s.spec(task, zones="skills/spec-authoring.md", budget=49)
                    s.commit_docs(task, {"SPEC.md": good if foreign else bad}, "редакция ссылки")
                    disk = s.root / "tasks" / task
                    disk.mkdir(parents=True, exist_ok=True)
                    (disk / "SPEC.md").write_text(bad if foreign else good)
                    for name in ("TZ.md", "ANSWER-1.md"):
                        text = s.ref_text(task, name)
                        if text is not None:
                            (disk / name).write_text(text)
                    with mock.patch.object(artifact_source, "resolve", return_value=(s.ref(task), foreign)), mock.patch.object(gitcmd, "on_foreign_branch", return_value=foreign):
                        store.record_fixation(store.db(), task)
                        n = len(entries(s, task))
                        out = invoke(s, task, stage)
                        assert s.state(task) == "spec_audit", out
                        assert len(entries(s, task)) == n + 1
                        entry = spec_audit.entry(store.db(), task)
                        signals = spec_audit.signals(good, yamlmini.frontmatter(good), "", [])
                        assert entry == dict(sha=spec_audit.blob_sha(good), signals="; ".join(signals) if signals else "нет", full=full), entry
                        assert entry["sha"] != spec_audit.blob_sha(bad)
                        assert "skills/spec-authoring.md" not in entry["signals"]
                        print("SOURCE", stage, "ref" if foreign else "disk", "full" if full else "short", "PASS", entry["sha"])


def schema_matrix():
    for version in (3, 4, 5):
        for stage in STAGES:
            with stand() as s:
                task = setup(s, stage)
                text = s.spec(task).replace("schema_version: 5", f"schema_version: {version}").replace("zones: app/core.py\n", "")
                s.commit_docs(task, {"SPEC.md": text}, "схема без зон")
                before = dict(s.row(task))
                count = len(s.steps(task))
                out = invoke(s, task, stage)
                if version == 3:
                    assert s.state(task) == STAGES[stage][2], out
                else:
                    assert dict(s.row(task)) == before, out
                    new = [r for r in s.steps(task)[count:] if r["actor"] != "lease"]
                    assert len(new) == 1, new
                    assert json.loads(new[0]["detail"])["reason_code"] == "empty_zones", out
                print("SCHEMA", version, stage, "PASS")


def fixation_matrix():
    for obstacle in ("fail", "paths", "answer", "unanswered", "a2_gate", "a2_return"):
        if len(sys.argv) > 2 and obstacle not in sys.argv[2:]:
            continue
        for explicit in (False, True):
            with stand() as s:
                stage = "audit_return" if obstacle in ("answer", "unanswered", "a2_return") else "spec_approve"
                task = setup(s, stage)
                if obstacle == "answer":
                    store.update_task(store.db(), task, answer_baseline=1)
                if obstacle == "unanswered":
                    store.update_task(store.db(), task, answer_baseline=None)
                    store.journal(store.db(), task, "operator", fsm.ANSWER_CREATED_ACTION_PREFIX, "старый ответ")
                    store.journal(store.db(), task, "fsm", "state -> escalated", "нужен ответ роли")
                    store.journal(store.db(), task, "fsm", fsm.ARTIFACT_ESCALATION_ROLE_STEP_MARKER, "вопрос роли")
                if obstacle == "fail":
                    store.journal(store.db(), task, "fsm", spec_audit.VERDICT_ACTION, "вердикт fail")
                old = s.row(task)["fixed_sha"]
                text = s.spec(task, zones="skills/spec-authoring.md")
                if obstacle == "paths":
                    path = s.root / "app" / "unlisted.py"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("# fixture\n")
                    text = text.replace("Требование фикстуры", "Другой путь app/unlisted.py. Требование фикстуры")
                s.commit_docs(task, {"SPEC.md": text}, "новая непринятая голова")
                current = s.ref_head(task)
                assert current != old
                store.update_task(store.db(), task, fixed_sha=old)
                before = dict(s.row(task))
                count = len(s.steps(task))
                out = invoke(s, task, stage, **({"sha": current} if explicit else {}))
                expected = dict(before)
                if explicit and not obstacle.startswith("a2"):
                    expected["fixed_sha"] = current
                assert dict(s.row(task)) == expected, (obstacle, explicit, out)
                new = [r for r in s.steps(task)[count:] if r["actor"] != "lease"]
                accepted = [r for r in new if r["action"] == fixation.LEGITIMIZED_ACTION]
                assert len(accepted) == int(explicit and not obstacle.startswith("a2")), [dict(r) for r in new]
                if explicit and obstacle.startswith("a2"):
                    assert len(new) == 1
                    assert json.loads(new[0]["detail"])["reason_code"] == "protected_direct"
                if explicit and obstacle == "unanswered":
                    assert any(r["action"] == fsm.APPROVE_NO_ANSWER_REFUSED_ACTION for r in new), out
                print("FIXATION", obstacle, "explicit" if explicit else "implicit", "PASS")


def repair_matrix():
    profile = dict(target="artel", canary=False, route_available=False, protected_paths=["skills/"])
    spec = "---\nschema_version: 5\n---\n"
    base = dict(command="advance", state="spec_writing", next_state="spec_audit", role="analyst")
    for tz, code, owner in (
        ("Зоны: app/core.py\nПриложением: skills/spec-authoring.md", "empty_zones", "чинит роль"),
        ("Приложением: skills/spec-authoring.md", "route_unavailable", "чинит Оператор"),
        ("Зоны: skills/spec-authoring.md\nПриложением: skills/spec-authoring.md", "route_unavailable", "чинит Оператор"),
    ):
        result = plan_route.spec_zone_decision(spec, profile, dict(base, tz_text=tz))
        assert (result["reason_code"], result["owner"]) == (code, owner), result
        print("REPAIR", code, owner, "PASS")

def auto_matrix():
    for repair in (True, False):
        with stand() as s:
            task = s.new_task(tz="Зоны: app/core.py\nПриложением: skills/spec-authoring.md")
            text = s.spec(task).replace("zones: app/core.py\n", "")
            s.commit_docs(task, {"SPEC.md": text}, "прямые зоны пропущены")
            calls = []
            limits = (config.AUTO_MAX_STEPS, config.AUTO_STALL_STEPS_LIMIT, config.SPEC_AUDIT_FAIL_RETURNS)
            def role_step(tid, session_id=None):
                role = runner.step_role(s.row(tid))
                calls.append(role)
                assert calls.count("analyst") <= 1
                if role == "analyst" and repair:
                    fixed = text.replace("schema_version: 5", "schema_version: 5\nzones: app/core.py")
                    s.commit_docs(task, {"SPEC.md": fixed}, "зоны восстановлены")
                elif role == "spec_auditor":
                    s.set_state(task, "spec_gate")
                store.journal(store.db(), task, role, "agent run finished", "rc=0")
            with mock.patch.object(runner, "cmd_run", side_effect=role_step), patch_pult_sleep(lambda *_: None):
                out = s.run_cmd(auto.cmd_auto, task)
            assert calls == (["analyst", "spec_auditor"] if repair else ["analyst"]), (calls, out)
            assert s.state(task) == ("spec_gate" if repair else "spec_writing"), out
            assert spec_audit.return_count(store.db(), task) == 0
            assert limits == (config.AUTO_MAX_STEPS, config.AUTO_STALL_STEPS_LIMIT, config.SPEC_AUDIT_FAIL_RETURNS)
            print("AUTO", "repaired" if repair else "unchanged", "PASS", calls)

{"sources": source_matrix, "schemas": schema_matrix, "fixation": fixation_matrix, "repair": repair_matrix, "auto": auto_matrix}[sys.argv[1]]()
```

### Промежуточные результаты возврата

- Три модуля регрессий и tests/test_spec_zone_decision.py: 155 passed, одно падение начальной остановки auto; после уточнения отсутствия первой фиксации/источника повтор единственного упавшего метода — 1 passed. Все 144 закреплённые малые проверки прошли, тесты не менялись.
- Полная закреплённая планка: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA10226J2WDFM8F9STPYKBC5` — 47 passed, код 0 (94.51 с). Все пять файлов: adaptations 3, auto 6, commands 11, fresh_inputs 26, legacy 1. Прежние четыре ограничения первого шага сняты автокоммитом пульта; в этом шаге они зелёные.
- Разовый стенд `sources`: 12/12. Раздельно analyst_submit/manual_audit/audit_return × диск/ссылка × краткий/полный. Выбранный разрешённый текст определяет точный blob SHA, полный список сигналов и глубину; запрещённая другая копия не влияет. Число входов растёт ровно на один. Обратные стороны (выбран запрещённый источник, другая копия разрешена) и недоступность обеих ветвей источника проверены неизменённым test_fresh_inputs.py планки.
- `schemas`: 15/15. Схема 3 без зон допускается на всех пяти входах, схемы 4 и 5 получают один отказ A2 empty_zones до изменения строки задачи на каждом входе. Guard не изменён.
- `repair`: 3/3. Две строки ТЗ «Зоны: app/core.py» и «Приложением: skills/spec-authoring.md» дают при пропуске зон empty_zones/«чинит роль»; только приложение либо защищённая прямая зона ТЗ дают route_unavailable/«чинит Оператор».
- Первый вариант опыта fixation/paths не создавал упомянутый файл в песочнице: прежний guard классифицирует только существующие пути, поэтому он не сработал и команда корректно дошла до A2. Подготовка самостоятельного опыта исправлена созданием app/unlisted.py в изолированной песочнице; код guard и тесты не менялись.

- Разовый `auto`: 2/2. Пропуск app/core.py при явном приложении: исправляющая подмена получает один шаг analyst, затем spec_auditor; неизменяющая — ровно один analyst и остановка spec_writing. Лимиты и счётчик возвратов сохранены.
- `fixation`: 12/12 контрольных исходов (6 причин × явный/неявный SHA). Для fail, неклассифицированного существующего пути, нехватки обязательного ANSWER и отсутствия ответа на требование шага роли явный SHA сохраняется с одной записью legitimize. Для A2 на spec_gate и возврате SHA остаётся прежним, событие A2 единственное. Без явного SHA первым отказывает прежняя сверка SHA. Подготовка unanswered сначала несла неверное имя события создания ANSWER; исправлена на штатный ANSWER_CREATED_ACTION_PREFIX, код продукта не менялся.
- Прямой запуск tests/test_refusal_classes.py отдельно дал ошибку сбора: цикл imports fixation → workspace → lease → artifact_branch, обращение к ещё не объявленному FIXATION_AUTHOR_NAME. Новый код проверки зон в стеке ошибки отсутствует; штатная для задачи команда проверяет этот файл вместе со spec_zone_decision, как в предыдущем шаге. Это наблюдение о зависимости сбора от порядка импортов, а не разрешение менять фиксацию или тесты.
- Запуск прежнего --note по ошибочно названному классу SpecGateNoteTest дал «not found», тесты не исполнялись; повтор использует прежний отбор метода через -k.

- Дополнительно: `python3 -m pytest tests/test_spec_zone_decision.py tests/test_refusal_classes.py -q -p no:cacheprovider -p timeout -o timeout=120 --tb=short` — 147 passed, 16 subtests passed (0.23 с); прежний --note через -k — 1 passed, 24 deselected (2.80 с).
- Проверка неизменности базового дефекта: из `git archive 82eb81e orchestrator scripts` во временном каталоге выполнен только `python3 -c "from orchestrator import fixation"`, без tests/. Код 1, тот же AttributeError FIXATION_AUTHOR_NAME на artifact_branch.py:413. Это существовавший до A2 цикл импортов, правки его файлов вне зоны задачи не выполнялись.
- `python3 scripts/codebase_map.py` — успешно; `python3 scripts/plan_appendix_ci.py --check-workflow .github/workflows/ci.yml` — шаг приложений на месте в обоих jobs; `git diff --check` и guard текущего PLAN — успешно.


### Итог проверок текущего шага

`python3 -m pytest tests/test_spec_audit_gate.py tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py tests/test_git_fixation.py tests/test_fsm_spec_gate_path_check.py -q -p no:cacheprovider -p timeout -o timeout=120 --tb=short` — **63 passed, 15 subtests passed**, 378.31 с, код 0. Прогон завершён в переднем плане, менее 10 минут. Незавершённых прогонов нет.

Все запланированные локальные проверки A2 завершены: закреплённая планка 47 passed; малые проверки и классы 147 passed/16 subtests; указанные регрессии трёх модулей прошли с повтором единственного исправленного падения; прежний --note прошёл; дополнительные матрицы 44/44 исхода (12 источников + 15 схем + 12 фиксаций + 3 ответственности + 2 auto). Новых правок tests/ и acceptance_tests/ нет. Мутации уже адаптированных методов повторно исполнила неизменённая планка test_adaptations.py; новых постоянных тестов не добавлено по прямому ограничению возврата.

Фактические места исправлений: orchestrator/fsm.py:1429,1439,1468 (общий профиль и совместимый вход); orchestrator/plan_route.py:73 (обязательность зон и исправимость); orchestrator/fsm_advance.py:222 (отсутствие первого документа); orchestrator/advance_gates/spec_audit.py:146 (проверенный текст входа). Явный SHA на четырёх ранних отказах сохраняется в обработчиках approve, все три вызова record_entry получают тот же проверенный spec_text.

Карта пересоздана, `git diff --check` чист; `python3 scripts/guard.py <каталог документов>/PLAN.md` проходит со статусом escalate. Изменены только четыре файла реализации и docs/codebase-map.md. Мерж, пуш, изменение ссылок задачи и коммит роли не выполнялись; незакоммиченный код оставлен штатному checkpoint пульта. Итоговый статус escalate обусловлен только двумя вопросами ниже, а не красными локальными проверками A2.

## Закрытие эскалации по ANSWER-7

Оба вопроса предыдущего шага закрыты. Полная сводка CI получена от Оператора; старый цикл импорта fixation подтверждён на двух исходниках и вынесен за пределы A2. Новых прав на код или тесты ответ не даёт. Упоминания status: escalate и недоступности сводки в разделах предыдущих шагов выше — история, текущий статус PLAN — ready.

Перед записью документов команда `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA10226J2WDFM8F9STPYKBC5` подтвердила in_dev и назначенную ветку. REVIEW.md отсутствует. Текущий HEAD — `f5ab3c589409274071b94974e79f9ed41eec8255`: штатный checkpoint исправлений предыдущего шага; рабочее дерево чистое. Сверен diff `eb5fdfd31..f5ab3c589` по четырём файлам реализации. Новые изменения кода не нужны: причина возврата закрывается полученной полной сводкой и её сопоставлением с уже проверенными исправлениями.

### Полная сводка CI 49983830509

Источник — ANSWER-7, проверка Оператором через GitHub Actions API. SHA этого прогона — `eb5fdfd310e1d7ae176439fc1e48e0d269c3d92f`, общий результат failure; это исходник до исправлений, не результат текущего HEAD.

| Job ID | Задание | Итог |
|---|---|---|
| 154071046411 | Валидация артефактов | success |
| 154071046706 | Линт парсинга id задачи | success |
| 154071046707 | Линт утечки GUID пула | success |
| 154071046708 | Класс пуша | success |
| 154071046858 | Enforcement конфигов | success |
| 154071049330 | Свежесть карты кодовой базы | skipped |
| 154071184419 | Часть полного набора 1/4 | failure, два падения ниже |
| 154071184461 | Часть полного набора 4/4 | success |
| 154071184473 | Инварианты на минимальном Python | success |
| 154071184497 | Часть полного набора 3/4 | failure, одно падение ниже |
| 154071184507 | Часть полного набора 2/4 | success |
| 154075195882 | Синтаксис и тесты оркестратора | failure вследствие частей |

### Сопоставление всех падений с исправлением

| Часть и точный node-id | Исправление в текущем HEAD | Уже выполненная проверка |
|---|---|---|
| 1/4: `tests/test_fsm_branch_correct_status_reads.py::RequiredArtifactMissingOnBranchTest::test_spec_writing_refuses_when_branch_exists_without_spec_md` | `orchestrator/fsm_advance.py:230`: при недоступном SPEC ветки сохранена диагностика источника с именем SPEC.md; переход остаётся запрещённым | Предыдущий адресный прогон трёх регрессионных модулей и spec_zone_decision: этот метод прошёл; суммарно 155 passed, единственное падение относилось к auto ниже |
| 1/4: `tests/test_01m5tbcy7wtn121s136xp2c6sr_auto_stop.py::test_ac11_auto_stops_on_envelope_with_its_hint` | `orchestrator/fsm_advance.py:225`: до первого документа, при отсутствии фиксации и головы источника advance оставляет прежним гейтам старта возможность назвать отказ конверта | После уточнения условия повтор именно этого упавшего метода: 1 passed; результат сохранён выше в промежуточных результатах возврата |
| 3/4: `tests/test_project_protected_paths.py::ProjectPerimeterTest::test_spec_gate_zones_by_project_perimeter` | `orchestrator/fsm.py:1439`: восстановлен совместимый вход через общую проверку A2 и актуальный профиль; недоступный профиль называет проект | Тот же адресный прогон: метод прошёл, входит в 155 passed |

Полнота перечня подтверждена ANSWER-7: других падений в четырёх частях нет. `git diff 82eb81eff18bcf788a79e5d3d349fc6a3b690f7b HEAD -- tests/test_fsm_branch_correct_status_reads.py tests/test_01m5tbcy7wtn121s136xp2c6sr_auto_stop.py tests/test_project_protected_paths.py` пуст: все три файла и их утверждения сохранены. В текущем шаге тесты не запускались повторно по решению ANSWER-7 о недублировании завершённых проверок неизменной головы.

Полная закреплённая планка 47 passed, малые проверки с классами 147 passed/16 subtests, модули аудита/фиксации/путей 63 passed/15 subtests и дополнительные матрицы 44/44 остаются результатами предыдущего шага на исправлении. Старый CI не объявляется зелёным; CI текущего HEAD проверит пульт после штатной отправки. Полный tests/, публикации, merge, правки тестов, фиксации или окружения в текущем шаге не выполнялись.

Проверка оформления текущего шага: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA10226J2WDFM8F9STPYKBC5/PLAN.md` — GUARD: ок (1 файлов); `git diff --check` — код 0. PLAN переведён в ready, поле question снято; обновлена только записка developer. Кодовая карта уже обновлена checkpoint предыдущего шага, новых правок Python нет.


## Закрытие отказа оформления расширения зон

Добавлен обязательный раздел «Расширение зон» со строкой «Пути: orchestrator/advance_gates/spec_audit.py», обоснованием и ссылкой на мандат ANSWER-6. Штатный разборщик orchestrator.advance_gates.zones._plan_zones_extension_paths вернул ровно этот путь; перечень сопоставлен с мандатом через mandate.elements, совпадение подтверждено. Полный переход advance в шаге не выполнялся.

`python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA10226J2WDFM8F9STPYKBC5/PLAN.md` — GUARD: ок (1 файлов). `git diff --check` — код 0; рабочее дерево кода чистое. Изменены только PLAN и собственная записка developer. Статус PLAN — ready. Завершённые тестовые прогоны неизменной реализации не повторялись согласно ANSWER-7; регенерация карты не требуется, Python-файлы не менялись.
