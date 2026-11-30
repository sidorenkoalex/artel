# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY

## Выяснено
- Ссылки SPEC на код сверены и верны: artifact_branch.py:573 `_send`, :592, :512, :93; artifact_branches.py:17/:62/:224; cli.py:330 и 320–355; parallel_limit.py:24; test_doctor_closed_ref_fix.py:152. Номера строк ТЗ (515/418/619/183/292) устарели, SPEC их исправил.
- `_send` (artifact_branch.py:582-589): без origin молча False; отказ журналируется всегда; успех — при attempts>1 или `_last_send_failed`. Требование 4 SPEC совпадает.
- DoctorFixOrderTest подменяет `store.db` на None — новая досылка без patch упадёт на `all_tasks(None)`, если не проверит conn; требование 5 это закрывает.
- Признак канарейки — колонка `tasks.is_canary` (catalog.py:831); SPEC её не называет.
- `_commits_over_base` (github_adapter.py:57-82) предупреждает: по устаревшей базе пустая ветка «имеет коммиты». SPEC не говорит, от какой базы считать `ahead`, а свежий fetch — второй запрос к origin (против требования 3).
- Сломанных существующих тестов не нашёл (проверял те, что зовут cmd_doctor(fix=True)/all_checks).

## Отклонения (вердикт concerns)
1. AC-6 «ловит --fix отправляет кодовую ветку» — неправда: в (б) задача с живым lease исключена целиком.
2. Нет AC на исключение закрытых/убитых задач из новой досылки (риск: `_send` дошлёт сдвинутую после закрытия ссылку).
3. Не покрыты: один запрос на клон; «origin не ответил» под --fix; [FIX] при отказе отправки; подключение канарейки/awaiting_human/terminal/ahead и текста «не отправлена» на уровне команды.
4. База для `ahead` не задана.

## Где остановился
SPEC-AUDIT.md сдан: status ready, verdict concerns, 6 пунктов вердикта; guard — ок.

## Чего не хватило
Нужно было время, чтобы найти признак канарейки (`tasks.is_canary`, catalog.py:831).
