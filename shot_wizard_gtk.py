# -*- coding: utf-8 -*-
"""GTK3 + التصوير: الشاشة، الحافظة، ونافذة التحديد.

مسارين:
  * X11: تصوير مباشر من جذر الشاشة، ونافذة POPUP بتاخد الكيبورد بالـ grab.
  * Wayland: التصوير عن طريق بوابة سطح المكتب
    org.freedesktop.portal.Screenshot (أو grim لو البوابة مش موجودة)،
    ونافذة عادية بتاخد التركيز، والقص من الصورة اللي البوابة رجّعتها.
"""

import os
import random
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

import shot_wizard_core as core  # noqa: E402

PORTAL_SERVICE = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
PORTAL_SCREENSHOT = "org.freedesktop.portal.Screenshot"
PORTAL_REQUEST = "org.freedesktop.portal.Request"


class CaptureError(Exception):
    pass


# ------------------------------------------------------------- الجلسة
def is_wayland():
    """هل إحنا شغالين على Wayland؟"""
    try:
        display = Gdk.Display.get_default()
        name = type(display).__name__.lower() if display is not None else ""
        if "wayland" in name:
            return True
        if "x11" in name:
            return False
    except Exception:
        pass
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def _monitors():
    """قائمة (x, y, w, h) لكل شاشة موصولة."""
    out = []
    try:
        display = Gdk.Display.get_default()
        if display is None:
            return out
        for index in range(display.get_n_monitors()):
            geo = display.get_monitor(index).get_geometry()
            out.append((geo.x, geo.y, geo.width, geo.height))
    except Exception as e:
        core.log("monitor geometry failed: %r" % (e,))
    return out


def screen_size():
    """مقاس سطح المكتب كله. بيشتغل على X11 و Wayland."""
    try:
        root = Gdk.get_default_root_window()
        if root is not None:
            width, height = root.get_width(), root.get_height()
            if width > 0 and height > 0:
                return width, height
    except Exception:
        pass
    boxes = _monitors()
    if boxes:
        width = max(x + w for x, y, w, h in boxes)
        height = max(y + h for x, y, w, h in boxes)
        if width > 0 and height > 0:
            return width, height
    raise CaptureError("مقدرتش أعرف مقاس الشاشة")


def is_composited():
    try:
        return bool(Gdk.Screen.get_default().is_composited())
    except Exception:
        return is_wayland()


def pump(ms=120):
    """بنخلي GTK/X يعالج الأحداث المعلقة قبل أي تصوير."""
    end = time.time() + ms / 1000.0
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(0.01)
    Gdk.flush()


# ------------------------------------------------------- بوابة سطح المكتب
def _session_bus():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def portal_version():
    """إصدار واجهة التصوير في البوابة، أو None لو البوابة مش موجودة."""
    try:
        bus = _session_bus()
        if bus is None:
            return None
        reply = bus.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "NameHasOwner", GLib.Variant("(s)", (PORTAL_SERVICE,)),
            GLib.VariantType("(b)"), Gio.DBusCallFlags.NONE, 2000, None)
        if not reply.unpack()[0]:
            return None
        value = bus.call_sync(
            PORTAL_SERVICE, PORTAL_PATH, "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", (PORTAL_SCREENSHOT, "version")),
            GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 2000, None)
        version = value.unpack()[0]
        if hasattr(version, "unpack"):
            version = version.unpack()
        return int(version)
    except Exception as e:
        core.log("portal check failed: %r" % (e,))
        return None


def portal_available():
    return portal_version() is not None


def _load_pixbuf(path):
    pb = GdkPixbuf.Pixbuf.new_from_file(path)
    if pb is None or pb.get_width() <= 0:
        raise CaptureError("الصورة فاضية")
    return pb


