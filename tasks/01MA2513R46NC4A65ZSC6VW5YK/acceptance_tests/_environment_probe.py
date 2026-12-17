"""Воспроизведение ограничения среды; не тест критерия и не замена стенда.

Запуск: python3 <каталог документов>/acceptance_tests/_environment_probe.py
Не запускает Docker, дочерние процессы или ожидания. TemporaryDirectory
удаляет ресурс и при отказе bind; исключение инфраструктуры не перехватывается
и не преобразуется в AssertionError.
"""

import socket
import tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory(prefix="compose-bind-") as directory:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.bind(str(Path(directory) / "docker.sock"))
            print("AF_UNIX bind доступен; можно продолжить проверку стенда")


if __name__ == "__main__":
    main()
