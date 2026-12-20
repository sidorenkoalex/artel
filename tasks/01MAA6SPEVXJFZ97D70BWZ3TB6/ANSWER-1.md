---
task: 01MAA6SPEVXJFZ97D70BWZ3TB6
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

1. Вариант А по QUESTIONS от 20.12. Оператор поручил обновить D1 на 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf и продолжить подготовку SPEC. Сопоставьте с HEAD задачи перед использованием. В качестве основания для текущей базы используйте следующий пакет вместо прежнего численного отчёта из ТЗ. Прежняя версия подтверждает только старую базу. Проверяемый участок и границы полномочий те же. Расширения зон, изменения согласованных критериев, смягчения аудита, новой пробной правки аналитиком и повышения бюджета нет.

На этапе подготовки SPEC (spec_writing) планки и приложений PLAN ещё нет, их хеши неприменимы. Проверенная версия документов e0cad24f3b08bc082cc68a2bf18305e9922ca109. Контрольные журналы и точные команды указаны ниже. После регистрации origin/main менялся только в docs/roadmap.md и docs/backlog.md, рабочая версия этой задачи по-прежнему 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf.

## Матрица неослабления

| Что меняется | Прежнее свойство | Сохранение | Чем покрыто после | Решение |
|---|---|---|---|---|
| База опыта | Полнота набора на фактической базе | Да | verified.json, четыре части по scripts/ci_suite_parts.py с кратностью | Сохранить, отчёт ниже |
| Рубеж approve | Отрицательный аудит имеет приоритет | Да | orchestrator/fsm.py:1564, tests/test_spec_audit_gate.py:38, случаи audit-fail-first и audit-override | Сохранить |
| Рубеж approve | Сначала проверка зон | Да | orchestrator/fsm.py:1510, случай zone-first, protected_direct | Сохранить |
| Рубеж approve | D2 проверяет объявленные зелёные AC | Да | orchestrator/fsm.py:1512, случай D2-first, green_syntax | Сохранить |
| Соседние входы | Входы аналитика и Оператора, снимок SPEC | Да | orchestrator/fsm_advance.py:235,241, tests/test_spec_audit_gate.py:142, analyst_submit и operator_submit | Сохранить |
| Соседние входы | Ручной аудит | Да | orchestrator/fsm.py:2399, случай manual_audit | Сохранить |
| Соседние входы | Возврат из эскалации в аудит | Да | orchestrator/fsm.py:2021, tests/test_spec_audit_gate.py:95, случай audit_return | Сохранить |
| Новое требование ТЗ | Структура и полнота контрактов | Да | не покрыто | ок при условии: отдельные AC для сведений аналитика, связи с AC и программной проверки всех функций и примеров |
| Новое требование ТЗ | Независимая проверка применимости вызовов | Да | не покрыто | ок при условии: отдельный AC для самостоятельных вызовов аудитора и проверки наблюдаемого результата |

При составлении SPEC перечислить точные публичные контракты, примеры и наблюдение результатов для собственных проверяемых функций этой задачи. Сохранить обязанность аудитора самостоятельно проверить их применимость.

## Предварительный опыт D1 от 20.12.2026

Исполнитель — уполномоченная сессия при Операторе. Две чистые локальные копии из отдельного зеркала базы 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf, дерево 620763dc0f41fba2286d38efdb074a790d5f5cf1. Python 3.13.12, Darwin arm64. Проба меняла только orchestrator/fsm.py в одной копии. После завершения проверена побайтовая идентичность правки, исходная копия чистая, тесты не менялись. Публикаций и платных вызовов в опыте не было.

Пин работающего пульта 2ad8627a7ba9ce31ab957c54721d04a7b965741d неизменен. Повтор сделан на фактической базе задачи, где с предыдущего опыта изменились 15 файлов тестов. На входе spec_approve после зон и D2 вводится один отказ до дальнейших эффектов одобрения. Сравнение через _approve_spec_gate до следующего рубежа и отдельно через _spec_entry_refuses. Подменены чтение текстов, профиль, вердикт аудита и дальнейший маршрут. SQLite в памяти. Внешние процессы, подключения к сети и дисковой БД запрещены при вызовах. Результаты для диска и ссылки моделируются через два режима чтения, не доказывают работу хранилища.

