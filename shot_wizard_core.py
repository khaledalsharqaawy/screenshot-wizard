# -*- coding: utf-8 -*-
"""Pure logic for the screenshot wizard: rectangle math, key handling,
Arabic/English phrases, config, file naming. No Orca or GTK imports here,
so it can be tested anywhere."""

import json
import os
import time

STEPS = [1, 10, 50]
MIN_SIZE = 10

CONFIG_PATH = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "screenshot-wizard", "config.json")

DEFAULTS = {
    "language": "ar",
    "step": 10,
    "folder": "~/Pictures/Screenshots",
    # shortcut = Insert (Orca key) + Ctrl + [Shift] + letter
    "full_key": "p", "full_shift": False,
    "select_key": "p", "select_shift": True,
}


def load_config(path=None):
    cfg = dict(DEFAULTS)
    try:
        with open(path or CONFIG_PATH, encoding="utf8") as f:
            data = json.load(f)
        for k in DEFAULTS:
            if k in data:
                cfg[k] = data[k]
    except Exception:
        pass
    if cfg["language"] not in ("ar", "en"):
        cfg["language"] = "ar"
    if cfg["step"] not in STEPS:
        cfg["step"] = 10
    return cfg


def save_config(cfg, path=None):
    path = path or CONFIG_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ---------------------------------------------------------------- phrases
PHRASES = {
    "ar": {
        "mode_on": "وضع تحديد اللقطة. المستطيل حول {what}",
        "what_window": "النافذة النشطة",
        "what_screen": "الشاشة كلها",
        "cancel": "تم الإلغاء",
        "whole_screen": "الشاشة كلها",
        "active_window": "النافذة النشطة",
        "no_window": "مفيش نافذة نشطة، الشاشة كلها",
        "saved": "اتحفظت. الملف {name}. في مجلد {folder}",
        "copied": "اتنسخت للحافظة",
        "fail_save": "فشل الحفظ. {why}",
        "fail_copy": "فشل النسخ. {why}",
        "fail_capture": "فشل التصوير",
        "full_saved": "اتصورت الشاشة كلها. {saved}",
        "pos": "من {l}، {t} إلى {r}، {b}",
        "edge_left": "الحافة الشمال {v}",
        "edge_right": "الحافة اليمين {v}",
        "edge_top": "الحافة فوق {v}",
        "edge_bottom": "الحافة تحت {v}",
        "blocked": "مينفعش، ده آخر حد",
        "moved": "{l}، {t}",
        "size": "{w} في {h}",
        "expand": "كبرت. {w} في {h}",
        "shrink": "صغرت. {w} في {h}",
        "step": "الخطوة {n} بكسل",
        "coords": "الركن العلوي الشمال {l}، {t}. الركن السفلي اليمين {r}، {b}",
        "dims": "العرض {w}، الارتفاع {h}",
        "under": "تحت المستطيل: {name}",
        "under_none": "مفيش حاجة معروفة تحت المستطيل",
        "percent": "المستطيل بيغطي {p} في المية من الشاشة",
        "offscreen_no": "المستطيل كله جوه الشاشة",
        "offscreen_yes": "جزء من المستطيل بره الشاشة",
        "window_inside": "المستطيل جوه النافذة النشطة",
        "window_outside": "المستطيل بيعدي حدود النافذة النشطة",
        "window_unknown": "مش قادر أعرف حدود النافذة النشطة",
        "help": ("الأسهم تحرك المستطيل. شيفت وسهم يحرك الحافة اليسار أو فوق. "
                 "كنترول وسهم يحرك الحافة اليمين أو تحت. كنترول شيفت وسهم لفوق يكبر ولتحت يصغر. "
                 "بيج أب وبيج داون يغيروا الخطوة. إس للشاشة كلها. دبليو للنافذة. "
                 "من واحد لسبعة معلومات. إنتر يحفظ. سي ينسخ. إسكيب يلغي."),
        "settings_saved": "اتحفظت الإعدادات",
        "see_log": "السبب اتسجل في ملف السجل",
        "portal_confirm": ("هيظهرلك سؤال من النظام بيطلب إذن تصوير الشاشة. "
                           "اختار موافق أو اسمح."),
        "portal_cancel": "التصوير اتلغى",
        "no_capture_tool": ("مفيش طريقة تصوير شغالة على الجلسة دي. "
                            "شغل الفحص: screenshot-wizard doctor"),
        "no_focus": "نافذة التحديد ماخدتش التركيز، فاتلغى وضع التحديد",
    },
    "en": {
        "mode_on": "Selection mode. Rectangle around {what}",
        "what_window": "the active window",
        "what_screen": "the whole screen",
        "cancel": "Cancelled",
        "whole_screen": "Whole screen",
        "active_window": "Active window",
        "no_window": "No active window, whole screen",
        "saved": "Saved. File {name}. In folder {folder}",
        "copied": "Copied to the clipboard",
        "fail_save": "Save failed. {why}",
        "fail_copy": "Copy failed. {why}",
        "fail_capture": "Capture failed",
        "full_saved": "Whole screen captured. {saved}",
        "pos": "From {l}, {t} to {r}, {b}",
        "edge_left": "Left edge {v}",
        "edge_right": "Right edge {v}",
        "edge_top": "Top edge {v}",
        "edge_bottom": "Bottom edge {v}",
        "blocked": "Cannot go further",
        "moved": "{l}, {t}",
        "size": "{w} by {h}",
        "expand": "Expanded. {w} by {h}",
        "shrink": "Shrunk. {w} by {h}",
        "step": "Step {n} pixels",
        "coords": "Top left {l}, {t}. Bottom right {r}, {b}",
        "dims": "Width {w}, height {h}",
        "under": "Under the rectangle: {name}",
        "under_none": "Nothing known under the rectangle",
        "percent": "The rectangle covers {p} percent of the screen",
        "offscreen_no": "The rectangle is fully on screen",
        "offscreen_yes": "Part of the rectangle is off screen",
        "window_inside": "The rectangle is inside the active window",
        "window_outside": "The rectangle goes beyond the active window",
        "window_unknown": "The active window bounds are unknown",
        "help": ("Arrows move the rectangle. Shift plus arrow moves the left or top edge. "
                 "Control plus arrow moves the right or bottom edge. Control Shift Up expands, Down shrinks. "
                 "Page Up and Page Down change the step. S whole screen. W active window. "
                 "1 to 7 give information. Enter saves. C copies. Escape cancels."),
        "settings_saved": "Settings saved",
        "see_log": "The reason was written to the log file",
        "portal_confirm": ("The system will ask for permission to take a screenshot. "
                           "Choose allow."),
        "portal_cancel": "The screenshot was cancelled",
        "no_capture_tool": ("No working screenshot method on this session. "
                            "Run: screenshot-wizard doctor"),
        "no_focus": "The selection window did not get focus, so it was cancelled",
    },
}