def capture_full_async(callback, timeout_seconds=180):
    """تصوير الشاشة كلها عن طريق البوابة.

    callback(pixbuf, error_text) بتتنادى مرة واحدة.
    بترجع True لو الطلب اتبعت، False لو البوابة مش موجودة.
    """
    state = {"done": False, "subs": [], "timeout": 0, "bus": None}

    def cleanup():
        for sub in state["subs"]:
            try:
                state["bus"].signal_unsubscribe(sub)
            except Exception:
                pass
        state["subs"] = []
        if state["timeout"]:
            try:
                GLib.source_remove(state["timeout"])
            except Exception:
                pass
            state["timeout"] = 0

    def finish(pixbuf, error, source=None):
        if state["done"]:
            return
        state["done"] = True
        cleanup()
        try:
            callback(pixbuf, error, source)
        except Exception as e:
            core.log("portal callback failed: %r" % (e,))

    def on_response(_conn, _sender, _path, _iface, _signal, params):
        try:
            code, results = params.unpack()
        except Exception as e:
            core.log("portal response unreadable: %r" % (e,))
            finish(None, "رد البوابة مش مفهوم")
            return
        if code == 1:
            finish(None, "التصوير اتلغى")
            return
        if code != 0:
            finish(None, "البوابة ماوافقتش على التصوير")
            return
        uri = results.get("uri") if isinstance(results, dict) else None
        if not uri:
            finish(None, "البوابة مارجّعتش ملف صورة")
            return
        try:
            path = Gio.File.new_for_uri(uri).get_path()
            finish(_load_pixbuf(path), None, path)
        except Exception as e:
            core.log("portal image load failed: %r uri=%s" % (e, uri))
            finish(None, "مقدرتش أقرا صورة البوابة")

    def on_timeout():
        finish(None, "البوابة ماردّتش في الوقت المتوقع")
        return False

    try:
        bus = _session_bus()
    except Exception as e:
        core.log("no session bus: %r" % (e,))
        callback(None, "مفيش اتصال بـ D-Bus", None)
        return False
    if bus is None:
        callback(None, "مفيش اتصال بـ D-Bus", None)
        return False

    state["bus"] = bus

    token = "swz_%d_%d_%d" % (os.getpid(), int(time.time() * 1000) % 1000000,
                              random.randint(0, 999))
    sender = (bus.get_unique_name() or "").lstrip(":").replace(".", "_")
    expected = "%s/request/%s/%s" % (PORTAL_PATH, sender, token)

    try:
        state["subs"].append(bus.signal_subscribe(
            PORTAL_SERVICE, PORTAL_REQUEST, "Response", expected, None,
            Gio.DBusSignalFlags.NONE, on_response))
    except Exception as e:
        core.log("portal subscribe failed: %r" % (e,))

    options = {
        "handle_token": GLib.Variant("s", token),
        "interactive": GLib.Variant("b", False),
        "modal": GLib.Variant("b", True),
    }
    try:
        reply = bus.call_sync(
            PORTAL_SERVICE, PORTAL_PATH, PORTAL_SCREENSHOT, "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)),
            GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, 10000, None)
        handle = reply.unpack()[0]
    except Exception as e:
        core.log("portal Screenshot call failed: %r" % (e,))
        cleanup()
        callback(None, "البوابة مش متاحة", None)
        return False

    if handle and handle != expected:
        try:
            state["subs"].append(bus.signal_subscribe(
                PORTAL_SERVICE, PORTAL_REQUEST, "Response", handle, None,
                Gio.DBusSignalFlags.NONE, on_response))
        except Exception as e:
            core.log("portal second subscribe failed: %r" % (e,))

    state["timeout"] = GLib.timeout_add_seconds(timeout_seconds, on_timeout)
    return True


def drop_file(source, keep=None):
    """يشيل نسخة البوابة المؤقتة بعد ما نحفظ صورتنا."""
    if not source:
        return
    try:
        if keep and os.path.abspath(source) == os.path.abspath(keep):
            return
        os.unlink(source)
        core.log("removed portal copy: %s" % source)
    except OSError as e:
        core.log("could not remove portal copy %s: %r" % (source, e))


def save_portal_pixbuf(pixbuf, folder, source_path=None):
    """يحفظ صورة البوابة في مجلدنا باسمنا، ويشيل نسخة البوابة لو مختلفة."""
    target = core.unique_path(folder, core.timestamp_name())
    pixbuf.savev(target, "png", [], [])
    drop_file(source_path, target)
    return target


# ------------------------------------------------------------- التصوير
def _clamp(x, y, w, h, sw, sh):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(sw, int(x + w)), min(sh, int(y + h))
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, y0, x1 - x0, y1 - y0


def _crop_snapshot(snapshot, x, y, w, h, sw, sh):
    """يقص منطقة من صورة كاملة اتاخدت قبل كده (بتتعامل مع التكبير)."""
    box = _clamp(x, y, w, h, sw, sh)
    if box is None:
        return None
    bx, by, bw, bh = box
    k = snapshot.get_width() / float(sw)
    sx, sy = int(bx * k), int(by * k)
    ssw, ssh = int(bw * k), int(bh * k)
    ssw = max(1, min(ssw, snapshot.get_width() - sx))
    ssh = max(1, min(ssh, snapshot.get_height() - sy))
    return snapshot.new_subpixbuf(sx, sy, ssw, ssh).copy()


