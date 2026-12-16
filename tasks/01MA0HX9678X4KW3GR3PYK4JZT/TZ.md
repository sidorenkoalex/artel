---
task: 01MA0HX9678X4KW3GR3PYK4JZT
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: С1-A2. Согласованная проверка зон SPEC на всех входах в аудит и при одобрении

# С1-A2. Согласованная проверка зон SPEC на всех входах в аудит и при одобрении

Предпосылки до создания. В проверенном пине доступны классификатор A1 и регламент D1. Оператор прилагает доказательства предварительного опыта по D1 на общей проверке. При изменении пина проверить применимость доказательств, при их нехватке остановиться через QUESTIONS. Не поручать аналитику менять код.

Статус на 17.12.2026. Решение №5 по п. 6 и решение №8 по пп. 7–8 разрешают только три указанные адаптации без ослабления проверок. Полный опыт на пине 39d82ab7b344a76d5993a7aa970461f36458d195 приложен. До запуска проверить актуальность пина и исходного дерева. Любое дополнительное изменение прежних проверок требует отдельного решения.

Требуется:
1. Применить классификатор A1 к реальным зонам SPEC с актуальным профилем проекта. Сопоставить результаты с new только для доступных каждому этапу данных. На схеме 5 пустые зоны и три защищённых пути пилота 01M9QYWYGT87NBS7FFATAS7SHG должны по-прежнему блокироваться. Допустить корректную смешанную форму, запретить защищённую прямую запись. Сохранить старые схемы, канарейку, внешние профили, вопросы, разделение и штатную обработку старых задач.
2. Общая проверка текущего текста перед переходом из spec_writing в аудит либо сразу на гейт, перед ручным spec-audit и перед возвращением из эскалации аудитора. Сверить остальные входы и отличить техническое возобновление того же визита от нового. На каждом новом входе и на approve заново читать именно утверждаемую редакцию из штатного источника, в том числе с диска. Изменение профиля или текста после pass, действующий SHA и ANSWER не отменяют запретов. Сохранить штатную фиксацию, проверку SHA и все решения Оператора.
3. Подготовить единое место для соседней проверки D2 без её реализации. При отказе не записывать новый бюджет SPEC, зоны, вход аудита и не снимать эскалацию. Сохранить предыдущий статус и причины. Применять установленную очередность остальных гейтов. Проверять положительный и отрицательный исход каждого входа и отсутствие побочных эффектов на отказе.
4. На сдаче аналитика различать устранимую ошибку оформления и необходимость мандата, недоступность профиля или конфликт ТЗ. Только для первой использовать штатный класс «чинит роль» и существующий предел исправления. При неизменном отказе после шага роли остановиться. Остальное, включая ручные входы, передать Оператору без платного повтора. Проверить поведение auto с подменёнными ролями, не повышать лимиты.
5. Для D4 на каждом отказе оставить одно распознаваемое событие в штатном журнале. Действие для auto начинается с «переход отклонён», стабильно для класса отказа. В detail передать версию формата, стадию, код причины, идентичность содержимого SPEC и отдельно пояснение. Для недоступного текста явно указать отсутствие идентичности. Описать фактический формат и приоритет причин в результате задачи. D2 и D4 должны использовать этот контракт. Не выдавать отказ за возврат из spec_gate.

6. Условное разрешение Оператора 14.12.2026 только для подслучая защищённой зоны в test_ac9_protected_path_switches_to_full_review. До создания нужен полный прогон с пробной правкой на проверенном пине, сверка с чистой базой и явное подтверждение влияния на этот тест. Приложить результаты к ТЗ до перевода черновика. Если влияние не подтверждено, прежний тест не менять, пересмотреть зону и постановку. При подтверждении в SPEC описать меняемое поведение и сохранить обе проверки. В том же методе проверить полную глубину аудита (на реальном промпте оставить проверки assert_depth, полный разбор есть, краткого нет) и запись сигнала с конкретным случайно выбранным защищённым путём на уровне штатного входа аудитора при изолированных остальных признаках. Отдельно проверить через FSM ранний отказ для этого входа без старта аудита. Другие подслучаи, сила проверок и прежние гарантии не меняются. Запрещены удаление, пропуск, подмена результата и расширение мандата. Изменение существующего метода выполняет разработчик только после фиксации мандата штатным способом и сверки матрицы. Дополнительные разрешения Оператора приведены в пп. 7–8.

