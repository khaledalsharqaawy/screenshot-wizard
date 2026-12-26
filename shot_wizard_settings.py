#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Settings window. Only standard labelled GTK widgets, fully keyboard driven."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import shot_wizard_core as core


def labelled(grid, row, text, widget):
    lab = Gtk.Label(label=text, xalign=1)
    lab.set_mnemonic_widget(widget)
    lab.set_use_underline(True)
    grid.attach(lab, 0, row, 1, 1)
    grid.attach(widget, 1, row, 1, 1)
    widget.get_accessible().set_name(text.replace("_", ""))


def main():
    cfg = core.load_config()
    dlg = Gtk.Dialog(title="إعدادات مصور الشاشة")
    dlg.add_button("_حفظ", Gtk.ResponseType.OK)
    dlg.add_button("إل_غاء", Gtk.ResponseType.CANCEL)
    grid = Gtk.Grid(row_spacing=8, column_spacing=8, margin=12)
    dlg.get_content_area().add(grid)

    lang = Gtk.ComboBoxText()
    lang.append("ar", "عربي")
    lang.append("en", "English")
    lang.set_active_id(cfg["language"])
    labelled(grid, 0, "لغة _النطق", lang)

    step = Gtk.ComboBoxText()
    for s in core.STEPS:
        step.append(str(s), "%d بكسل" % s)
    step.set_active_id(str(cfg["step"]))
    labelled(grid, 1, "_الخطوة الأولية", step)

    folder = Gtk.Entry(text=cfg["folder"])
    labelled(grid, 2, "_مجلد الحفظ", folder)

    fk = Gtk.Entry(text=cfg["full_key"], max_length=1)
    labelled(grid, 3, "حرف تصوير الشاشة _كلها (مع إنسرت وكنترول)", fk)
    fs = Gtk.CheckButton(label="مع _شيفت (تصوير الشاشة)")
    fs.set_active(cfg["full_shift"])
    grid.attach(fs, 1, 4, 1, 1)

    sk = Gtk.Entry(text=cfg["select_key"], max_length=1)
    labelled(grid, 5, "حرف وضع ال_تحديد (مع إنسرت وكنترول)", sk)
    ss = Gtk.CheckButton(label="مع ش_يفت (وضع التحديد)")
    ss.set_active(cfg["select_shift"])
    grid.attach(ss, 1, 6, 1, 1)

    dlg.show_all()
    while True:
        r = dlg.run()
        if r != Gtk.ResponseType.OK:
            break
        a, b = fk.get_text().strip().lower(), sk.get_text().strip().lower()
        if not (a.isalpha() and a.isascii() and b.isalpha() and b.isascii()):
            continue
        if (a, fs.get_active()) == (b, ss.get_active()):
            continue
        cfg.update(language=lang.get_active_id(), step=int(step.get_active_id()),
                   folder=folder.get_text().strip() or core.DEFAULTS["folder"],
                   full_key=a, full_shift=fs.get_active(),
                   select_key=b, select_shift=ss.get_active())
        core.save_config(cfg)
        print("saved")
        break
    dlg.destroy()


if __name__ == "__main__":
    main()