def _m_gdk_root(x, y, w, h):
    root = Gdk.get_default_root_window()
    if root is None:
        raise CaptureError("مفيش جذر شاشة (Wayland)")
    pb = Gdk.pixbuf_get_from_window(root, x, y, w, h)
    if pb is None:
        raise CaptureError("pixbuf_get_from_window رجّع فاضي")
    return pb


def _m_gdk_surface(x, y, w, h):
    import cairo

    root = Gdk.get_default_root_window()
    if root is None:
        raise CaptureError("مفيش جذر شاشة (Wayland)")
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(surf)
    Gdk.cairo_set_source_window(cr, root, -x, -y)
    cr.paint()
    pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, w, h)
    if pb is None:
        raise CaptureError("pixbuf_get_from_surface رجّع فاضي")
    return pb


def _m_xlib(x, y, w, h):
    import ctypes
    import ctypes.util

    xl = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")

    class XImage(ctypes.Structure):
        _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int),
                    ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                    ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int),
                    ("bitmap_unit", ctypes.c_int), ("bitmap_bit_order", ctypes.c_int),
                    ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                    ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int),
                    ("red_mask", ctypes.c_ulong), ("green_mask", ctypes.c_ulong),
                    ("blue_mask", ctypes.c_ulong)]

    xl.XOpenDisplay.restype = ctypes.c_void_p
    xl.XDefaultRootWindow.restype = ctypes.c_ulong
    xl.XGetImage.restype = ctypes.POINTER(XImage)
    xl.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
                             ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                             ctypes.c_ulong, ctypes.c_int]
    dpy = xl.XOpenDisplay(None)
    if not dpy:
        raise CaptureError("XOpenDisplay فشل (مش جلسة X11؟)")
    try:
        root = xl.XDefaultRootWindow(ctypes.c_void_p(dpy))
        img = xl.XGetImage(ctypes.c_void_p(dpy), root, x, y, w, h,
                           0xFFFFFFFF, 2)  # ZPixmap
        if not img:
            raise CaptureError("XGetImage رجّع NULL")
        im = img.contents
        if im.bits_per_pixel != 32:
            raise CaptureError("bits_per_pixel مش مدعوم: %d" % im.bits_per_pixel)
        raw = ctypes.string_at(im.data, im.bytes_per_line * im.height)
        rgb = bytearray(w * h * 3)
        bpl = im.bytes_per_line
        for row in range(h):
            line = raw[row * bpl:row * bpl + w * 4]
            o = row * w * 3
            rgb[o + 0:o + w * 3:3] = line[2::4]
            rgb[o + 1:o + w * 3:3] = line[1::4]
            rgb[o + 2:o + w * 3:3] = line[0::4]
        return GdkPixbuf.Pixbuf.new_from_bytes(
            GLib.Bytes.new(bytes(rgb)), GdkPixbuf.Colorspace.RGB, False, 8,
            w, h, w * 3)
    finally:
        xl.XCloseDisplay(ctypes.c_void_p(dpy))


def _m_external(x, y, w, h):
    """أدوات خارجية: grim على Wayland، وغيرها على X11."""
    import shutil
    import subprocess
    import tempfile

    tmp = tempfile.mkdtemp(prefix="swz-")
    target = os.path.join(tmp, "full.png")
    commands = []
    if shutil.which("grim"):
        commands.append(["grim", target])
    if shutil.which("import"):
        commands.append(["import", "-window", "root", target])
    if shutil.which("scrot"):
        commands.append(["scrot", "-o", target])
    if shutil.which("mate-screenshot"):
        commands.append(["mate-screenshot", "-f", target])
    if shutil.which("gnome-screenshot"):
        commands.append(["gnome-screenshot", "-f", target])
    errors = []
    for command in commands:
        try:
            subprocess.run(command, timeout=15, capture_output=True)
            if os.path.exists(target) and os.path.getsize(target) > 0:
                full = GdkPixbuf.Pixbuf.new_from_file(target)
                box = _clamp(x, y, w, h, full.get_width(), full.get_height())
                if box is None:
                    raise CaptureError("المنطقة بره الصورة")
                return full.new_subpixbuf(*box).copy()
        except Exception as e:
            errors.append("%s: %s" % (command[0], e))
        finally:
            try:
                if os.path.exists(target):
                    os.unlink(target)
            except OSError:
                pass
    raise CaptureError("مفيش أداة تصوير خارجية شغالة (%s)"
                       % ("; ".join(errors) or "مفيش أدوات منصبة"))