def phrase(lang, key, **kw):
    table = PHRASES.get(lang) or PHRASES["ar"]
    text = table.get(key) or PHRASES["ar"][key]
    return text.format(**kw) if kw else text


# ------------------------------------------------------------- rectangle
class Rect:
    """Rectangle in screen pixels, clamped to a screen of size sw x sh.
    The rectangle may be set partly off-screen only from outside (a window
    that sticks out); user moves clamp to the screen."""

    def __init__(self, x, y, w, h, sw, sh):
        self.sw, self.sh = int(sw), int(sh)
        self.x, self.y = int(x), int(y)
        self.w, self.h = max(MIN_SIZE, int(w)), max(MIN_SIZE, int(h))

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def tup(self):
        return (self.x, self.y, self.w, self.h)

    def clamp_to_screen(self):
        self.w = min(self.w, self.sw)
        self.h = min(self.h, self.sh)
        self.x = max(0, min(self.x, self.sw - self.w))
        self.y = max(0, min(self.y, self.sh - self.h))

    def move(self, dx, dy):
        nx = max(0, min(self.x + dx, self.sw - self.w))
        ny = max(0, min(self.y + dy, self.sh - self.h))
        ok = (nx, ny) != (self.x, self.y)
        self.x, self.y = nx, ny
        return ok

    def move_left_edge(self, d):
        nx = self.x + d
        if nx < 0 or nx > self.right - MIN_SIZE:
            return False
        self.w -= d
        self.x = nx
        return True

    def move_top_edge(self, d):
        ny = self.y + d
        if ny < 0 or ny > self.bottom - MIN_SIZE:
            return False
        self.h -= d
        self.y = ny
        return True

    def move_right_edge(self, d):
        nr = self.right + d
        if nr > self.sw or nr - self.x < MIN_SIZE:
            return False
        self.w = nr - self.x
        return True

    def move_bottom_edge(self, d):
        nb = self.bottom + d
        if nb > self.sh or nb - self.y < MIN_SIZE:
            return False
        self.h = nb - self.y
        return True

    def grow(self, d):
        """d>0 expands every side by d, d<0 contracts. Clamped to screen."""
        l, t, r, b = self.x - d, self.y - d, self.right + d, self.bottom + d
        l, t = max(0, l), max(0, t)
        r, b = min(self.sw, r), min(self.sh, b)
        if r - l < MIN_SIZE or b - t < MIN_SIZE:
            return False
        if (l, t, r - l, b - t) == self.tup():
            return False
        self.x, self.y, self.w, self.h = l, t, r - l, b - t
        return True

    def percent(self):
        vis_w = max(0, min(self.right, self.sw) - max(self.x, 0))
        vis_h = max(0, min(self.bottom, self.sh) - max(self.y, 0))
        return round(100.0 * vis_w * vis_h / float(self.sw * self.sh))

    def off_screen(self):
        return self.x < 0 or self.y < 0 or self.right > self.sw or self.bottom > self.sh

    def exceeds(self, win):
        """win = (x, y, w, h) or None. True if we go beyond it, None unknown."""
        if not win:
            return None
        wx, wy, ww, wh = win
        return (self.x < wx or self.y < wy or self.right > wx + ww
                or self.bottom > wy + wh)


