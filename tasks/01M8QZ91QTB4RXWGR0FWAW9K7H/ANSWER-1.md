---
task: 01M8QZ91QTB4RXWGR0FWAW9K7H
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Основание: решение Оператора 01.12.2026 по задаче Т2-П (запись `decisions.md`, строка Т2-П: «Ок по рекомендациям» на вопрос «Заводить задачу на три теста с мандатом и оставить failure_errors как у других проектов?») и явное слово Оператора в сессии заведения 01.12 на итоговый состав ниже, дословно: «Да, даю мандат». Этот ответ несёт только мандат тестов.

1. Что разрешено. `tests/test_full_suite_profile_timeout.py` — правка источника записей: строка уровня модуля `TARGETS_SOURCE` из `tests.sandbox.artel_target_entry()` и `setUp` берёт исходный текст из неё вместо настоящего `targets.yaml` (требования 1–2 SPEC). `tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py::ProfileTimeoutAcceptanceTest::test_ac18_profile_timeout_tests_pass_with_and_without_field` — исходный текст из того же источника, оба варианта доставляются подменой `TARGETS_SOURCE` (требование 3).

2. Что не разрешено. Утверждения, значения, тексты отказов и строки «Ловит мутацию» пяти тестов класса `FullSuiteProfileTimeoutTest` и проверки `test_ac18` (модуль зелёный с полем предела и без него; наличие `    test_profile:\n`) не меняются. Имена класса и метода `test_ac18` не меняются (требование 5).

## Мандат

Ослабление тестов разрешено: tests/test_full_suite_profile_timeout.py, tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py::ProfileTimeoutAcceptanceTest::test_ac18_profile_timeout_tests_pass_with_and_without_field

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_full_suite_profile_timeout.py` — источник записей в `setUp` (:15-25): запись пульта песочницы вместо настоящего `targets.yaml` | загрузка предела полного прогона из профиля, отказы на негодные значения, строка `doctor`, отказ гейта, отчёт (:37, :60, :76, :94, :112) | да — меняется только источник текста записи, проверки те же | те же тесты `tests/test_full_suite_profile_timeout.py:37`, `tests/test_full_suite_profile_timeout.py:60`, `tests/test_full_suite_profile_timeout.py:76`, `tests/test_full_suite_profile_timeout.py:94`, `tests/test_full_suite_profile_timeout.py:112` | ок |
| `tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py::ProfileTimeoutAcceptanceTest::test_ac18_profile_timeout_tests_pass_with_and_without_field` — источник вариантов (:18-35) | модуль тестов предела зелёный и без поля `full_suite_timeout_sec`, и с ним | да — оба варианта строятся из записи песочницы | тот же тест `tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py:18` | ок |

Независимая проверка: аудит SPEC 01.12 — pass, «матрица покрывает тронутые свойства», все пять критериев ловят названные мутации.
