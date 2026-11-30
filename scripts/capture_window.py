"""用 PrintWindow 抓取窗口内容——被别的窗口遮挡也能抓到，不改动窗口层级。

用法：python capture_window.py "窗口标题关键字" 输出.png [--client]
"""
import ctypes
import ctypes.wintypes as wt
import sys

u = ctypes.WinDLL("user32", use_last_error=True)
g = ctypes.WinDLL("gdi32", use_last_error=True)

PW_CLIENTONLY = 0x00000001
PW_RENDERFULLCONTENT = 0x00000002
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0

EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def find_window(match):
    found = []

    def cb(hwnd, l):
        if u.IsWindowVisible(hwnd):
            n = u.GetWindowTextLengthW(hwnd)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(hwnd, b, n + 1)
                if match.lower() in b.value.lower():
                    r = wt.RECT()
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    found.append((hwnd, b.value, r.right - r.left, r.bottom - r.top))
        return True

    u.EnumWindows(EnumProc(cb), 0)
    found.sort(key=lambda x: -x[2] * x[3])
    return found[0] if found else None


def capture(hwnd, path, client_only=False):
    from PIL import Image
    flags = PW_RENDERFULLCONTENT | (PW_CLIENTONLY if client_only else 0)
    if client_only:
        r = wt.RECT()
        u.GetClientRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
    else:
        r = wt.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0:
        raise ValueError(f"bad size {w}x{h}")

    hdc = u.GetWindowDC(hwnd)
    mdc = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mdc, bmp)
    ok = u.PrintWindow(hwnd, mdc, flags)
    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h          # 自上而下
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), DIB_RGB_COLORS)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    img.save(path)
    g.DeleteObject(bmp)
    g.DeleteDC(mdc)
    u.ReleaseDC(hwnd, hdc)
    return {"ok": bool(ok), "size": (w, h), "path": path}


if __name__ == "__main__":
    title = sys.argv[1]
    out = sys.argv[2]
    client = "--client" in sys.argv
    win = find_window(title)
    if not win:
        print("window not found:", title)
        sys.exit(1)
    hwnd, name, w, h = win
    print("target:", name, hwnd, f"{w}x{h}")
    print(capture(hwnd, out, client_only=client))