# ------------------------------------------------------------ key logic
# Keys are given as (name, ctrl, shift). name is a Gdk keyval name.
def interpret_key(name, ctrl, shift):
    """Map a key press to an action tuple, or None. Pure function."""
    n = name
    arrows = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}
    if n in arrows:
        dx, dy = arrows[n]
        if ctrl and shift:
            if n == "Up":
                return ("grow", 1)
            if n == "Down":
                return ("grow", -1)
            return None
        if ctrl:
            return ("edge_right", dx) if dx else ("edge_bottom", dy)
        if shift:
            return ("edge_left", dx) if dx else ("edge_top", dy)
        return ("move", dx, dy)
    if n == "Page_Up":
        return ("step", 1)
    if n == "Page_Down":
        return ("step", -1)
    low = n.lower()
    if low == "s" and not ctrl:
        return ("screen",)
    if low == "w" and not ctrl:
        return ("window",)
    if low == "c" and not ctrl:
        return ("copy",)
    if n in ("Return", "KP_Enter"):
        return ("save",)
    if n == "Escape":
        return ("cancel",)
    if n == "space":
        return ("all",)
    if n in ("question", "F1", "h", "H"):
        return ("help",)
    digits = {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7}
    if n in digits:
        return ("info", digits[n])
    kp = {"KP_" + k: v for k, v in digits.items()}
    if n in kp:
        return ("info", kp[n])
    return ("ignore",)


def cycle_step(step, direction):
    i = STEPS.index(step) if step in STEPS else 1
    i = max(0, min(len(STEPS) - 1, i + direction))
    return STEPS[i]


