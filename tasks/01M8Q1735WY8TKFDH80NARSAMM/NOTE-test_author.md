# Записка test_author — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Все 8 AC — средние, планки в acceptance_tests/ нет; один долгоживущий файл
  tests/test_01m8q1735wy8tkfdh80narsamm_base_report_search.py (size medium), 40 тестов:
  32 красны до кода (нет `base_report_search`; гейт пульта не ищет у предков), 8 (AC-7) зелёные с рождения.
- Правило (AC-1..5, 8): фикстура real_git (ветка-сирота, `read-tree --empty`) + хостинг сценария
  GitHubScenario под ключом `github` в forge.IMPLEMENTATIONS (запись artel песочницы — forge: github).
  Перезапуск сценария срабатывает на чтении `job_result` (между двумя чтениями списка, как в `_ci_attempt`).
- Подключение (AC-6, 7): подкласс MergeOutcomeSandbox; ARTEL_TEST_PROFILE заменён на components
  (full_suite: ci); гейты зовутся напрямую: verifying_gate(...) и merge_gate_escalates(..., lambda: main).
- Запись с ОДНИМ компонентом не `is_multi` → деталь отказа без префикса «компонент <имя>: »
  (префикс только у `_components_gate`, :1642). Тест AC-6 берёт префикс по `project_profile.is_multi`.
- AC-7 «голова во всех случаях — с попыткой skipped»: в случаях 1–3 у головы исполненная success
  с отчётом + более поздняя skipped (GitHub берёт исполненную), в случае 4 — только skipped.
- Стаб-валидация: все 40 зелёные; мутации quotePath, перенос новым путём, unknown/canceled как
  «не исполнялось», off-by-one предела, поиск для всех записей — ловятся. Стаб откатан (git checkout).
- preflight: все проверки пройдены.

## Не сработало
- `plank-run` отказывает «планки нет» — ожидаемо, планка пуста; долгоживущий файл гонялся pytest напрямую.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Факт, что одиночный компонент в `components:` не даёт префикса (SPEC утверждает обратное) — нашёл только стабом.
