"""Чистые функции пакетного чтения и записи документов задачи (SPEC
01M8WSW1GDQ83175PH1JEKVTGJ, требование 4): разбор ответа `git cat-file
--batch` по порядку запросов и конфликт «файл против каталога» записи.

Без git и без запуска процессов: git зовёт `artifact_branch`, здесь —
только решение по уже полученным байтам и путям.
"""


def batch_blobs(out: bytes, count: int) -> list:
    """Содержимое blob ответа `git cat-file --batch` на `count` запросов,
    по порядку запросов; `None` — ответа нет, объект не blob или `missing`.

    Заголовок найденного объекта — `<oid> <тип> <размер>`, за ним тело и
    перевод строки; ненайденного — строка запроса и слово `missing`
    (путь в запросе может содержать пробелы, поэтому признак — окончание
    строки, а не число слов). Всё после первого оборванного или
    неразобранного места — `None`: дальше границы ответов не известны."""
    blobs = [None] * count
    pos = 0
    for i in range(count):
        end = out.find(b"\n", pos)
        if end < 0:
            break
        header = out[pos:end]
        pos = end + 1
        if header.endswith(b" missing"):
            continue
        fields = header.split(b" ")
        if len(fields) != 3 or not fields[2].isdigit():
            break
        size = int(fields[2])
        if out[pos + size:pos + size + 1] != b"\n":
            break
        if fields[1] == b"blob":
            blobs[i] = out[pos:pos + size]
        pos += size + 1
    return blobs


def file_dir_conflicts(parent_paths, written_paths) -> list:
    """Отсортированные записываемые пути, конфликтующие «файл против
    каталога» с путями родителя или друг с другом: путь совпадает с
    каталогом другого пути либо один из его каталогов-предков — файл.
    Пустой список — конфликта нет."""
    files = set(parent_paths) | set(written_paths)
    dirs = set()
    for path in files:
        dirs.update(_ancestors(path))
    return sorted({path for path in written_paths
                   if path in dirs or any(d in files for d in _ancestors(path))})


def _ancestors(path: str) -> list:
    parts = path.split("/")
    return ["/".join(parts[:i]) for i in range(1, len(parts))]