class Session:
    """State machine for the selection mode. Speaks through `say`."""

    def __init__(self, rect, window_rect, say, lang="ar", step=10,
                 under_fn=None, save_fn=None, copy_fn=None, redraw=None,
                 close=None):
        self.rect, self.win = rect, window_rect
        self.say, self.lang, self.step = say, lang, step
        self.under_fn = under_fn or (lambda r: None)
        self.save_fn = save_fn or (lambda r: ("", ""))
        self.copy_fn = copy_fn or (lambda r: None)
        self.redraw = redraw or (lambda: None)
        self.close = close or (lambda: None)
        self.done = False

    def t(self, key, **kw):
        return phrase(self.lang, key, **kw)

    def _coords(self):
        r = self.rect
        return dict(l=r.x, t=r.y, r=r.right, b=r.bottom)

    def info(self, n):
        r = self.rect
        if n == 1:
            return self.t("coords", **self._coords())
        if n == 2:
            return self.t("dims", w=r.w, h=r.h)
        if n == 3:
            name = self.under_fn(r)
            return self.t("under", name=name) if name else self.t("under_none")
        if n == 4:
            return self.t("percent", p=r.percent())
        if n == 5:
            return self.t("offscreen_yes" if r.off_screen() else "offscreen_no")
        if n == 6:
            e = r.exceeds(self.win)
            if e is None:
                return self.t("window_unknown")
            return self.t("window_outside" if e else "window_inside")
        if n == 7:
            return self.t("step", n=self.step)
        return ""

    def handle(self, name, ctrl=False, shift=False):
        act = interpret_key(name, ctrl, shift)
        if not act or act[0] == "ignore" or self.done:
            return act
        r, k = self.rect, act[0]
        s = self.step
        if k == "move":
            ok = r.move(act[1] * s, act[2] * s)
            self.say(self.t("moved", l=r.x, t=r.y) if ok else self.t("blocked"))
        elif k == "edge_left":
            ok = r.move_left_edge(act[1] * s)
            self.say(self.t("edge_left", v=r.x) if ok else self.t("blocked"))
        elif k == "edge_top":
            ok = r.move_top_edge(act[1] * s)
            self.say(self.t("edge_top", v=r.y) if ok else self.t("blocked"))
        elif k == "edge_right":
            ok = r.move_right_edge(act[1] * s)
            self.say(self.t("edge_right", v=r.right) if ok else self.t("blocked"))
        elif k == "edge_bottom":
            ok = r.move_bottom_edge(act[1] * s)
            self.say(self.t("edge_bottom", v=r.bottom) if ok else self.t("blocked"))
        elif k == "grow":
            ok = r.grow(act[1] * s)
            if ok:
                self.say(self.t("expand" if act[1] > 0 else "shrink", w=r.w, h=r.h))
            else:
                self.say(self.t("blocked"))
        elif k == "step":
            self.step = cycle_step(self.step, act[1])
            self.say(self.t("step", n=self.step))
        elif k == "screen":
            r.x, r.y, r.w, r.h = 0, 0, r.sw, r.sh
            self.say(self.t("whole_screen"))
        elif k == "window":
            if self.win:
                r.x, r.y, r.w, r.h = self.win
                self.say(self.t("active_window"))
            else:
                r.x, r.y, r.w, r.h = 0, 0, r.sw, r.sh
                self.say(self.t("no_window"))
        elif k == "info":
            self.say(self.info(act[1]))
        elif k == "all":
            self.say(". ".join(self.info(i) for i in (1, 2, 3, 4, 5, 6, 7)))
        elif k == "help":
            self.say(self.t("help"))
        elif k == "save":
            self.done = True
            self.close()
            self.say(self._do_save())
        elif k == "copy":
            self.done = True
            self.close()
            self.say(self._do_copy())
        elif k == "cancel":
            self.done = True
            self.close()
            self.say(self.t("cancel"))
        self.redraw()
        return act

    def _do_save(self):
        try:
            name, folder = self.save_fn(self.rect)
            return self.t("saved", name=name, folder=folder)
        except Exception as e:
            return self.t("fail_save", why=str(e))

    def _do_copy(self):
        try:
            self.copy_fn(self.rect)
            return self.t("copied")
        except Exception as e:
            return self.t("fail_copy", why=str(e))


def timestamp_name(now=None):
    return time.strftime("screenshot-%Y%m%d-%H%M%S.png", time.localtime(now))


def unique_path(folder, name):
    folder = os.path.expanduser(folder)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(path):
        path = "%s-%d%s" % (base, i, ext)
        i += 1
    return path


# ---------------------------------------------------------------- logging
LOG_PATH = os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
    "screenshot-wizard", "log.txt")


def log(msg, path=None):
    """Append one line to the log. Never raises."""
    path = path or LOG_PATH
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            if os.path.getsize(path) > 200000:
                os.replace(path, path + ".old")
        except OSError:
            pass
        with open(path, "a", encoding="utf8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def read_log(n=40, path=None):
    try:
        with open(path or LOG_PATH, encoding="utf8") as f:
            return f.read().splitlines()[-n:]
    except Exception:
        return []
