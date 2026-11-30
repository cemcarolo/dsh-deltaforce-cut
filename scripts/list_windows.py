"""列出剪映所有可见窗口（按进程名过滤），带 pid / 标题 / 位置大小。"""
import ctypes
import ctypes.wintypes as wt
import sys

u = ctypes.WinDLL("user32", use_last_error=True)
k = ctypes.WinDLL("kernel32", use_last_error=True)

EnumWindows = u.EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
GetWindowTextW = u.GetWindowTextW
GetWindowTextLengthW = u.GetWindowTextLengthW
IsWindowVisible = u.IsWindowVisible
GetWindowThreadProcessId = u.GetWindowThreadProcessId
GetClassNameW = u.GetClassNameW
GetWindowRect = u.GetWindowRect

PROC = "JianyingPro"


def pids_of(name):
    import subprocess
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True, errors="replace").stdout
    pids = set()
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) >= 2 and parts[0].lower() == name.lower() + ".exe":
            try:
                pids.add(int(parts[1]))
            except ValueError:
                pass
    return pids


def main():
    pids = pids_of(PROC)
    print(f"{PROC} pids: {sorted(pids)}")
    rows = []

    @EnumWindowsProc
    def cb(hwnd, lparam):
        pid = wt.DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids:
            return True
        n = GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 2)
        GetWindowTextW(hwnd, buf, n + 2)
        cls = ctypes.create_unicode_buffer(256)
        GetClassNameW(hwnd, cls, 256)
        r = wt.RECT()
        GetWindowRect(hwnd, ctypes.byref(r))
        rows.append((hwnd, pid.value, bool(IsWindowVisible(hwnd)), cls.value,
                     buf.value, (r.left, r.top, r.right - r.left, r.bottom - r.top)))
        return True

    EnumWindows(cb, 0)
    for hwnd, pid, vis, cls, title, rect in rows:
        flag = "可见" if vis else "隐藏"
        print(f"  hwnd={hwnd:>10} pid={pid:>6} {flag} {rect} [{cls}] {title[:60]!r}")


if __name__ == "__main__":
    sys.exit(main())
