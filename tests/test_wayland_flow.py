#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار مسار Wayland كامل: بوابة → صورة → تحديد بالمفاتيح → حفظ.

بيشتغل على Xvfb مع بوابة مزيفة، وبيغش في كشف الجلسة عشان يجبر مسار Wayland.
التشغيل: dbus-run-session -- xvfb-run -a python3 tests/test_wayland_flow.py
"""

import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "fake_orca_50"))
sys.path.insert(0, ADDON)

import gi  # noqa: E402
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk  # noqa: E402

import shot_wizard_core as core  # noqa: E402

TMP = tempfile.mkdtemp(prefix="swz-wl-")
core.LOG_PATH = os.path.join(TMP, "log.txt")
core.CONFIG_PATH = os.path.join(TMP, "config.json")
SHOTS = os.path.join(TMP, "shots")
IMAGE = os.path.join(TMP, "portal-shot.png")

core.save_config({"folder": SHOTS, "language": "ar", "step": 10,
                  "full_key": "p", "full_shift": False,
                  "select_key": "p", "select_shift": True})

pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 1024)
pixbuf.fill(0x22aa55ff)
pixbuf.savev(IMAGE, "png", [], [])

import shot_wizard_gtk as g  # noqa: E402
import shot_wizard_orca as wizard  # noqa: E402
from orca import speech  # noqa: E402

g.is_wayland = lambda: True  # نجبر مسار Wayland
FAILS = 0


def check(cond, msg):
    global FAILS
    if cond:
        print("  ok: " + msg)
    else:
        print("  FAIL: " + msg)
        FAILS += 1


def pump(ms=300):
    end = time.time() + ms / 1000.0
    ctx = GLib.MainContext.default()
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.01)


def start_portal():
    env = dict(os.environ, FAKE_PORTAL_MODE="ok", FAKE_PORTAL_IMAGE=IMAGE)
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "fake_portal.py")],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    for _ in range(120):
        if g.portal_version() is not None:
            return proc
        time.sleep(0.05)
    raise SystemExit("fake portal did not start")


def remake_image():
    """البوابة بتعطي ملف، والإضافة بتشيله بعد الحفظ. فنجدده قبل كل اختبار."""
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 1024)
    pixbuf.fill(0x22aa55ff)
    pixbuf.savev(IMAGE, "png", [], [])


def shot_files():
    return sorted(f for f in os.listdir(SHOTS)) if os.path.isdir(SHOTS) else []


def test_full_screen():
    print("== تصوير الشاشة كلها عن طريق البوابة")
    remake_image()
    speech.SPOKEN.clear()
    wizard.full_screen_command()
    pump(2500)
    files = shot_files()
    check(len(files) == 1, "اتحفظت صورة واحدة: %s" % files)
    check(bool(speech.SPOKEN), "اتنطق رد")
    check("اتصورت الشاشة كلها" in speech.SPOKEN[-1], "الرد صح: %s" % speech.SPOKEN[-1])


def test_selection():
    print("== وضع التحديد على Wayland (قص من صورة البوابة)")
    remake_image()
    speech.SPOKEN.clear()
    before = len(shot_files())
    wizard.selection_command()
    pump(3000)
    win = Gtk.Window.list_toplevels()
    active = [w for w in win if w.get_visible()]
    check(bool(active), "اتفتحت نافذة التحديد")
    subprocess.run(["xdotool", "key", "Right"], timeout=10)
    pump(300)
    subprocess.run(["xdotool", "key", "Return"], timeout=10)
    pump(1500)
    after = shot_files()
    check(len(after) == before + 1, "اتحفظت صورة التحديد: %s" % after)
    if len(after) > before:
        pb = GdkPixbuf.Pixbuf.new_from_file(os.path.join(SHOTS, after[-1]))
        check(pb.get_width() > 0 and pb.get_height() > 0,
              "مقاس الصورة المقصوصة %dx%d" % (pb.get_width(), pb.get_height()))
        px = pb.get_pixels()
        check(tuple(px[0:3]) == (0x22, 0xaa, 0x55),
              "بكسلات الصورة جاية من صورة البوابة: %s" % (tuple(px[0:3]),))
    check(bool(speech.SPOKEN) and "اتحفظت" in speech.SPOKEN[-1],
          "اتنطق إنها اتحفظت: %s" % (speech.SPOKEN[-1:] or "مفيش"))


def main():
    print("اختبار مسار Wayland الكامل")
    print("مقاس الشاشة:", g.screen_size())
    proc = start_portal()
    try:
        test_full_screen()
        test_selection()
    finally:
        proc.terminate()
    print("")
    if FAILS:
        print("%d اختبار فشل" % FAILS)
        print("--- log ---")
        print(core.read_log(30))
        return 1
    print("كل اختبارات Wayland نجحت")
    return 0


if __name__ == "__main__":
    sys.exit(main())