METHODS = [("gdk_root", _m_gdk_root), ("gdk_surface", _m_gdk_surface),
           ("xlib", _m_xlib), ("external", _m_external)]


def capture_pixbuf(x, y, w, h, snapshot=None):
    """تصوير منطقة. بيجرب كل الطرق وبيسجل كل فشل.

    على Wayland الصورة اللي البوابة رجّعتها (snapshot) هي المصدر الأساسي.
    """
    sw, sh = screen_size()
    box = _clamp(x, y, w, h, sw, sh)
    ctx = "rect=(%s,%s,%s,%s) screen=%sx%s" % (x, y, w, h, sw, sh)
    if box is None:
        core.log("capture failed: rectangle outside the screen. " + ctx)
        raise CaptureError("المستطيل خارج الشاشة")

    reasons = []
    if snapshot is not None and is_wayland():
        try:
            pb = _crop_snapshot(snapshot, x, y, w, h, sw, sh)
            if pb is not None:
                return pb
        except Exception as e:
            reasons.append("snapshot: %s" % e)

    bx, by, bw, bh = box
    for name, func in METHODS:
        try:
            pixbuf = func(bx, by, bw, bh)
            if pixbuf is not None and pixbuf.get_width() > 0:
                if reasons:
                    core.log("capture ok via %s after failures: %s. %s"
                             % (name, "; ".join(reasons), ctx))
                return pixbuf
            reasons.append("%s: empty" % name)
        except Exception as e:
            reasons.append("%s: %s: %s" % (name, type(e).__name__, e))

    if snapshot is not None:
        try:
            pixbuf = _crop_snapshot(snapshot, x, y, w, h, sw, sh)
            if pixbuf is not None:
                core.log("capture ok via snapshot after failures: %s. %s"
                         % ("; ".join(reasons), ctx))
                return pixbuf
        except Exception as e:
            reasons.append("snapshot: %s" % e)

    core.log("capture FAILED: %s. %s" % ("; ".join(reasons), ctx))
    raise CaptureError("; ".join(reasons))


def save_png(pixbuf, folder, name=None):
    path = core.unique_path(folder, name or core.timestamp_name())
    pixbuf.savev(path, "png", [], [])
    return path


def copy_to_clipboard(pixbuf):
    cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    cb.set_image(pixbuf)
    cb.store()
    pump(50)


