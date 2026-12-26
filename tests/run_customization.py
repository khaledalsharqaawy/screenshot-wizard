#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بيحمّل ملف التخصيص الحقيقي زي ما أوركا بتعمله بالظبط.

الاستخدام: run_customization.py <fake_orca_dir> <customizations.py>
"""
import importlib.util
import os
import sys
import tempfile

fake, cust = sys.argv[1], sys.argv[2]
tmp = tempfile.mkdtemp(prefix="swz-cust-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
os.environ["XDG_CACHE_HOME"] = os.path.join(tmp, "cache")
sys.path.insert(0, fake)

spec = importlib.util.spec_from_file_location("orca-customizations", cust)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)  # زي orca_bin._load_customizations

from gi.repository import GLib
ctx = GLib.MainContext.default()
for _ in range(200):
    ctx.iteration(False)

from orca import command_manager
cmds = command_manager.get_manager().get_keyboard_commands()
assert set(cmds) == {"screenshot_wizard_full", "screenshot_wizard_select"}, cmds
for cmd in cmds.values():
    kb = cmd.get_keybinding()
    assert kb is not None and kb.has_grabs(), cmd.get_name()
print("customization file registered 2 commands with grabs")
