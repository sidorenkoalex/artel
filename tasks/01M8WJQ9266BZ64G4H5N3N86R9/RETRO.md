---
operator: Alexander Sidorenko
model: unknown
artel_sha: 159a49ff941edc6d60b7ea78d4db45940572c575
---

# RETRO: 01M8WJQ9266BZ64G4H5N3N86R9 — записи вариантов параметризованной функции засчитываются её узлу

Итог: done, sha 97c8d1f3fc9786bdfb182b263fc106cc9d784139
Адрес артефактов: refs/artifacts/01M8WJQ9266BZ64G4H5N3N86R9
Суть: записи вариантов параметризованной функции засчитываются её узлу — Тесты критерия, дописанные функцией в файл тестов модуля (ADR-0033 пп.7–8), пульт судит по узлу функции: элемент `CriterionFile` с `name` вида `<путь>::<полное имя функции>`. `file_records` (`orchestrator/advance_gates/acceptance.py:611`) отдаёт запись прогона узлу только при точном совпадении `node.name == f"{node.rel}::{where[2]}"` (`acceptance.py:637`).

Стоимость итого: $7.15
  analyst: $2.12, токенов 1950203 (input=42, output=16556, cache_write=180285, cache_read=1753320), провайдер claude, модель claude-opus-5-5
  spec_auditor: $2.91, токенов 3609470 (input=70, output=29535, cache_write=206009, cache_read=3373856), провайдер claude, модель claude-opus-5-5
  test_author: $0.74, токенов 772836 (input=26, output=7718, cache_write=55266, cache_read=709826), провайдер claude, модель claude-opus-5-5
  developer: $0.90, токенов 825828 (input=18, output=4607, cache_write=83029, cache_read=738174), провайдер claude, модель claude-opus-5-5
  reviewer: $0.47, токенов 373415 (input=16, output=4812, cache_write=38793, cache_read=329794), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: нет

Приёмочные тесты: 0 тест(ов), 0 manual, 0 skip
