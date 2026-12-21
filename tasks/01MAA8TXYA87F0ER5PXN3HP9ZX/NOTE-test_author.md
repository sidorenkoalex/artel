## Выяснено
Статус: черновик не готов; ready-сдачи нет.
ANSWER-11 применён. HEAD 3431c293344e3b9951a3539541598506096102de; база по выписке 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. Все восемь входных SHA-256 совпали с выпиской ANSWER-11. По ней лока нет; show подтвердил tests_writing. Существующие проверки базы и tests/test_test_submission.py не изменены.
В role_environment добавлен коммит CLAUDE.md только в main временного LockTest, до built_at_sha карты. AC-17 assertion calls включает captured output. Маркер закрытой эскалации AC-17 снят после успешного опыта.

## Не сработало
Первый прогон commands на временной модели: 6 passed, 1 failed — AC-17 прошёл, AC-16 поймал повтор автора, поскольку модель не останавливала auto. Второй: 5 passed, 2 failed — модель останавливала auto ещё до автора. После различения первого входа и границы учёта стоимости третий прогон: 7 passed за 11.06 с (итог раннера 10.56 с), код 0. Исполнялись настоящие auto, runner и прежние гейты; временно моделировались только новое решение и его подключение. Модель не доказывает реализацию протокола или полноту фактов.

## Где остановился
Причина возврата AC-17 закрыта. Команда проверки: python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MAA8TXYA87F0ER5PXN3HP9ZX test_submission_commands.py. После удаления временного orchestrator/test_submission.py через task-rm тот же файл: 7 failed, все AssertionError «модуля ещё нет». Синтаксис всех файлов черновика проверен compile; git status --short пуст. Полный tests/ не запускался.
Последний preflight: код 1, отсутствует AC-13. Остальные исполняемые предпроверкой рубежи пройдены. Это не свидетельство готовности: остаются AC-13, sources/adaptations, подмены/гонки/ошибки AC-9, полнота AC-14 и ограничения/эскалации команд. Неполнота не заменена manual/skip или выдуманным вопросом Оператору. TEST-SUBMISSION со статусом ready не создан.

## Чего не хватило
Временная модель остановки auto должна различать первый разрешённый вызов автора и отказ после его сохранения/учёта. Конвенции следующей роли читаются из коммита main, а не с диска.

## Матрица сохранения
- AC-17: изменена только подготовка стенда по ANSWER-11 и сообщение assertion; порядок проверки/лока/выдачи, стоимость 0.125, число вызовов и PR сохранены.
- AC-10/11/12/15/16: те же утверждения и наблюдатели; общий стенд получил конвенции main; все семь вариантов commands зелёные на модели.
- AC-1–9/14: исходники тестов не менялись; успешный прогон commands не приписывается им.
- Закрытая пометка AC-17 удалена; новых эскалаций нет.

## Версия черновика
e04b9d158dfb19aad3473e1a44612cb89ea5e58c80107643de51cef03223d7ba tests/test_test_submission.py
bd5acaaf8574ba4cc0e47ac5a80edbce1171883c22011c8dee60235ce02a47cb acceptance_tests/_document_probe.py
fff29a46b5307aabcbea7820268cd861ba2d3ae4407188030f3ced0358c63b17 acceptance_tests/_submission_commands.py
4a5146fb704f94910a92d39c9d6cfbc836a24be5887a722905942cc9d3764db8 acceptance_tests/_submission_samples.py
2d1e969a927a7c9833f4b8229918e66f3a53a7966627bcf4bbefdfe0565f7d5a acceptance_tests/markers.py
dcecaf8222579c52eb80802b975a16a203eaa486d5151866c9fed56bac3916ea acceptance_tests/test_submission_atomicity.py
49624f5c118555f61d6e5292702dd00fe8b7eedb4fce644d205171045772636a acceptance_tests/test_submission_commands.py
e9ac84f37b74fcc70bf78e1006898f9e1dfad4a0776ca79d01b76e82c2bd9623 acceptance_tests/test_submission_documents.py
