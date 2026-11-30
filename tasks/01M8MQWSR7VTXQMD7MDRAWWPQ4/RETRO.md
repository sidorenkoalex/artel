---
operator: Alexander Sidorenko
model: unknown
artel_sha: d630269a3ca5597d19c30c7f672721dad44bdf6d
---

# RETRO: 01M8MQWSR7VTXQMD7MDRAWWPQ4 — Секретные переменные окружения не доходят до вложенных прогонов pytest и дочерних процессов тестов

Итог: done, sha 3f5763388181b305de246e7fec02f42c27f427df
Адрес артефактов: refs/artifacts/01M8MQWSR7VTXQMD7MDRAWWPQ4
Суть: Секретные переменные окружения не доходят до вложенных прогонов pytest и дочерних процессов тестов — Инцидент 09.11.2026: набор тестов пульта, запущенный из сессии с личным токеном хостинга в `GITLAB_PERSONAL_ACCESS_TOKEN`, передал окружение сессии дочерним процессам, и значение токена попало в журнал вспомогательного процесса.

Стоимость итого: $9.66
  analyst: $1.24, токенов 1259130 (input=26, output=13279, cache_write=93060, cache_read=1152765), провайдер claude, модель claude-opus-5-5
  spec_auditor: $3.11, токенов 5585543 (input=86, output=40085, cache_write=153604, cache_read=5391768), провайдер claude, модель claude-opus-5-5
  test_author: $2.54, токенов 3678804 (input=72, output=42475, cache_write=124062, cache_read=3512195), провайдер claude, модель claude-opus-5-5
  developer: $1.21, токенов 1376111 (input=28, output=9428, cache_write=95316, cache_read=1271339), провайдер claude, модель claude-opus-5-5
  reviewer: $1.56, токенов 2629554 (input=68, output=18683, cache_write=85565, cache_read=2525238), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: нет

Приёмочные тесты: 0 тест(ов), 0 manual, 0 skip
