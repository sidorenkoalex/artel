# Записка developer

## Выяснено
- Реализация: `ci.gh_failure_is_transient`, `ci._watch_rerun`,
  `ci._rerun_ceiling_note` (orchestrator/ci.py), настройка
  `config.CI_RERUN_WATCH_RETRY_PAUSE_SEC = 15`; карта регенерирована.
- Долгоживущие файлы задачи + test_ci_status + test_ci_rerun_command:
  117 passed; прочие файлы tests/ с trigger_rerun/CI_RERUN_WAIT_SEC: 262 passed.

- Возврат из verifying: линт CI «формат id» (`scripts/id_format_patterns.txt`,
  образец `\d\{3\}`, шаг `.github/workflows/ci.yml:79`) ловил
  `_HTTP_CODE = re.compile(r"\bHTTP (\d{3})\b")`. Заменено на
  `_HTTP_TRANSIENT = re.compile(r"\bHTTP (5\d\d|429)\b")`; 117 passed,
  образцы линта на `git diff main` — чисто.

## Не сработало
Первая сдача: `\d{3}` в регулярке кода HTTP — линт формата id красит CI.

## Где остановился
PLAN.md status: ready, шаг завершён (итерация после возврата из verifying).

## Чего не хватило
Не знал про линт `id_format_patterns.txt` — любой `\d{3}` в добавленных
строках кода красит CI; проверять диф образцами файла до сдачи.
