#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فحص الإضافة: بيطبع تقرير عربي واضح يقول إيه شغال وإيه لا وإيه الحل."""

import os
import re
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")
CACHE = os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache")
CUST = os.path.join(DATA, "orca/orca-customizations.py")
ADDON = os.path.join(DATA, "screenshot-wizard")
LOG = os.path.join(CACHE, "screenshot-wizard", "log.txt")
BEGIN = "# >>> screenshot-wizard >>>"
END = "# <<< screenshot-wizard <<<"

bad = []
notes = []


def ok(msg):
    print("  تمام: " + msg)


def no(msg, fix):
    print("  مشكلة: " + msg)
    print("    الحل: " + fix)
    bad.append(msg)


def note(msg):
    print("  تنبيه: " + msg)
    notes.append(msg)


def head(title):
    print("")
    print(title)


# ---------------------------------------------------------------- أوركا
def orca_version():
    """رقم إصدار أوركا المثبتة، أو None."""
    for cmd in (["dpkg-query", "-W", "-f=${Version}", "orca"],
                ["rpm", "-q", "--qf", "%{VERSION}", "orca"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            text = (out.stdout or "").strip()
            if out.returncode == 0 and text:
                return text
        except Exception:
            pass
    return None


def orca_major(version):
    if not version:
        return None
    match = re.match(r"\s*(\d+)", version)
    return int(match.group(1)) if match else None


def api_for(major):
    if major is None:
        return "مش معروف"
    if major >= 50:
        return "نظام الأوامر الجديد (CommandManager)"
    if major >= 47:
        return "الطريقة القديمة بأسماء بايثون الجديدة (get_key_bindings)"
    return "الطريقة القديمة (getKeyBindings)"


def portal_check():
    """إصدار واجهة التصوير في بوابة سطح المكتب، أو None."""
    try:
        import gi
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        if bus is None:
            return None
        reply = bus.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "NameHasOwner", GLib.Variant("(s)", ("org.freedesktop.portal.Desktop",)),
            GLib.VariantType("(b)"), Gio.DBusCallFlags.NONE, 2000, None)
        if not reply.unpack()[0]:
            return None
        value = bus.call_sync(
            "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
            "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", ("org.freedesktop.portal.Screenshot", "version")),
            GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 2000, None)
        version = value.unpack()[0]
        if hasattr(version, "unpack"):
            version = version.unpack()
        return int(version)
    except Exception:
        return None


def orca_running():
    try:
        out = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "orca"],
                             capture_output=True, text=True, timeout=10)
        return bool((out.stdout or "").strip())
    except Exception:
        return None


# ----------------------------------------------------------------- السجل
def log_lines(n=25):
    try:
        with open(LOG, encoding="utf8") as f:
            return f.read().splitlines()[-n:]
    except Exception:
        return []


def last_api_line():
    for line in reversed(log_lines(400)):
        if "orca api=" in line:
            return line
    return None


