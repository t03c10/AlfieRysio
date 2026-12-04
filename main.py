"""Desktop Cats - two pixel cats (brown tabby + silver tabby) living on top of your Windows desktop.

Run:  python main.py      (quit from the tray icon or by right-clicking a cat)
"""
import json
import math
import os
import random
import sys
import time

from PySide6.QtCore import QPoint, QRect, QSettings, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QFont, QGuiApplication, QIcon, QImage,
                           QPainter, QPixmap, QRegion)
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from anims import CONFIG
from behavior import Cat

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(BASE, "sprites")
CAT_NAMES = ["brown", "silver"]
SIZES = [("Small", 0.55), ("Medium", 0.8), ("Large", 1.1), ("Huge", 1.5)]


# --------------------------------------------------------------- sprites
class Frame:
    def __init__(self, img, ax, ay, scale):
        w, h = max(1, round(img.width() * scale)), max(1, round(img.height() * scale))
        small = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        self.w, self.h = w, h
        self.ax, self.ay = ax * scale, ay * scale
        self.pix = [QPixmap.fromImage(small), QPixmap.fromImage(small.mirrored(True, False))]
        self.mask = [QRegion(p.mask()) for p in self.pix]


def load_sprites(scale):
    with open(os.path.join(SPRITES, "meta.json")) as fh:
        meta = json.load(fh)
    out = {}
    for cat, anims in meta.items():
        out[cat] = {}
        for anim, frames in anims.items():
            lst = []
            for i, m in enumerate(frames):
                img = QImage(os.path.join(SPRITES, cat, f"{anim}_{i}.png"))
                img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                lst.append(Frame(img, m["ax"], m["ay"], scale))
            out[cat][anim] = lst
    return out


# ---------------------------------------------------------- the window
HEART = [".XX.XX.", "XXXXXXX", "XXXXXXX", ".XXXXX.", "..XXX..", "...X..."]


