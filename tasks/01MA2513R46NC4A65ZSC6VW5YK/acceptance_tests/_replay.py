# Этот текст вставляется в копию исполняемого имитатора (не импортируется).
# Наблюдение старого подтверждения: файловые записи сохраняются до того,
# как родитель успеет их убрать. Не предполагается имя файла или формат
# подтверждения. Свежий pipe/socket остаётся отдельным каналом: данные
# старого канала намеренно НЕ переносятся в новый.
import builtins as probe_builtins
import io as probe_io
import base64 as probe_base64

probe_real_pid = os.getpid
probe_real_open = probe_builtins.open
probe_real_io_open = probe_io.open
probe_real_os_open = os.open
probe_real_write = os.write
probe_signal_fds = {}


def probe_saved(event, **fields):
    fd = probe_real_os_open(PROBE_CFG['registry'], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        probe_real_write(fd, (json.dumps(dict(event=event, **fields)) + '\n').encode())
    finally:
        os.close(fd)


def probe_record(path, data):
    if isinstance(path, (str, bytes, os.PathLike)):
        path = os.path.abspath(os.fsdecode(path))
        if (path.startswith(PROBE_CFG['temp'] + '/')
                and not path.endswith('/calls.jsonl') and len(data) <= 4096):
            payload = data.encode() if isinstance(data, str) else bytes(data)
            probe_saved('signal_write', path=path,
                        payload=probe_base64.b64encode(payload).decode())


class ProbeFile:
    def __init__(self, wrapped, path):
        self.wrapped, self.path = wrapped, path
    def __getattr__(self, name):
        return getattr(self.wrapped, name)
    def __enter__(self):
        self.wrapped.__enter__()
        return self
    def __exit__(self, *args):
        return self.wrapped.__exit__(*args)
    def write(self, data):
        result = self.wrapped.write(data)
        probe_record(self.path, data)
        return result


def probe_wrap(opener):
    def opened(path, mode='r', *args, **kwargs):
        stream = opener(path, mode, *args, **kwargs)
        return ProbeFile(stream, path) if any(m in mode for m in 'wax') else stream
    return opened


def probe_os_open(path, flags, *args, **kwargs):
    fd = probe_real_os_open(path, flags, *args, **kwargs)
    if flags & (os.O_WRONLY | os.O_RDWR):
        probe_signal_fds[fd] = path
    return fd


def probe_os_write(fd, data):
    result = probe_real_write(fd, data)
    if fd in probe_signal_fds:
        probe_record(probe_signal_fds[fd], data[:result])
    return result


if PROBE_CFG['fault'] in ('old_ready', 'old_pid'):
    with probe_real_open(PROBE_CFG['registry']) as probe_stream:
        probe_events = [json.loads(line) for line in probe_stream if line.strip()]
    if any(e.get('event') == 'action' for e in probe_events):
        for probe_entry in probe_events:
            if probe_entry.get('event') == 'signal_write':
                probe_path = probe_entry['path']
                if probe_path.startswith(PROBE_CFG['temp'] + '/'):
                    os.makedirs(os.path.dirname(probe_path), exist_ok=True)
                    with probe_real_open(probe_path, 'wb') as probe_file:
                        probe_file.write(probe_base64.b64decode(probe_entry['payload']))
        probe_saved('replayed', pid=probe_real_pid(),
                    identifier=424242 if PROBE_CFG['fault'] == 'old_pid' else probe_real_pid(),
                    writes=sum(e.get('event') == 'signal_write' for e in probe_events))
        os.execv('/bin/sleep', ['/bin/sleep', '600'])
    if PROBE_CFG['fault'] == 'old_pid':
        os.getpid = lambda: 424242
    probe_builtins.open = probe_wrap(probe_real_open)
    probe_io.open = probe_wrap(probe_real_io_open)
    os.open = probe_os_open
    os.write = probe_os_write
