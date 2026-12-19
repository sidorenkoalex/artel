## Выяснено
show подтвердил in_dev и ветку собственной задачи. HEAD f7a61e8181eff40a2eb534aa59d4c7f512d46c54, дерево чистое; REVIEW.md отсутствует.
Подключение doctor идёт через фасад __init__.py; lease.is_live читает heartbeat без pid. Общую сверку leases менять не требуется. Требования уже покрыты закреплённым tests/test_doctor_idle_after_zone.py; дополнительных тестов не планируется.
## Не сработало
Нет.
## Где остановился
Правило и подключение реализованы в idle_after_zone.py, __init__.py, cli.py; карта регенерирована. plank-run с файлом tests/test_doctor_idle_after_zone.py: 145 passed, exit 0 (0.75 с фактического pytest). Оба сценария проверили чтения, реальные lease.is_live/all_checks, неизменность дампа и отсутствие попыток побочных действий. Прямой прогон этого файла вместе с tests/test_doctor.py: 259 passed, 3 subtests passed in 32.16s, exit 0; флаги -p no:cacheprovider -p timeout -o timeout=120 -q.
Тестовый файл не изменён: SHA256 34de5791ec73ce65cbe1107d38b30953998b6cb192efeaae1f0d0e375d887322 совпадает с запиской test_author. Ручной AC-7 остаётся приёмке; дополнительных тестов и своих мутаций нет.
PLAN ready; полный набор не запускался, код оставлен для автокоммита пульта. Финальные артефакты передаются через guard.
## Чего не хватило
Нет блокирующих пробелов; адрес подключения — doctor/cli.py::all_checks, рядом с check_zone_waits.