class CatWindow(QWidget):
    """One small transparent, always-on-top, non-focus-stealing window per cat."""

    def __init__(self, cat):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                 Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus |
                 Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.cat = cat
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.resize(cat.W, cat.H)
        self._key = None
        self._press = None
        self._dragging = False

    def layout_info(self):
        c, f = self.cat, self.cat.frame
        side = 0 if c.face > 0 else 1
        ax = f.ax if side == 0 else f.w - f.ax
        return f, side, int(round(c.W / 2 - ax)), int(round(c.above - f.ay))

    def zzz_items(self, f, ox, oy):
        """Floating 'z z z' above a sleeping cat's head (x, y, pixel size, alpha)."""
        c = self.cat
        if c.anim != "sleep":
            return []
        hx = c.W / 2 + c.face * f.w * 0.2
        items = []
        for i in range(3):
            age = (c.clock * 0.45 + i / 3.0) % 1.0
            items.append((hx + c.face * age * 12, oy + 6 - age * 30, 9 + age * 7,
                          int(255 * math.sin(math.pi * age))))
        return items

    def sync(self):
        c = self.cat
        if self.width() != c.W or self.height() != c.H:
            self.resize(c.W, c.H)
        self.move(int(round(c.x - c.W / 2)), int(round(c.y - c.above)))
        f, side, ox, oy = self.layout_info()
        key = (id(f), side)
        zz = self.zzz_items(f, ox, oy)
        if key != self._key or c.hearts or zz:
            self._key = key
            region = f.mask[side].translated(ox, oy)
            vis = [h for h in c.hearts if h["age"] >= 0]
            if vis:
                x0 = int(min(h["x"] for h in vis)) - 10
                y0 = int(min(h["y"] for h in vis)) - 4
                x1 = int(max(h["x"] for h in vis)) + 14
                y1 = int(max(h["y"] for h in vis)) + 16
                region = region.united(QRegion(QRect(x0, y0, x1 - x0, y1 - y0)))
            if zz:
                xs = [z[0] for z in zz]
                ys = [z[1] for z in zz]
                x0, y0 = int(min(xs)) - 6, int(min(ys)) - 20
                region = region.united(QRegion(QRect(x0, y0, int(max(xs)) - x0 + 24, int(max(ys)) - y0 + 8)))
            self.setMask(region)
            self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        f, side, ox, oy = self.layout_info()
        p.drawPixmap(ox, oy, f.pix[side])
        for h in self.cat.hearts:
            if h["age"] < 0:
                continue
            fade = min(1.0, (h["life"] - h["age"]) / 0.4)
            hx = h["x"] + math.sin(h["age"] * 6) * 4
            self.draw_heart(p, int(hx), int(h["y"]), int(255 * fade))
        font = QFont("Arial")
        font.setBold(True)
        for x, y, size, alpha in self.zzz_items(f, ox, oy):
            font.setPixelSize(int(size))
            p.setFont(font)
            p.setPen(QColor(40, 40, 70, alpha))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                p.drawText(int(x) + dx, int(y) + dy, "z")
            p.setPen(QColor(255, 255, 255, alpha))
            p.drawText(int(x), int(y), "z")
        p.end()

    @staticmethod
    def draw_heart(p, x, y, alpha):
        for color, dx, dy in ((QColor(110, 20, 45, alpha), -1, 0), (QColor(110, 20, 45, alpha), 1, 0),
                              (QColor(110, 20, 45, alpha), 0, -1), (QColor(110, 20, 45, alpha), 0, 1),
                              (QColor(255, 90, 125, alpha), 0, 0)):
            p.setBrush(color)
            p.setPen(Qt.PenStyle.NoPen)
            for r, row in enumerate(HEART):
                for cx, ch in enumerate(row):
                    if ch == "X":
                        p.drawRect(x + cx * 2 + dx, y + r * 2 + dy, 2, 2)

    # --- mouse: click = pet, drag = pick up, right click = menu
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            self._press, self._dragging = ev.globalPosition(), False
        elif ev.button() == Qt.MouseButton.RightButton:
            self.cat.world.menu.exec(ev.globalPosition().toPoint())

    def mouseMoveEvent(self, ev):
        if self._press is None or not (ev.buttons() & Qt.MouseButton.LeftButton):
            return
        g = ev.globalPosition()
        if not self._dragging and (g - self._press).manhattanLength() > 6:
            self._dragging = True
            self.cat.begin_carry(g.x(), g.y())
        if self._dragging:
            self.cat.carry_to(g.x(), g.y())

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            self.cat.end_carry()
        elif self._press is not None:
            self.cat.on_click()
        self._press, self._dragging = None, False


# ------------------------------------------------------- windows helpers
def _win32():
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    return ctypes, wintypes