7. Решение №8 от 17.12.2026. Только для подслучая гейтов в test_ac9_path_category_share0_switches_to_full_review гарантированно проверить gates.yaml на двух уровнях. Через FSM проверить ранний отказ без запуска аудитора и записи входа. На штатном входе аудитора сохранить полный промпт, отсутствие краткого и запись сигнала категории гейтов. Гарантировать прохождение разрешённого пути категории через FSM. Не оставлять покрытие gates.yaml на волю случайного выбора. Остальные категории и подслучаи сохранить.
8. То же решение №8. Только в EscalationReturnEntryTest.test_return_from_escalation_into_audit_records_a_new_entry файла tests/test_spec_audit_gate.py обеспечить доступный валидный SPEC для положительного случая через локальную фикстуру. Сохранить исходные проверки перехода в spec_audit и увеличения числа записей входа ровно на одну. Отдельно проверить отсутствие SPEC, сохранение эскалации и отсутствие новой записи входа. Не менять общую фикстуру остальных сценариев.

Для пп. 7–8 применить ту же дисциплину, что для п. 6. Описать в SPEC заменяемые ожидания, сохранить матрицу свойств и оформить необходимые мандаты штатно до изменения прежних тестов. Существующие методы адаптирует разработчик. Автор тестов не меняет прежние проверки.

Зоны: orchestrator/plan_route.py, orchestrator/fsm_advance.py, orchestrator/fsm.py, orchestrator/advance_gates/refusal_classes.py, tests/test_zones_approve.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_spec_audit_gate.py

Приёмка на стенде без публикации и платных вызовов. Автор тестов добавляет отдельные функции только в tests/test_zones_approve.py без правок прежних тестов. Разработчик не дублирует их. Разделить проверки чистой функции и ограниченное число постоянных сценариев согласно действующему лимиту, остальную матрицу проверить разово. Не менять ADR, защиту, лимиты, реальные задачи и их документы. При невозможности в зонах, необходимости мандата или превышении лимитов эскалировать до утверждения. Операторский потолок до $120, не переносить превышение потолка роли в SPEC.

## Приложение к ТЗ. Опыт D1

# С1-A2. Проверка совместимости до запуска

16 декабря 2026 года, пин 39d82ab7b344a76d5993a7aa970461f36458d195. Исполнитель — ассистентская сессия по поручению Оператора. Испытаны две изолированные копии с локальным origin без публикации, платных вызовов и правок основных тестов.

**Итог.** Решения №5 и №8 охватывают три изменения ниже. Таблица описывает состояние на момент опыта до решения №8. Реализация A2 в проект не внесена.

## Результаты

| Дерево | Основных ID | Успех | Падения | Пропуски |
|---|---:|---:|---:|---:|
| Без правок | 12 186 | 12 178 | 3 | 5 |
| Ранний отказ | 12 186 | 12 174 | 7 | 5 |

На каждой копии сравнили полный сбор с четырьмя частями по идентификаторам и кратности, затем сверили их с выполненными случаями JUnit. Потерь и повторов нет. Подслучаи учитывались внутри методов. Разделение не проверяет взаимодействия между частями при едином запуске и другом порядке. Оба дерева пропустили две Linux-проверки /proc, два варианта для отсутствующего типа хостинга и один опыт с настоящим Docker. На эти свойства вывод не распространяется. Полный перечень и точные причины в [результатах](results.txt).

## Матрица изменений

