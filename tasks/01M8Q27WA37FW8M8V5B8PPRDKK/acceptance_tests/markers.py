# Где покрыт каждый критерий (ответ Оператора ANSWER-1, вопросы В1, В2):
# - AC-1, AC-2, AC-3, AC-7 — долгоживущий файл кодовой ветки
#   tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py;
# - AC-4 (отбор записей диффа, состав detail и hint), AC-5, AC-6 —
#   долгоживущий файл tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py,
#   гейт `test_form.form_gate(conn, task_id, t)`;
# - AC-4 (отказ через `_run_gates`) — планка test_ac4_run_gates.py;
# - AC-8 — планка test_ac8_transition.py.
# Пометок manual/skip/escalate нет.