def keep_on_top(widget):
    try:
        ctypes, wintypes = _win32()
        user32 = ctypes.windll.user32
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, wintypes.UINT]
        # HWND_TOPMOST, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
        user32.SetWindowPos(int(widget.winId()), wintypes.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    except Exception:
        pass


def fullscreen_app_active():
    """True when a borderless full-screen app (game, video, F11 browser) is in front."""
    try:
        ctypes, wintypes = _win32()
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False
        if user32.GetWindowLongW(hwnd, -16) & 0x00C00000:   # has a title bar -> not fullscreen
            return False

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        hmon = user32.MonitorFromWindow(hwnd, 2)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
        m = mi.rcMonitor
        return rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
    except Exception:
        return False


# ----------------------------------------------------------------- world
class World:
    def __init__(self, app):
        self.app = app
        self.settings = QSettings("DesktopCats", "DesktopCatsBrownSilver")
        self.scale = float(self.settings.value("scale", 0.8))
        self.chase_enabled = str(self.settings.value("chase", "true")).lower() == "true"
        self.time, self.hidden = 0.0, False
        self.cursor, self.cursor_idle, self.cursor_energy = (0, 0), 0.0, 0.0
        self.cats = []
        self.refresh_screens()
        p = QCursor.pos()
        self.cursor = (p.x(), p.y())

        sprites = load_sprites(self.scale)
        left, right = self._bounds
        for i, name in enumerate(CAT_NAMES):
            x = random.uniform(left + 200, right - 200)
            cat = Cat(self, name, sprites[name], x, CONFIG[name])
            cat.win = CatWindow(cat)
            self.cats.append(cat)
        self.cats[0].friend, self.cats[1].friend = self.cats[1], self.cats[0]
        for cat in self.cats:
            cat.win.sync()
            cat.win.show()
            keep_on_top(cat.win)

        self.build_tray(sprites)
        self._last = time.perf_counter()
        self.timer = QTimer()
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)
        self.house = QTimer()
        self.house.timeout.connect(self.housekeeping)
        self.house.start(1000)

    # --- screen geometry (floor = top edge of the taskbar)
    def refresh_screens(self):
        self._screens = []
        for s in QGuiApplication.screens():
            g, a = s.geometry(), s.availableGeometry()
            self._screens.append((g.left(), g.right() + 1, a.bottom() + 1))
        self._bounds = (min(s[0] for s in self._screens), max(s[1] for s in self._screens))

    def bounds(self):
        return self._bounds

    def floor_at(self, x):
        best = min(self._screens, key=lambda s: 0 if s[0] <= x < s[1] else min(abs(x - s[0]), abs(x - s[1])))
        return best[2]

    # --- main loop
    def tick(self):
        now = time.perf_counter()
        dt = min(now - self._last, 0.05)
        self._last = now
        if dt <= 0:
            return
        p = QCursor.pos()
        cx, cy = p.x(), p.y()
        speed = math.hypot(cx - self.cursor[0], cy - self.cursor[1]) / dt
        self.cursor_energy += (speed - self.cursor_energy) * min(1.0, dt * 4)
        self.cursor_idle = 0.0 if speed > 30 else self.cursor_idle + dt
        self.cursor = (cx, cy)
        if self.hidden:
            return
        self.time += dt
        for cat in self.cats:
            cat.tick(dt)
            cat.win.sync()

    def housekeeping(self):
        self.refresh_screens()
        fs = fullscreen_app_active()
        if fs != self.hidden:
            self.hidden = fs
            for cat in self.cats:
                cat.win.setVisible(not fs)
        if not self.hidden:
            for cat in self.cats:
                keep_on_top(cat.win)

    # --- tray menu
    def build_tray(self, sprites):
        self.menu = QMenu()
        title = self.menu.addAction("Desktop Cats")
        title.setEnabled(False)
        self.menu.addSeparator()
        chase = self.menu.addAction("Chase my cursor")
        chase.setCheckable(True)
        chase.setChecked(self.chase_enabled)
        chase.toggled.connect(self.set_chase)
        self.menu.addAction("Call the cats here").triggered.connect(self.call_cats)
        self.menu.addAction("Nap time").triggered.connect(self.nap_time)
        size_menu = self.menu.addMenu("Cat size")
        for label, sc in SIZES:
            size_menu.addAction(label).triggered.connect(lambda _=False, s=sc: self.set_scale(s))
        self.menu.addSeparator()
        self.menu.addAction("Quit").triggered.connect(self.app.quit)

        pix = sprites["brown"]["idle"][2].pix[0].scaled(
            64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.tray = QSystemTrayIcon(QIcon(pix), self.app)
        self.tray.setToolTip("Desktop Cats")
        self.tray.setContextMenu(self.menu)
        self.tray.show()

    def set_chase(self, on):
        self.chase_enabled = on
        self.settings.setValue("chase", "true" if on else "false")

    def call_cats(self):
        for cat, side in zip(self.cats, (-1, 1)):
            cat.interrupt(cat.g_come(side))

    def nap_time(self):
        for cat in self.cats:
            cat.interrupt(cat.g_nap_now())

    def set_scale(self, scale):
        self.scale = scale
        self.settings.setValue("scale", scale)
        sprites = load_sprites(scale)
        for cat in self.cats:
            cat.set_frames(sprites[cat.name])


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Desktop Cats")
    if not os.path.isdir(SPRITES):
        print("sprites/ folder missing - run: python extract_sprites.py")
        return 1
    world = World(app)   # noqa: F841  (kept alive by the event loop)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