| Проверка | Что произошло | Что сохранять |
|---|---|---|
| SignalDepthTest.test_ac9_protected_path_switches_to_full_review | Прямой защищённый путь pyproject.toml отклонён при сдаче SPEC. На базе маршрут проходит | Действующий узкий мандат. Для случайного защищённого пути явно проверять отказ FSM без старта аудитора. На штатном входе аудитора сохранить полный промпт, отсутствие краткого и конкретный путь в журнале. Другие подслучаи не менять |
| SignalDepthTest.test_ac9_path_category_share0_switches_to_full_review | В категории «гейты» выбран gates.yaml. Он входит в защищённые файлы. Остальные пять путей категории допускаются. Случайный выбор способен скрыть конфликт | Согласовать отдельную проверку gates.yaml на обоих уровнях. Не вычёркивать его из покрытия. Гарантировать проверку разрешённого пути через FSM, отдельно фиксировать полный промпт и категорию у аудитора для gates.yaml, проверять ранний отказ без записи входа |
| EscalationReturnEntryTest.test_return_from_escalation_into_audit_records_a_new_entry | Песочница создаёт запись задачи без доступного артефакта SPEC. Вместо нового входа сохраняется эскалация | Согласовать дополнение фикстуры в tests/test_spec_audit_gate.py и добавить файл в зоны. Сохранить обе проверки перехода и прироста числа записей ровно на одну. Отдельно проверить сохранение эскалации без SPEC. Простая запись файла не помогла. С нейтральным SPEC и штатным tests.sandbox.disk_backed_show исходный метод прошёл без изменения утверждений |

Три одинаковых сбоя импорта two_sided_observation на обоих деревьях вызваны настройкой PYTHONPATH в диагностическом запуске. При его снятии по четыре спорных теста и 22 подслучая на каждом дереве прошли, возвращение переменной воспроизвело три ошибки. В дальнейших прогонах убрать явный PYTHONPATH. Четвёртый сбой только на пробе, test_ac9_timeout_kills_group_not_green, возник до запуска тестового раннера с секундным пределом. Повторить его изолированно не удалось ни с одной настройкой. Связь с A2 не подтверждена. Не менять тест без самостоятельной диагностики.



Доказательства сессии Оператора хранятся в .artel/a2-probe-20261216. Команды диагностики приложены для сверки, аналитик их не выполняет.



В [пробе](probe/applied.diff) использована существующая проверка защищённых зон до применения бюджета и при возврате в аудит. При недоступном тексте возврат из эскалации останавливается. Это проверка конкретных условий совместимости. Не проверены будущая реализация классификатора на всех форматах, сообщения, счётчики отказов и остальные требования A2.

Команды из корня проекта, интерпретатор .artel/venv/bin/python3. Аргумент SHA — полный пин из заголовка. Исходные сценарии и результаты хранятся рядом. Для повторения использовать отдельную папку вывода.

```sh
D=.artel/a2-probe-20261216
S=39d82ab7b344a76d5993a7aa970461f36458d195
P=.artel/venv/bin/python3
"$P" "$D/prepare.py" "$S"
"$P" -u "$D/suite.py" "$S" probe base
"$P" "$D/verify-results.py"
"$P" -u "$D/recheck.py" "$S"
"$P" "$D/fixture-exp.py" "$S"
```

В каталогах [probe](probe) и [base](base) сохранены команды part1–4.cmd под suite-lock, списки ID, диффы, журналы, XML и контрольные опыты recheck. [Опыт с фикстурой](fixture-exp.log) выполнен отдельно. При смене пина заново проверить применимость доказательств до запуска.

Точные результаты с кратностью, идентификаторы и причины пропусков

