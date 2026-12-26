#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار مسار Wayland عن طريق بوابة سطح المكتب (ببوابة مزيفة).

التشغيل: dbus-run-session -- python3 tests/test_portal.py
"""

import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
sys.path.insert(0, ADDON)

import gi  # noqa: E402
from gi.repository import GdkPixbuf, GLib  # noqa: E402

import shot_wizard_core as core  # noqa: E402

TMP = tempfile.mkdtemp(prefix="swz-portal-")
core.LOG_PATH = os.path.join(TMP, "log.txt")
core.CONFIG_PATH = os.path.join(TMP, "config.json")
IMAGE = os.path.join(TMP, "portal-shot.png")

pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 640, 480)
pixbuf.fill(0x3366ccff)
pixbuf.savev(IMAGE, "png", [], [])

import shot_wizard_gtk as g  # noqa: E402

FAILS = 0


def check(cond, msg):
    global FAILS
    if cond:
        print("  ok: " + msg)
    else:
        print("  FAIL: " + msg)
        FAILS += 1


def start_portal(mode):
    env = dict(os.environ, FAKE_PORTAL_MODE=mode, FAKE_PORTAL_IMAGE=IMAGE)
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "fake_portal.py")],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True)
    for _ in range(100):
        if g.portal_version() is not None:
            return proc
        time.sleep(0.05)
    out = ""
    try:
        proc.terminate()
        out = proc.stdout.read()
    except Exception:
        pass
    raise SystemExit("البوابة المزيفة ماشتغلتش. %s" % out)


def stop_portal(proc):
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        pass
    for _ in range(100):
        if g.portal_version() is None:
            return
        time.sleep(0.05)


def call_capture(timeout_ms=8000):
    """بينادي capture_full_async ويلف الـ main loop لحد ما الرد يوصل."""
    result = {}
    loop = GLib.MainLoop()

    def callback(pb, error, source):
        result["pb"] = pb
        result["error"] = error
        result["source"] = source
        loop.quit()

    started = g.capture_full_async(callback, timeout_seconds=20)
    if started:
        GLib.timeout_add(timeout_ms, lambda: (loop.quit(), False)[1])
        loop.run()
    return started, result


def test_wayland_detection():
    print("== كشف الجلسة")
    saved = {k: os.environ.get(k) for k in ("WAYLAND_DISPLAY", "XDG_SESSION_TYPE", "DISPLAY")}
    try:
        os.environ.pop("DISPLAY", None)
        os.environ["WAYLAND_DISPLAY"] = "wayland-0"
        check(g.is_wayland(), "WAYLAND_DISPLAY معناها Wayland")
        os.environ.pop("WAYLAND_DISPLAY")
        os.environ["XDG_SESSION_TYPE"] = "wayland"
        check(g.is_wayland(), "XDG_SESSION_TYPE=wayland معناها Wayland")
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_no_portal():
    print("== البوابة مش موجودة")
    check(g.portal_version() is None, "البوابة مش متاحة (وهي فعلًا مش شغالة)")
    started, result = call_capture()
    check(started is False, "capture_full_async رجّع False")
    check(result.get("error"), "في رسالة خطأ للمستخدم: %s" % result.get("error"))


def test_success():
    print("== تصوير ناجح عن طريق البوابة")
    proc = start_portal("ok")
    try:
        check(g.portal_version() == 2, "قرينا إصدار الواجهة = 2")
        started, result = call_capture()
        check(started is True, "الطلب اتبعت")
        pb = result.get("pb")
        check(pb is not None, "وصلت صورة")
        check(pb is not None and (pb.get_width(), pb.get_height()) == (640, 480),
              "مقاس الصورة صح 640x480")
        check(result.get("source") == IMAGE, "عرفنا مسار صورة البوابة")

        folder = os.path.join(TMP, "shots")
        os.makedirs(folder, exist_ok=True)
        saved = g.save_portal_pixbuf(pb, folder, result.get("source"))
        check(os.path.exists(saved), "اتحفظت في مجلدنا: %s" % os.path.basename(saved))
        check(not os.path.exists(IMAGE), "نسخة البوابة اتشالت بعد الحفظ")
    finally:
        stop_portal(proc)


def test_cancel():
    print("== المستخدم لغى من نافذة البوابة")
    proc = start_portal("cancel")
    try:
        started, result = call_capture()
        check(started is True, "الطلب اتبعت")
        check(result.get("pb") is None, "مفيش صورة")
        check("اتلغى" in (result.get("error") or ""), "رسالة الإلغاء واضحة: %s"
              % result.get("error"))
    finally:
        stop_portal(proc)


def test_error():
    print("== البوابة رجّعت خطأ")
    proc = start_portal("error")
    try:
        started, result = call_capture()
        check(started is True, "الطلب اتبعت")
        check(result.get("pb") is None, "مفيش صورة")
        check(bool(result.get("error")), "في رسالة خطأ: %s" % result.get("error"))
    finally:
        stop_portal(proc)


def main():
    print("اختبار بوابة سطح المكتب")
    test_wayland_detection()
    test_no_portal()
    test_success()
    test_cancel()
    test_error()
    print("")
    if FAILS:
        print("%d اختبار فشل" % FAILS)
        return 1
    print("كل اختبارات البوابة نجحت")
    return 0


if __name__ == "__main__":
    sys.exit(main())
