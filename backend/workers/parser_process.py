"""Private subprocess entrypoint: no credentials, network, shell or dynamic adapters."""
import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def denied(*args, **kwargs):
    raise PermissionError('network disabled')


socket.socket = denied
socket.create_connection = denied


def restrict_runtime():
    """Bound the synthetic child, without claiming an OS security sandbox.

    Linux uses kernel resource limits. Windows uses a per-process Job Object;
    inability to install limits fails closed. The job handle must stay alive.
    A reviewed container/network policy is still required for hostile real PDFs.
    """
    memory_bytes = 256 * 1024 * 1024
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes

        class BasicLimits(ctypes.Structure):
            _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                        ('flags', wintypes.DWORD), ('minimum_ws', ctypes.c_size_t),
                        ('maximum_ws', ctypes.c_size_t), ('active_processes', wintypes.DWORD),
                        ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD),
                        ('scheduling', wintypes.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in
                        ('read_ops', 'write_ops', 'other_ops', 'read_bytes', 'write_bytes', 'other_bytes')]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [('basic', BasicLimits), ('io', IoCounters),
                        ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                        ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t)]

        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        job = kernel.CreateJobObjectW(None, None)
        limits = ExtendedLimits()
        limits.basic.flags = 0x100 | 0x8 | 0x2  # process memory, active process count, CPU time
        limits.basic.active_processes = 1
        limits.basic.process_time = 5 * 10_000_000
        limits.process_memory = memory_bytes
        if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)) or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
            raise OSError('Parser limits unavailable')
    else:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        job = None

    def audit(event, args):
        if event.startswith(('socket.', 'subprocess.', 'os.exec', 'os.spawn')) or event in {'os.system', 'os.fork', 'os.forkpty'}:
            denied()
    sys.addaudithook(audit)
    return job

if __name__ == '__main__':
    try:
        runtime_job = restrict_runtime()
        from backend.finance.importers.synthetic import parse, ParseError
        max_bytes, max_rows = map(int, sys.argv[1:3])
        mode = sys.argv[3] if len(sys.argv) > 3 else 'synthetic'
        content = sys.stdin.buffer.read(max_bytes + 1)
        # Fake scanner only: archives are refused without decompression, and
        # synthetic malware/control-byte markers are checked by parse().
        if content.startswith((b'PK\x03\x04', b'\x1f\x8b', b'BZh', b'7z\xbc\xaf\x27\x1c')):
            result = {'ok': False, 'error_code': 'unsupported_archive'}
        elif mode == 'pdf':
            # Text-PDF statements (pilot preview): rows only, read under the same limits. No OCR, no password.
            from backend.finance.importers.pdf_text import parse_pdf
            try:
                result = {'ok': True, 'parsed': parse_pdf(content, max_rows=max_rows, max_bytes=max_bytes,
                                                          max_pages=int(sys.argv[4]))}
            except ParseError as exc:
                result = {'ok': False, 'error_code': str(exc)}
        else:
            try:
                result = {'ok': True, 'parsed': parse(content, max_rows, max_bytes)}
            except ParseError as exc:
                result = {'ok': False, 'error_code': str(exc)}
    except Exception:
        result = {'ok': False, 'error_code': 'parser_failure'}
    sys.stdout.write(json.dumps(result, ensure_ascii=True))
