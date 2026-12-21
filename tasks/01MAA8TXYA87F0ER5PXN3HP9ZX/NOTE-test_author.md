## Выяснено
Статус: черновик НЕ ГОТОВ; ready-сдачи нет. Формальный отказ трассируемости AC-13 закрыт, содержательная полнота ещё не достигнута.
HEAD 3431c293344e3b9951a3539541598506096102de; база из ANSWER-11 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. Все восемь входных SHA совпали с предыдущей запиской. show подтвердил tests_writing. По ANSWER-10/11 лока нет; существующие тесты базы и постоянный черновик не менялись.
Добавлен test_submission_migration.py: три варианта устойчивости protocol/generation/approved_spec после удаления сдачи, удаления раздела и protocol=0 автора; два варианта empty/unclear проходят настоящий approve и отказывают через preflight. Повторные открытия БД вызывают migrate; новая сессия задаётся окружением.
AC-17 исправлен прежним шагом по ANSWER-11: коммит CLAUDE.md только в main временного LockTest до карты; сообщение calls содержит output. Эти правки сохранены.

## Не сработало
На базе новый файл: 5 failed, все AssertionError «модуля ещё нет». На временной модели нового хранения/подключения preflight: 5 passed за 3.98 с (раннер 3.50 с), код 0. Настоящие approve и прежний preflight выполнялись. Модель хранила утверждённый SPEC во временной SQLite и передавала его в evaluate; она НЕ доказывает продуктовую миграцию, полноту контекста или устойчивость после перезапуска процесса. Удалена командой task-rm; производственного кода не оставлено.
Команда обоих опытов: python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MAA8TXYA87F0ER5PXN3HP9ZX test_submission_migration.py.

## Где остановился
preflight: код 0, все исполняемые проверки пройдены. Это только форма. Остаются: AC-13 прежние строки/локи/деревья и задача без этапа, настоящий отказ advance, штатное ANSWER и подмена основания; AC-9 подмены/гонки/ошибки и прежние гейты; отсутствуют test_submission_sources.py и test_submission_adaptations.py; полнота AC-14 и пределы/эскалации команд. Не заменено manual/skip или выдуманной эскалацией. TEST-SUBMISSION ready не создан.
Синтаксис всех файлов проверен compile. Полный tests/ не запускался. Прежняя зелень commands на модели относится только к предыдущему шагу, не новым проверкам.

## Чего не хватило
Наблюдение protocol через публичный evaluate позволяет не навязывать имя колонки. Успех на временной модели проверяет стенд, но не заменяет отдельного опыта со старыми строками БД.

## Матрица сохранения
- Новый файл AC-13 и две ветви подготовки empty/unclear в _submission_commands.py; прежние варианты общего стенда побайтно сохранены.
- AC-1–12/14–17, постоянный файл и старые утверждения неизменны.
- Временный orchestrator/test_submission.py удалён; никаких изменений исходников приложения.

## Предложения системе
PATH текущей роли содержит /usr/bin, но не /bin: голый cat завершился command not found. Чтение выполнено /bin/cat; стоит проверить полноту PATH курируемой оболочки. Обхода пультовых команд записи не было.

## Версия черновика
e04b9d158dfb19aad3473e1a44612cb89ea5e58c80107643de51cef03223d7ba tests/test_test_submission.py
bd5acaaf8574ba4cc0e47ac5a80edbce1171883c22011c8dee60235ce02a47cb acceptance_tests/_document_probe.py
309285d4ace8b8f6008422ce13dac644013bc5e2c6dcaf6aea9ac12340ed33ad acceptance_tests/_submission_commands.py
4a5146fb704f94910a92d39c9d6cfbc836a24be5887a722905942cc9d3764db8 acceptance_tests/_submission_samples.py
2d1e969a927a7c9833f4b8229918e66f3a53a7966627bcf4bbefdfe0565f7d5a acceptance_tests/markers.py
dcecaf8222579c52eb80802b975a16a203eaa486d5151866c9fed56bac3916ea acceptance_tests/test_submission_atomicity.py
49624f5c118555f61d6e5292702dd00fe8b7eedb4fce644d205171045772636a acceptance_tests/test_submission_commands.py
e9ac84f37b74fcc70bf78e1006898f9e1dfad4a0776ca79d01b76e82c2bd9623 acceptance_tests/test_submission_documents.py
4b7a87cdeb4816b386a3fd7a8cdac11eb28158924f9f5533c227ead8a6e9a299 acceptance_tests/test_submission_migration.py