Тридцать парных опытов. Различаются 18 исходов. В исходном случае семь функций для 13 AC, при шести полных контрактах отказ содержит только оставшуюся функцию и связанные с ней AC. Обе формы источника. На полном описании, без функций, с нулём, false, null и без аргументов проход сохраняется. Дефекты полей, аргументов, примеров, дубль, повреждение JSON дают отказ. Принятое отклонение аудита не обходит новый контроль. Приоритеты аудита, protected_direct и green_syntax сохраняются. Для каждого отказа ровно одно событие и неизменная строка задачи. Входы analyst_submit, operator_submit, manual_audit, audit_return на общем рубеже не изменили результата. Снимок SPEC и сохранение аудита в этой пробе не подменяют проверку полного набора на новой базе.

Это проверка места отказа. Типы синтетические, точность семантики, работа будущих функций, полное согласование и обращения к поставщику не проверялись. Пробный дифф не предписывает формат реализации.

### Команды и полнота

Рабочий каталог доказательств — .artel/reports/d1-contract-61107b3-01MAA6SPEVXJFZ97D70BWZ3TB6. Скрипты, команды запуска, выбранные пути, консольные журналы, XML и списки идентификаторов сохранены у Оператора. Воспроизведение из копии указанной базы после применения точного диффа ниже. Для проверки на чистой копии использовать ту же базу без диффа.

~~~sh
zsh "$d/pairs.sh"
zsh "$d/part.sh" collect
# Для K = 1, 2, 3, 4 последовательно
zsh "$d/part.sh" "$K"
"$py" -B "$d/junit.py" "$K"
"$py" -B "$d/ids.py" "$K"
~~~

Здесь py — Python из виртуального окружения пульта, d — абсолютный каталог доказательств. pairs.sh выполняет python -B "$d/routes.py" в обеих копиях. part.sh использует штатный замок из корня пульта, внутри запускает record.py в пробной копии. Для каждой части список создаёт python -B scripts/ci_suite_parts.py select --part "$K" --parts 4 --out "$d/$K.txt". Эквивалент параметров записи pytest приведён ниже. Плагин записи сохраняет nodeid при сборе и на teardown, без изменения выбора и исходов.

~~~sh
python orchestrator/artel.py suite-lock --reason "D1 spec-contract CI $K $pin" --limit 900 -- /bin/sh -c 'cd "$1" && export PATH="$2/.artel/venv/bin:$PATH" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 && exec nice -n 10 "$2/.artel/venv/bin/python" "$3/record.py" "$4"' d1 "$sand/probe" "$root" "$d" "$K"
# Полный сбор, K=collect
python -m pytest tests/ --collect-only -p no:cacheprovider -p timeout -p xdist -o timeout=120 -q -ra --tb=short
# Часть K
python -m pytest @"$d/$K.txt" -n 6 --dist worksteal --junitxml="$d/$K.xml" -p no:cacheprovider -p timeout -p xdist -o timeout=120 -q -ra --tb=short
~~~

Прогон завершён с 2026-12-20T20:44:19+0300 по 2026-12-20T21:06:51+0300. Собрано 13272 тестов, пройдено 13267, пропущено 5, падений и ошибок 0. Коды выхода сбора и четырёх частей равны 0. Сравнение всех nodeid с кратностью отдельно по частям и совокупно дало точное совпадение, пропавших 0, лишних повторов 0. Подтесты учитываются отдельно. Порядок одного непрерывного запуска и взаимодействия между частями не проверены.

| Часть | Файлов | Прошло | Пропуски | Подтестов | Секунд |
|---|---|---|---|---|---|
| 1 | 217 | 2744 | 2 | 1788 | 263.9 |
| 2 | 243 | 3577 | 0 | 3483 | 426.4 |
| 3 | 242 | 3522 | 2 | 1615 | 367.8 |
| 4 | 239 | 3424 | 1 | 2758 | 278.9 |

