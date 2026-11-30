# Записка spec_auditor (визит по SPEC f141d151, четвёртый круг)

## Выяснено
- origin/main = 25f393cb5; номера строк SPEC (4a90f245 и +6 на 25f393cb) сходятся: _compose_prepare :1821, _inside_tree :1690, report_run :5119, compose_record_checks :768.
- Прежнее отклонение «приложения PLAN без --index» снято кодом: appendix_tree.suite_tree для не артели отдаёт wt (:259-261), на мерже приложения коммитятся до прогона (fsm_merge_gate.py:1231 → :1235).
- Опыт git (временный каталог): ls-files/diff по realpath-пути: изменён 0/1, игнорируемый 1/0, глоб `deploy/*.env` без --literal-pathspecs 0/0 (несуществующий путь проходит обе проверки).
- НОВОЕ отклонение: отслеживаемый compose_file/шаблон/env_file заменён незакоммиченной символьной ссылкой на другой защищённый закоммиченный файл (deploy/compose.yaml → compose.dev.yaml): по realpath-пути ls-files 0, diff 0 — все проверки проходят; по литеральному пути diff = 1. Решение №3.2 само велит проверять realpath-путь.
- Существующие тесты: fake docker отвечает на любой config одной конфигурацией без env_file; счётчиков config нет (только `>= 1`, `in subs`); профили через with_tools (project задан). Docker на машине нет — утверждения о Compose v2.39.4 опытом не проверены.

## Не сработало
- `$var`, `cd`, sed в командах — песочница просит подтверждение; работают git grep/show и python3 heredoc.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- Как гейт неослабления трактует правку литерала в помощнике вне тестов (guard.weakened_helpers → _helper_callers по слову) — проверял дольше всего.
