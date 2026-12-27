---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Решение Оператора от 27.12.2026. Разрешена только адаптация двух существующих сценариев по SPEC с сохранением всех проверок. Ни одного удаления, изменения общих помощников, рабочих параметров или порогов. Строка ниже нужна пульту для разрешения правки структуры этих методов.

Ослабление тестов разрешено: tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter, tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive

Счётчики — только одно защищённое приложение PLAN, никаких прямых правок tests/test_invariants.py. Все действия внутри указанного метода. Сохранить step на каждом переходе и дополнительно проверять целевое состояние. Истории А, Б, В, Г из SPEC обязательны. Порог пересмотра в продукте и во всех этих историях 3. Локальная подмена именно этой константы на 5 допустима исключительно в контексте отдельного полного прежнего цикла с четырьмя вердиктами внутри того же метода. До и после него проверить значение 3 и реальную остановку при 3. Никакого тестового входа в продукт. Никакой подмены истории, состояний, расходов и счётчиков. Рамка 42 относится к фикстуре.

Приостановка пары — только указанный метод и встроенный в него локальный стенд. Оба варианта каждый раз на независимых данных. Не менять setUp, review_return, dev_cycle и соседние тесты. Обязательны настоящий шаг на нужной модели, снятие приостановки и последующий возврат.

Независимая проверка: на документах a3f17166a34396c3b24c7efb7826672af2283958 и базе 89adfdbecdccf74f720674857c9c6c6289b8474d независимый проверяющий условно подтвердил оба допуска после уточнения матрицы. Уточнения включены по каждому сравнению, исходному и оплаченному сбоям, остановкам, счёту задач и записи по паре. При приёмке проверить git apply --check единственного приложения на базе и на сдаваемом дереве до его наложения, дайджесты и фактическое дерево с приложением.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство после изменения | Чем покрыто после | Решение |
|---|---|---|---|---|
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1680,1703–1711 — Не убывает review_iters на каждом переходе | Да | не покрыто | ок при условии AC-10, AC-11, step и проверка точного состояния после него во всех историях |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1680,1703–1711 — Не убывает accept_rejects на каждом переходе | Да | не покрыто | ок при условии AC-10, AC-11, step и проверка точного состояния после него во всех историях |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1680,1703–1711 — Не убывает reviewed_iter на каждом переходе | Да | не покрыто | ок при условии AC-10, AC-11, step и проверка точного состояния после него во всех историях |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1680,1703–1711 — Не убывает spent_usd на каждом переходе | Да | не покрыто | ок при условии AC-10, AC-11, step и проверка точного состояния после него во всех историях |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1725–1728 — Замечания с возвратом на доработку сохраняют историю | Да | не покрыто | ок при условии AC-4, AC-10, истории А, Б, Г |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1730–1738 — После вопроса требуется ответ для возврата из эскалации | Да | не покрыто | ок при условии AC-4, AC-10, истории А и Г с ANSWER и точными итогами |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1740–1746 — Первое одобрение приводит к приёмке, отказ учитывается | Да | не покрыто | ок при условии AC-3, AC-17, истории А, Б и В с точным маршрутом до порога и при остановке |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1748–1753 — После следующего одобрения второй отказ приводит к независимому лимиту | Да | не покрыто | ок при условии AC-3, AC-17, Б с обеими причинами, В со старым восстановлением до порога |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1755–1758,1765–1769 — Рамка 42, исходный сбой всех попыток без цены с failing_run, эскалация и восстановление | Да | не покрыто | ок при условии AC-11, дополнительный полный цикл с исходным вызовом без подмены его платным примером |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1755–1758,1765–1769 — Учёт потраченного на технические попытки | Да | не покрыто | ок при условии AC-11, истории Б, В, Г, в оплаченной имитации все 3 попытки по 0,125 и итог 0,375 |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1755–1758,1765–1769 — Различимость неизвестной цены и нуля | Да | не покрыто | ок при условии AC-11, отдельный риск или остановка перед повтором после неизвестной цены, исключить следующий процесс |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1703–1711,1760–1763 — Сохранность результата на каждой остановке | Да | не покрыто | ок при условии AC-8, AC-9, AC-11, один устойчивый ID, сохранность всех причин, два повторных advance, approve с ответом и без него, run и auto без изменения счётчиков и сумм, 0 новых захватов, процессов и выдач |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | tests/test_invariants.py:1720–1763 — Полный исходный порядок четырёх вердиктов со всеми переходами и финалом (1,1,4) | Да | не покрыто | ок при условии AC-10, AC-11, отдельный полный цикл с локальным 5, рабочий порог 3 до и после, ошибку порога 4 или 5 обнаруживать |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:899–903 — Приостановка двумя возвратами и успешный pair-resume | Да | не покрыто | ок при условии AC-10, сохранить обе реальные операции с проверкой результата, воспроизводимое зерно внутри метода |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:904–907 — Шаг после снятия выполняется на той же модели | Да | не покрыто | ок при условии AC-10, реальный цикл в двух независимых вариантах при каждом запуске |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:904–907 — Возврат в старой задаче не сбрасывает счёт задачи | Да | не покрыто | ок при условии AC-10, AC-18, same даёт 3, escalated и ровно один пересмотр |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:904–907 — Новая задача имеет отдельный счёт | Да | не покрыто | ок при условии AC-10, AC-18, next даёт 1, in_dev и ни одного пересмотра, в старой остаётся 2 |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:904–907 — Фактический возврат по паре зарегистрирован на нужную задачу | Да | не покрыто | ок при условии AC-10, AC-18, ровно одна новая запись return в каждом варианте для этой пары и задачи |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:909–911 — Нет нового алерта о паре после снятия | Да | не покрыто | ок при условии AC-10, AC-18, сохранить alerts_naming с границей сразу после pair-resume в обоих вариантах |
| tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:912–913 — Нет ложной повторной приостановки, набор доступен | Да | не покрыто | ок при условии AC-10, AC-18, сохранить assert_pair_free с успешным new --set для обеих ветвей |

Условие приёмки — до слияния подтвердить обнаружение мутаций сброса, продолжения серии, потери и удвоения возврата, неверного рабочего порога. Новый код не получает права возобновления после пересмотра. Остальные проверки, лимиты и границы остаются в силе.