Точные ID падений — []. Падений для повторения на чистой базе нет, адаптация существующих тестов и мандат на их изменение по результатам опыта не требуются. Перечисленные ниже свойства в данной среде не проверены.

- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc — точный источник /proc есть только на Linux
- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc — точный источник /proc есть только на Linux
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] — в реестре forge нет хостинга без job_test_report
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] — в реестре forge нет хостинга без job_test_report
- tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run — настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI

### Точный диагностический дифф

SHA-256 правки b4f0e2538808844a2f5e1e982c267d47d4ea12e987452ba7a0ea8670de280fed. SHA-256 сверки verified.json 240f007b3ecb8a6bb41972fb5a6ad7a6dc90111c3dbc5975c0abec46dc20864a. Контрольные суммы исходного перечня тестов 7a8850df71bd21cb2745fc9d6dfb6741c856305c1cc90323408ee4e5a21ead5a и парного опыта routes.py 89e115f0b8c36b443cd2873eefe68bf73e6cb3857ce2cfad6862d768e6d6287f.

~~~diff
diff --git a/orchestrator/fsm.py b/orchestrator/fsm.py
index ab6d42330..938373fc5 100644
--- a/orchestrator/fsm.py
+++ b/orchestrator/fsm.py
@@ -1484,6 +1484,43 @@ def _spec_source_text(task_id: str, branch: str, foreign: bool,
         return None
 
 
+def _d1_spec_gaps(text):
+    ac = guard.section_body(text, "Критерии приёмки")
+    calls = set(re.findall(r"(?m)^Поверхность решения:[ \t]*([\w.]+)\(([^)\n]*)\)", ac))
+    if not calls:
+        return []
+    rows = []
+    for line in guard.section_body(text, "Контракты проверок").splitlines():
+        if line.startswith("Контракт:"):
+            try:
+                item = json.loads(line.partition(":")[2])
+            except ValueError:
+                return ["JSON"]
+            if isinstance(item, dict):
+                rows.append(item)
+    def filled(s):
+        return isinstance(s, str) and bool(s.strip())
+    def complete(name, args):
+        matches = [x for x in rows if x.get("function") == name]
+        if len(matches) != 1:
+            return False
+        x, keys = matches[0], {k.strip() for k in args.split(",") if k.strip()}
+        inp, ex = x.get("input"), x.get("example")
+        return (isinstance(inp, dict) and set(inp) == keys and all(map(filled, inp.values()))
+                and filled(x.get("output")) and filled(x.get("observe"))
+                and isinstance(ex, dict) and isinstance(ex.get("input"), dict)
+                and set(ex["input"]) == keys and "output" in ex)
+    gaps = set()
+    current = "AC-?"
+    for line in ac.splitlines():
+        if match := re.match(r"^(AC-\d+)\.", line):
+            current = match[1]
+        if signature := re.match(r"^Поверхность решения:[ \t]*([\w.]+)\(([^)]*)\)", line):
+            if not complete(*signature.groups()):
+                gaps.add(current + " " + signature[1])
+    return sorted(gaps)
+
+
 def _spec_entry_refuses(conn, task_id: str, t, stage: str,
                         spec_text: str | None, branch: str, foreign: bool,
                         role: str | None = None) -> bool:
@@ -1511,6 +1548,11 @@ def _spec_entry_refuses(conn, task_id: str, t, stage: str,
     if decision["refusal"] is None:
         decision = spec_green_check.check(spec_text)
         if decision["refusal"] is None:
+            if stage == "spec_approve" and (gaps := _d1_spec_gaps(spec_text or "")):
+                reason = "Неполные контракты: " + ", ".join(gaps)
+                store.journal(conn, task_id, "operator", "approve отклонён", reason)
+                print(reason)
+                return True
             return False
         decision["owner"] = (refusal_classes.ROLE_FIXES
                              if stage == "analyst_submit"
~~~