def main():
    print("=== فحص مصور الشاشة لأوركا ===")
    print("الوقت: " + __import__("time").strftime("%Y-%m-%d %H:%M:%S"))
    print("بايثون الفحص: %s (%s)" % (sys.version.split()[0], sys.executable))

    version = orca_version()
    major = orca_major(version)
    print("أوركا المثبتة: %s" % (version or "مش معروف"))
    print("الطريقة المتوقعة: %s" % api_for(major))
    api_line = last_api_line()
    if api_line:
        print("آخر مرة اشتغلت الإضافة: " + api_line.strip())
    else:
        print("آخر مرة اشتغلت الإضافة: مفيش أثر في السجل (يمكن أوركا مااتعملش ريستارت بعد التركيب)")

    if os.geteuid() == 0:
        note("انت شغال بـ root. الإضافة بتتثبت للمستخدم اللي بيعمل التركيب، "
             "فشغّل الأوامر من غير sudo.")

    head("١) ملفات الإضافة")
    needed = ("shot_wizard_core.py", "shot_wizard_gtk.py", "shot_wizard_orca.py",
              "shot_wizard_settings.py", "shot_wizard_debug.py", "doctor.py")
    missing = [f for f in needed if not os.path.exists(os.path.join(ADDON, f))]
    if missing:
        no("ناقص: " + ", ".join(missing), "شغّل التركيب تاني: bash install.sh")
    else:
        ok("كل الملفات موجودة في " + ADDON)

    head("٢) ملف تخصيص أوركا")
    try:
        with open(CUST, encoding="utf8") as f:
            text = f.read()
    except FileNotFoundError:
        no("ملف التخصيص مش موجود", "شغّل التركيب: bash install.sh")
        text = None
    except Exception as e:
        no("مقدرتش أقرا ملف التخصيص: %s" % e, "اتأكد من صلاحيات الملف")
        text = None

    if text is not None:
        count = text.count(BEGIN)
        if count == 1 and text.count(END) == 1:
            ok("التوصيل بأوركا موجود مرة واحدة")
        elif count == 0:
            no("الإضافة مش متوصلة بأوركا", "شغّل التركيب: bash install.sh")
        else:
            no("التوصيل مكرر %d مرة" % count, "شغّل: bash install.sh (بينضّف ويكتب من جديد)")
        try:
            compile(text, CUST, "exec")
            ok("ملف التخصيص سليم لغويًا")
        except SyntaxError as e:
            no("ملف التخصيص فيه غلط في السطر %s" % e.lineno,
               "شغّل: bash install.sh restore  (يرجّع نسختك القديمة)")

    head("٣) الاختصارات")
    recent = "\n".join(log_lines(60))
    if "customization block failed" in recent:
        no("ملف التخصيص فشل يحمّل الإضافة",
           "شغّل: screenshot-wizard debug وابعت الناتج")
    if not api_line:
        note("لسه مفيش أثر للإضافة في السجل. لو لسه مركّب، اعمل ريستارت لأوركا "
             "وبعدها شغّل الفحص ده تاني.")
    else:
        if "grabbed=0" in api_line:
            no("الإضافة اشتغلت بس الاختصار مش متسجل (يمكن حرف P محجوز عند أوركا)",
               "غيّر الحرف من الإعدادات: screenshot-wizard settings")
        elif "grabbed=1" in api_line or "grabbed=2" in api_line:
            ok("الاختصارات متسجلة عند أوركا")
        if "api=none" in api_line or "no supported orca" in api_line:
            no("نسخة أوركا دي مش مدعومة", "ابعت تقرير الفحص ده للمطور")

    head("٤) الشاشة وطريقة التصوير")
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if not session:
        session = "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11"
    if session == "wayland":
        ok("الجلسة Wayland")
        version = portal_check()
        if version:
            ok("بوابة سطح المكتب موجودة (إصدار واجهة التصوير %d)" % version)
            ok("طريقة التصوير: البوابة — هيظهرلك سؤال إذن من النظام كل مرة")
        else:
            no("بوابة سطح المكتب مش موجودة، والتصوير على Wayland بيعتمد عليها",
               "sudo apt install xdg-desktop-portal xdg-desktop-portal-gnome "
               "(أو xdg-desktop-portal-gtk) وبعدها اعمل خروج ودخول")
        if shutil.which("grim"):
            ok("grim موجودة كخطة بديلة")
        else:
            note("grim مش موجودة (خطة بديلة لو البوابة فشلت): sudo apt install grim")
    else:
        ok("الجلسة " + session)
        ok("طريقة التصوير: تصوير مباشر من X11")
    display = os.environ.get("DISPLAY")
    if display:
        ok("DISPLAY = " + display)
    else:
        note("DISPLAY فاضي: لو شغال من طرفية جوه الجلسة الرسومية عادي")

    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gtk, Gdk  # noqa: F401
        ok("جي تي كي ٣ شغالة مع بايثون ده")
    except Exception as e:
        no("جي تي كي ٣ مش متاحة: %s" % e,
           "sudo apt install python3-gi gir1.2-gtk-3.0")

    tools = [t for t in ("grim", "import", "scrot", "mate-screenshot", "gnome-screenshot")
             if shutil.which(t)]
    if tools:
        ok("أدوات تصوير احتياطية: " + ", ".join(tools))
    else:
        note("مفيش أداة تصوير خارجية (grim أو scrot أو mate-screenshot). "
             "مش ضروري، بس مفيدة كخطة بديلة")

    head("٥) الإعدادات ومجلد الحفظ")
    try:
        sys.path.insert(0, ADDON)
        import shot_wizard_core as core
        cfg = core.load_config()
        ok("الإعدادات سليمة: اللغة %s، الخطوة %s" % (cfg["language"], cfg["step"]))
        folder = os.path.expanduser(cfg["folder"])
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        if os.path.isdir(folder) and os.access(folder, os.W_OK):
            ok("مجلد الحفظ يتكتب فيه: " + folder)
        else:
            no("مجلد الحفظ مش قابل للكتابة: " + folder,
               "غيّره من الإعدادات: screenshot-wizard settings")
    except Exception as e:
        no("مشكلة في الإعدادات أو الكود: %s" % e, "شغّل التركيب تاني")

    head("٦) آخر الأخطاء من السجل")
    lines = log_lines(12)
    if lines:
        for line in lines:
            print("  " + line)
    else:
        print("  السجل فاضي: مفيش أخطاء متسجلة")

    print("")
    if bad:
        print("النتيجة: %d مشكلة" % len(bad))
    elif notes:
        print("النتيجة: كله تمام، مع %d تنبيه" % len(notes))
    else:
        print("النتيجة: كله تمام")

    print("")
    print("أوامر سريعة:")
    print("  screenshot-wizard doctor     الفحص ده")
    print("  screenshot-wizard debug      تشخيص التصوير بالتفصيل")
    print("  screenshot-wizard settings   الإعدادات")
    print("  screenshot-wizard remove     شيل الإضافة")
    print("  screenshot-wizard restore    رجّع ملف تخصيص أوركا زي ما كان")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