```text
probe full 12186
1 2513 log 1 failed, 2510 passed, 2 skipped, 1604 subtests passed in 233.86s (0:03:53)
2 3405 log 3405 passed, 3476 subtests passed in 476.77s (0:07:56)
3 3120 log 5 failed, 3115 passed, 2 skipped, 1563 subtests passed in 414.09s (0:06:54)
4 3148 log 1 failed, 3146 passed, 1 skipped, 1735 subtests passed in 370.06s (0:06:10)
base full 12186
1 2513 log 2511 passed, 2 skipped, 1603 subtests passed in 294.53s (0:04:54)
2 3405 log 3405 passed, 3476 subtests passed in 369.77s (0:06:09)
3 3120 log 3 failed, 3115 passed, 2 skipped, 1566 subtests passed in 319.68s (0:05:19)
4 3148 log 3147 passed, 1 skipped, 1738 subtests passed in 297.89s (0:04:57)
same collection and completed case counts, including repetitions.
probe-only
tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_path_category_share0_switches_to_full_review
tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_protected_path_switches_to_full_review
tests/test_report_outcome_module.py::test_ac9_timeout_kills_group_not_green
tests/test_spec_audit_gate.py::EscalationReturnEntryTest::test_return_from_escalation_into_audit_records_a_new_entry
base-only
both
tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::ObservationRecordTest::test_ac1_helper_assertion_flag_is_not_applicable
tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::OutcomeLocationTest::test_ac1_outcome_carries_relative_assertion_location
tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::OutcomeLocationTest::test_ac1_relative_location_on_colliding_seed
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc точный источник /proc есть только на Linux
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc точный источник /proc есть только на Linux
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI
probe.diff 2c494099f1ac0979ababc3e92d86c522ac00a1cc25319376fddb8a5bbcc5e298
probe/applied.diff 5c5d5486351438939c42fb7813f2c93dbd629d3fac231b8fbc2ae74a32721c36
base/applied.diff e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
suite.py a64ce0d2a4bc83f2f2d3100a22e08bd0264d0ce48ea75e45ac8221b4b1ba388f
```

Пробная правка в изолированной копии

```diff
diff --git a/orchestrator/fsm.py b/orchestrator/fsm.py
index ba88b0c5..27ecae64 100644
--- a/orchestrator/fsm.py
+++ b/orchestrator/fsm.py
@@ -1426,6 +1426,13 @@ def _replaced_tests_declaration(conn, task_id: str, t, spec_text: str) -> tuple:
     return "\n".join(item.line for item in items), ""
 
 
+def _a2_probe(conn, task_id, meta):
+    reason = _spec_protected_zones_refusal(conn, task_id, meta)
+    if reason:
+        print("A2 sample:", reason)
+    return bool(reason)
+
+
 def _spec_protected_zones_refusal(conn, task_id: str, meta: dict) -> str:
     """Причина отказа `approve` на гейте SPEC по защищённым зонам либо
     пустая строка (SPEC 01M45FK56DWMNBRKA1VWM12H19, требования 2-3, AC-10):
@@ -1932,6 +1939,12 @@ def _approve_escalated(conn, task_id: str, t, state: str, sid: str,
     # вердикту ревьювера и по исчерпанным лимитам его не пишут и, как
     # раньше, уходят в in_dev: там работа и продолжается.
     back = t["escalated_from"] or "in_dev"
+    if back == "spec_audit":
+        branch, foreign = artifact_source.resolve(conn, task_id)
+        text = (_read_branch_text_or_refuse(conn, task_id, branch, "SPEC.md")
+                if foreign else _disk_spec_text(task_id))
+        if not text or _a2_probe(conn, task_id, yamlmini.frontmatter(text) or {}):
+            return
     # Эскалация «чужой коммит» (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7, требование
     # 5; ANSWER-1 п. 6): голова ветки на сервере на момент этого `approve`
     # становится принятой.
@@ -2280,6 +2293,8 @@ def _cmd_spec_audit(conn, task_id: str) -> None:
     spec_text = _read_branch_text_or_refuse(conn, task_id, branch, "SPEC.md")
     if spec_text is None:
         return
+    if _a2_probe(conn, task_id, yamlmini.frontmatter(spec_text) or {}):
+        return
     budget.apply_spec_budget(conn, t, yamlmini.frontmatter(spec_text) or {})
     store.set_state(conn, task_id, spec_audit.STATE, "operator",
                     expected_state=state,
diff --git a/orchestrator/fsm_advance.py b/orchestrator/fsm_advance.py
index 9156c2da..e67caf6f 100644
--- a/orchestrator/fsm_advance.py
+++ b/orchestrator/fsm_advance.py
@@ -222,6 +222,8 @@ def spec_writing(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
             return False
         if fsm.guard_refuses(conn, task_id, tdir / "SPEC.md", text=spec_text):
             return True
+        if fsm._a2_probe(conn, task_id, meta):
+            return True
         # До смены состояния: потолок задачи должен стоять уже к тому
         # моменту, когда Оператор смотрит на неё на гейте SPEC, — а у задачи
         # с ТЗ раньше: шаг аудитора идёт под потолком SPEC.
```

Рамка: $120