# ------------------------------------------------------- نافذة التحديد
class Overlay(Gtk.Window):
    """إطار شفاف حوالين المستطيل.

    على X11: نافذة POPUP من غير فوكس + grab للكيبورد (زي الأول بالظبط).
    على Wayland: نافذة عادية fullscreen بتاخد التركيز من الـ compositor،
    ولو ماخدتش التركيز بتتقفل فورًا علشان مايحصلش إن المستخدم يتعلق
    قدام شاشة من غير كيبورد.
    """

    def __init__(self, rect, on_key, wayland=None):
        self.wayland = is_wayland() if wayland is None else bool(wayland)
        if self.wayland:
            super().__init__(type=Gtk.WindowType.TOPLEVEL)
        else:
            super().__init__(type=Gtk.WindowType.POPUP)
        self.rect = rect
        self.on_key = on_key
        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        if self.wayland:
            self.set_accept_focus(True)
            self.set_focus_on_map(True)
        else:
            self.set_accept_focus(False)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and (self.wayland or screen.is_composited()):
            self.set_visual(visual)
            self.composited = True
        else:
            self.composited = False
        sw, sh = screen_size()
        self.move(0, 0)
        self.set_default_size(sw, sh)
        self.resize(sw, sh)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        self.connect("draw", self._draw)
        self.connect("key-press-event", self._key)
        if self.wayland:
            self.connect("focus-out-event", self._focus_lost)
        self.grabbed = False
        self._lost_focus_once = False

    def _draw(self, widget, cr):
        import cairo

        cr.set_operator(cairo.OPERATOR_SOURCE)
        if self.composited:
            cr.set_source_rgba(0, 0, 0, 0.0)
        else:
            cr.set_source_rgba(0, 0, 0, 1)
        cr.paint()
        r = self.rect
        cr.set_operator(cairo.OPERATOR_OVER)
        if self.composited:
            cr.set_source_rgba(0, 0, 0, 0.35)
            try:
                sw, sh = screen_size()
            except Exception:
                sw, sh = self.get_allocated_width(), self.get_allocated_height()
            cr.rectangle(0, 0, sw, sh)
            cr.rectangle(r.x, r.y, r.w, r.h)
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.fill()
        cr.set_line_width(4)
        cr.set_source_rgba(1, 1, 1, 1)
        cr.rectangle(r.x + 2, r.y + 2, r.w - 4, r.h - 4)
        cr.stroke()
        cr.set_line_width(2)
        cr.set_source_rgba(0.9, 0.1, 0.1, 1)
        cr.rectangle(r.x + 2, r.y + 2, r.w - 4, r.h - 4)
        cr.stroke()
        return False

    def _key(self, widget, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        ctrl = bool(ev.state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(ev.state & Gdk.ModifierType.SHIFT_MASK)
        self.on_key(name, ctrl, shift)
        return True

    def _focus_lost(self, widget, event):
        if not self.grabbed:
            return False
        if self._lost_focus_once:
            return False
        self._lost_focus_once = True
        try:
            self.on_key("Escape", False, False)
        except Exception as e:
            core.log("focus lost handler failed: %r" % (e,))
        return False

    def open(self):
        if self.wayland:
            return self._open_wayland()
        self.show_all()
        pump(60)
        win = self.get_window()
        try:
            import cairo

            win.input_shape_combine_region(cairo.Region(), 0, 0)
        except Exception:
            pass
        self._shape()
        seat = Gdk.Display.get_default().get_default_seat()
        status = seat.grab(win, Gdk.SeatCapabilities.KEYBOARD, False, None, None, None)
        self.grabbed = status == Gdk.GrabStatus.SUCCESS
        return self.grabbed

    def _open_wayland(self):
        """على Wayland مفيش grab: بنعتمد على إن الـ compositor يدينا التركيز."""
        self._fullscreen_on_rect_monitor()
        self.show_all()
        self.present()
        pump(250)
        self.grabbed = bool(self.is_active() or self.has_toplevel_focus())
        if not self.grabbed:
            self.present()
            pump(400)
            self.grabbed = bool(self.is_active() or self.has_toplevel_focus())
        return self.grabbed

    def _fullscreen_on_rect_monitor(self):
        try:
            screen = self.get_screen()
            display = self.get_display()
            boxes = _monitors()
            if not boxes:
                self.fullscreen()
                return
            center_x = self.rect.x + self.rect.w // 2
            center_y = self.rect.y + self.rect.h // 2
            chosen = 0
            for index, (x, y, w, h) in enumerate(boxes):
                if x <= center_x <= x + w and y <= center_y <= y + h:
                    chosen = index
                    break
            if hasattr(self, "fullscreen_on_monitor"):
                self.fullscreen_on_monitor(screen, chosen)
            else:
                self.fullscreen()
        except Exception as e:
            core.log("fullscreen on monitor failed: %r" % (e,))
            try:
                self.fullscreen()
            except Exception:
                pass

    def close_overlay(self):
        try:
            if self.grabbed and not self.wayland:
                try:
                    Gdk.Display.get_default().get_default_seat().ungrab()
                except Exception as e:
                    core.log("ungrab failed: %r" % (e,))
            self.grabbed = False
        finally:
            try:
                self.hide()
            except Exception:
                pass
            pump(200 if not self.wayland else 120)
            try:
                self.destroy()
            except Exception:
                pass
            pump(100)

    def _shape(self):
        if self.composited:
            return
        try:
            import cairo

            r = self.rect
            t = 4
            region = cairo.Region()
            for (x, y, w, h) in ((r.x, r.y, r.w, t), (r.x, r.y + r.h - t, r.w, t),
                                 (r.x, r.y, t, r.h), (r.x + r.w - t, r.y, t, r.h)):
                region.union(cairo.RectangleInt(int(x), int(y),
                                                int(max(1, w)), int(max(1, h))))
            self.get_window().shape_combine_region(region, 0, 0)
        except Exception:
            pass

    def redraw(self):
        self._shape()
        self.queue_draw()
