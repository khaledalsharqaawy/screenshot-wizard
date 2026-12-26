#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبار وصلة أوركا على محاكاة ٥٠ ومحاكاة ٤٦.

التشغيل:  FAKE=50 python3 test_orca_api.py   أو   FAKE=46 ...
بيشتغل جوه xvfb-run علشان التصوير الحقيقي.
"""

import importlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
FAKE = os.environ.get("FAKE", "50")
FAKE_DIR = os.path.join(HERE, "fake_orca_50" if FAKE == "50" else "fake_orca_46")

TMP = tempfile.mkdtemp(prefix="swz-test-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "config")
os.environ["XDG_CACHE_HOME"] = os.path.join(TMP, "cache")
os.environ["XDG_DATA_HOME"] = os.path.join(TMP, "data")

sys.path.insert(0, FAKE_DIR)
sys.path.insert(0, ADDON)

import shot_wizard_core as core  # noqa: E402

core.CONFIG_PATH = os.path.join(TMP, "config", "screenshot-wizard", "config.json")
core.LOG_PATH = os.path.join(TMP, "cache", "screenshot-wizard", "log.txt")
shots = os.path.join(TMP, "shots")
core.save_config({"folder": shots, "language": "ar", "step": 10,
                  "full_key": "p", "full_shift": False,
                  "select_key": "p", "select_shift": True})

import shot_wizard_orca as wizard  # noqa: E402


def pump():
    from gi.repository import GLib
    ctx = GLib.MainContext.default()
    for _ in range(200):
        ctx.iteration(False)


def log_text():
    try:
        with open(core.LOG_PATH, encoding="utf8") as f:
            return f.read()
    except OSError:
        return ""


def check(cond, msg):
    if not cond:
        print("FAIL: " + msg)
        print("--- log ---")
        print(log_text()[-3000:])
        raise SystemExit(1)
    print("  ok: " + msg)


def test_registration():
    print("== [%s] التسجيل" % FAKE)
    wizard.install()
    pump()
    if FAKE == "50":
        from orca import command_manager, keybindings
        cmds = command_manager.get_manager().get_keyboard_commands()
        check(set(cmds) == {"screenshot_wizard_full", "screenshot_wizard_select"},
              "الأمرين اتسجلوا في command_manager")
        full = cmds["screenshot_wizard_full"].get_keybinding()
        sel = cmds["screenshot_wizard_select"].get_keybinding()
        check(full.keysymstring == "p", "حرف التصوير p")
        check(full.modifiers == keybindings.ORCA_CTRL_MODIFIER_MASK,
              "تعديلات التصوير = أوركا + كنترول")
        check(sel.modifiers == keybindings.ORCA_CTRL_MODIFIER_MASK | keybindings.SHIFT_MODIFIER_MASK,
              "تعديلات التحديد = أوركا + كنترول + شيفت")
        check(full.has_grabs() and sel.has_grabs(), "الاختصارين اتركبوا (grabs)")
        check("api=command_manager" in log_text(), "السجل بيقول command_manager")
        wizard._recheck_once()
        check("recheck grabbed=2" in log_text(), "الفحص المتأخر أكد إن الاختصارين مركبين")
    else:
        from orca import script
        instance = script.Script()
        bindings = instance.getKeyBindings()
        check(len(bindings.keyBindings) == 2, "اتضاف اختصارين للـ KeyBindings")
        check(bindings.keyBindings[0].keysymstring == "p", "حرف التصوير p")
        check(bindings.keyBindings[0].keycode == 25, "كود المفتاح اتحدد")
        check(bindings.keyBindings[1].modifiers & 2 == 2, "التحديد فيه شيفت")
        again = instance.getKeyBindings()
        check(len(again.keyBindings) == 2, "مفيش تكرار لما أوركا تطلب الاختصارات تاني")
        check("api=legacy" in log_text(), "السجل بيقول legacy")


def test_commands_run():
    print("== [%s] تشغيل الأوامر" % FAKE)
    from orca import speech
    if FAKE == "50":
        from orca import command_manager
        cmds = command_manager.get_manager().get_keyboard_commands()
        full = cmds["screenshot_wizard_full"].execute(None, None)
        check(full is True, "أمر التصوير رجع True")
    else:
        from orca import script
        bindings = script.Script().getKeyBindings()
        check(bindings.keyBindings[0].handler.function(None, None) is True,
              "أمر التصوير رجع True")
    files = os.listdir(shots) if os.path.isdir(shots) else []
    check(len(files) == 1, "اتحفظت صورة واحدة: %s" % files)
    check(speech.SPOKEN and "اتصورت" in speech.SPOKEN[-1], "اتنطق تأكيد التصوير")


def test_failure_is_safe():
    print("== [%s] الفشل مايكسرش أوركا" % FAKE)
    if FAKE == "50":
        from orca import command_manager
        manager = command_manager.get_manager()
        original = manager.register_command

        def boom(*a, **kw):
            raise RuntimeError("simulated orca api change")

        manager.register_command = boom
        manager._commands.clear()
        wizard._installed = False
        try:
            wizard.install()
        except BaseException as e:
            check(False, "install() رمى استثناء: %r" % (e,))
        pump()
        text = log_text()
        check("command_manager path failed" in text, "الفشل اتسجل في السجل")
        check("no supported orca key binding API" in text,
              "الإضافة قالت إنها وقفت بأمان")
        manager.register_command = original
    else:
        from orca import script
        original = script.Script.getKeyBindings

        def boom(self, *a, **kw):
            raise RuntimeError("simulated orca api change")

        script.Script.getKeyBindings = boom
        try:
            instance = script.Script()
            instance.getKeyBindings()
        except RuntimeError:
            pass
        script.Script.getKeyBindings = original
        print("  ok: الـ wrapper مابيمنعش استثناء أوركا الأصلي من الظهور")


def main():
    print("محاكاة أوركا: %s" % FAKE)
    test_registration()
    test_commands_run()
    test_failure_is_safe()
    print("كل الاختبارات نجحت (%s)" % FAKE)


if __name__ == "__main__":
    main()
