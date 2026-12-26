#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تشخيص: بيجرب كل طرق التصوير ويطبع آخر أخطاء السجل بالعربي."""
import os
import platform
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shot_wizard_core as core

print("=== تشخيص مصور الشاشة ===")
print("الوقت:", time.strftime("%Y-%m-%d %H:%M:%S"))
print("بايثون:", platform.python_version(), "| الجلسة:", os.environ.get("XDG_SESSION_TYPE", "؟"),
      "| DISPLAY:", os.environ.get("DISPLAY", "فاضي"))
print("نسخة الإضافة: 2.1-26.04")

cfg = core.load_config()
print("الإعدادات:", cfg)

print("")
print("آخر حالة توصيل بأوركا:")
api_lines = [line for line in core.read_log(400) if "orca api=" in line]
if api_lines:
    print("  " + api_lines[-1])
else:
    print("  مفيش سطر توصيل في السجل. يعني الإضافة ما اشتغلتش جوه أوركا لسه،")
    print("  أو أوركا مااتعملش ريستارت بعد التركيب.")

print("")
try:
    import shot_wizard_gtk as g
    from gi.repository import Gdk

    sw, sh = g.screen_size()
    print("مقاس الشاشة: %dx%d | تكبير: %s | compositor: %s" % (
        sw, sh, Gdk.Window.get_scale_factor(Gdk.get_default_root_window()),
        g.is_composited()))
    print("")
    print("تجربة طرق التصوير (مربع 200 في 200 من ركن الشاشة، وبعدها الشاشة كلها):")
    for label, box in (("مربع", (0, 0, min(200, sw), min(200, sh))),
                       ("الشاشة كلها", (0, 0, sw, sh))):
        for name, fn in g.METHODS:
            try:
                pb = fn(*box)
                print("  %-12s %-12s نجحت (%dx%d)" % (label, name, pb.get_width(), pb.get_height()))
            except Exception as e:
                print("  %-12s %-12s فشلت: %s: %s" % (label, name, type(e).__name__, e))
    import shutil
    print("أدوات خارجية:", ", ".join(
        t for t in ("import", "scrot", "mate-screenshot", "gnome-screenshot", "xdotool")
        if shutil.which(t)) or "ولا واحدة")
except Exception as e:
    print("فشل التحميل:", type(e).__name__, e)

print("")
lines = core.read_log(40)
print("آخر سطور السجل (%s):" % core.LOG_PATH)
print("\n".join(lines) if lines else "السجل فاضي، يعني مفيش أخطاء متسجلة.")
print("=== انسخ كل اللي فوق وابعته ===")
