# -*- coding: utf-8 -*-
"""الوصلة بين الإضافة وأوركا.

أوركا غيّرت طريقة إضافة الأوامر والاختصارات في الإصدار ٥٠ (أوبونتو ٢٦.٠٤):

  * أوركا ٥٠ وأحدث  : orca.command_manager + keybindings.KeyBinding(keysym, modifiers)
  * أوركا ٤٦ وأقدم  : Script.getKeyBindings + input_event.InputEventHandler
  * أوركا ٤٧ - ٤٩    : Script.get_key_bindings بنفس KeyBinding القديم (محاولة)

القاعدة اللي الملف ده مبني عليها: مفيش استثناء بيطلع منه لأوركا.
أي فشل بيتكتب في ~/.cache/screenshot-wizard/log.txt، والإضافة بتسكت
من غير ما تلمس حاجة، وأوركا بتكمل شغلها عادي.
"""

import os
import sys
import traceback

_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

ADDON_VERSION = "2.1-26.04"

_installed = False
_session = None
_overlay = None
_api = "none"

# الأوامر اللي بنسجلها في أوركا ٥٠+ (مفتاح = اسم الأمر عند أوركا)
CMD_FULL = "screenshot_wizard_full"
CMD_SELECT = "screenshot_wizard_select"
GROUP = "screenshot-wizard"


# --------------------------------------------------------------- سجل
def _log(msg):
    """يكتب في ملف السجل. مايرميش استثناء أبدًا."""
    try:
        import shot_wizard_core as core
        core.log(msg)
    except BaseException:
        pass


def _log_error(context):
    _log("%s\n%s" % (context, traceback.format_exc()))


def _say(text):
    """ينطق نص عن طريق أوركا. لو فشل، مفيش مشكلة."""
    try:
        from orca import speech
        speech.speak(text)
    except BaseException:
        pass


def _cfg():
    import shot_wizard_core as core
    return core.load_config()


# --------------------------------------------------------- هندسة الشاشة
def _focus_manager():
    """يرجع مدير الفوكس في أوركا بأي اسم متاح."""
    try:
        from orca import focus_manager
    except BaseException:
        return None
    for name in ("get_manager", "getManager"):
        getter = getattr(focus_manager, name, None)
        if getter is None:
            continue
        try:
            return getter()
        except BaseException:
            _log_error("focus_manager.%s() failed" % name)
    return None


def _active_window_rect(sw, sh):
    """(x, y, w, h) للنافذة النشطة، أو None."""
    # 1. عن طريق أوركا و AT-SPI
    try:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        manager = _focus_manager()
        win = manager.get_active_window() if manager is not None else None
        if win is not None:
            coord = getattr(Atspi.CoordType, "SCREEN", None)
            if coord is not None:
                ext = Atspi.Component.get_extents(win, coord)
                if ext.width > 0 and ext.height > 0:
                    return _clip(ext.x, ext.y, ext.width, ext.height, sw, sh)
    except BaseException:
        _log_error("active window via AT-SPI failed")

    # 2. عن طريق X11 مباشرة
    try:
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk

        screen = Gdk.Screen.get_default()
        w = screen.get_active_window() if screen is not None else None
        if w is not None:
            fr = w.get_frame_extents()
            return _clip(fr.x, fr.y, fr.width, fr.height, sw, sh)
    except BaseException:
        _log_error("active window via Gdk failed")
    return None


def _clip(x, y, w, h, sw, sh):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(sw, int(x) + int(w)), min(sh, int(y) + int(h))
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    return (x0, y0, x1 - x0, y1 - y0)


def _object_under(rect):
    """اسم ونوع العنصر اللي تحت منتصف المستطيل."""
    try:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        manager = _focus_manager()
        win = manager.get_active_window() if manager is not None else None
        if win is None:
            return None
        cx = rect.x + rect.w // 2
        cy = rect.y + rect.h // 2
        coord = getattr(Atspi.CoordType, "SCREEN", None)
        obj = None
        if coord is not None:
            obj = Atspi.Component.get_accessible_at_point(win, cx, cy, coord)
        if obj is None:
            obj = win
        name = ""
        role = ""
        try:
            from orca.ax_object import AXObject
            name = AXObject.get_name(obj) or ""
            role = AXObject.get_role_name(obj) or ""
        except BaseException:
            name = obj.get_name() or ""
            role = obj.get_role_name() or ""
        text = ("%s %s" % (name, role)).strip()
        return text or None
    except BaseException:
        _log_error("object under rectangle failed")
        return None


# ------------------------------------------------------------- الأوامر
def full_screen_command(script=None, event=None):
    """تصوير الشاشة كلها وحفظها فورًا."""
    try:
        import shot_wizard_core as core
        import shot_wizard_gtk as g

        cfg = core.load_config()
        lang = cfg["language"]
        if g.is_wayland():
            _say(core.phrase(lang, "portal_confirm"))
            started = g.capture_full_async(
                lambda pb, err, src: _finish_wayland_capture(pb, err, src, cfg, lang))
            if not started:
                _log("wayland portal unavailable, trying direct capture")
                _full_screen_direct(cfg, lang)
            return True
        _full_screen_direct(cfg, lang)
    except BaseException:
        _log_error("full screen command crashed")
    return True


def _full_screen_direct(cfg, lang):
    """التصوير المباشر (X11، أو Wayland بأداة خارجية زي grim)."""
    import shot_wizard_core as core
    import shot_wizard_gtk as g

    try:
        sw, sh = g.screen_size()
        pb = g.capture_pixbuf(0, 0, sw, sh)
        path = g.save_png(pb, cfg["folder"])
        saved = core.phrase(lang, "saved", name=os.path.basename(path),
                            folder=os.path.dirname(path))
        _say(core.phrase(lang, "full_saved", saved=saved))
    except BaseException as e:
        _log_error("full screen failed: %r" % (e,))
        message = core.phrase(lang, "fail_capture")
        if g.is_wayland():
            message = core.phrase(lang, "no_capture_tool")
        _say(message + ". " + core.phrase(lang, "see_log"))


def _finish_wayland_capture(pixbuf, error, source, cfg, lang):
    """بتتنادى لما البوابة ترجّع الصورة (أو تفشل)."""
    try:
        import shot_wizard_core as core
        import shot_wizard_gtk as g

        if pixbuf is None:
            core.log("wayland capture failed: %s" % (error,))
            if error and ("اتلغى" in error or "cancel" in error.lower()):
                _say(core.phrase(lang, "portal_cancel"))
            else:
                _say(core.phrase(lang, "fail_capture") + ". " +
                     (error or "") + ". " + core.phrase(lang, "see_log"))
            return
        path = g.save_portal_pixbuf(pixbuf, cfg["folder"], source)
        saved = core.phrase(lang, "saved", name=os.path.basename(path),
                            folder=os.path.dirname(path))
        _say(core.phrase(lang, "full_saved", saved=saved))
    except BaseException:
        _log_error("finishing wayland capture failed")


def selection_command(script=None, event=None):
    """فتح وضع تحديد اللقطة."""
    try:
        global _session
        if _session is not None and not _session.done:
            return True
        import shot_wizard_core as core
        import shot_wizard_gtk as g
        from gi.repository import GLib

        if g.is_wayland():
            lang = core.load_config()["language"]
            _say(core.phrase(lang, "portal_confirm"))
            started = g.capture_full_async(_start_wayland_selection)
            if not started:
                _log("wayland portal unavailable for selection, trying direct capture")
                GLib.idle_add(_open_selection)
            return True
        GLib.idle_add(_open_selection)
    except BaseException:
        _log_error("selection command crashed")
    return True


def _start_wayland_selection(pixbuf, error, source):
    try:
        import shot_wizard_core as core

        lang = core.load_config()["language"]
        if pixbuf is None:
            core.log("wayland selection snapshot failed: %s" % (error,))
            if error and ("اتلغى" in error or "cancel" in error.lower()):
                _say(core.phrase(lang, "portal_cancel"))
            else:
                _say(core.phrase(lang, "no_capture_tool") + ". " +
                     core.phrase(lang, "see_log"))
            return
        _open_selection(pixbuf, source)
    except BaseException:
        _log_error("starting wayland selection failed")


def _open_selection(snapshot=None, source_path=None):
    global _session, _overlay
    ov = None
    try:
        import shot_wizard_core as core
        import shot_wizard_gtk as g

        cfg = core.load_config()
        lang = cfg["language"]
        sw, sh = g.screen_size()
        win = _active_window_rect(sw, sh)
        rect = core.Rect(*win, sw, sh) if win else core.Rect(0, 0, sw, sh, sw, sh)

        if snapshot is None:
            try:
                snapshot = g.capture_pixbuf(0, 0, sw, sh)
            except BaseException as e:
                _log("snapshot before overlay failed: %r" % (e,))
                if g.is_wayland():
                    _say(core.phrase(lang, "no_capture_tool") + ". " +
                         core.phrase(lang, "see_log"))
                    return False
        core.log("selection opened: win=%s screen=%sx%s snapshot=%s composited=%s wayland=%s" % (
            win, sw, sh, snapshot is not None, g.is_composited(), g.is_wayland()))

        def do_save(r):
            try:
                pb = g.capture_pixbuf(*r.tup(), snapshot=snapshot)
                path = g.save_png(pb, cfg["folder"])
            except BaseException as e:
                core.log("save failed: %r rect=%s screen=%sx%s" % (e, r.tup(), sw, sh))
                raise RuntimeError(core.phrase(lang, "see_log"))
            core.log("saved %s rect=%s" % (path, r.tup()))
            if source_path:
                g.drop_file(source_path, path)
            return os.path.basename(path), os.path.dirname(path)

        def do_copy(r):
            try:
                pb = g.capture_pixbuf(*r.tup(), snapshot=snapshot)
                g.copy_to_clipboard(pb)
            except BaseException as e:
                core.log("copy failed: %r rect=%s screen=%sx%s" % (e, r.tup(), sw, sh))
                raise RuntimeError(core.phrase(lang, "see_log"))

        def close():
            current = _state.get("ov")
            if current is not None:
                current.close_overlay()
                _state["ov"] = None
            if source_path:
                def drop():
                    g.drop_file(source_path, None)
                    return False
                try:
                    from gi.repository import GLib
                    GLib.timeout_add(1500, drop)
                except BaseException:
                    pass

        sess = core.Session(rect, win, _say, lang=lang, step=cfg["step"],
                            under_fn=_object_under, save_fn=do_save,
                            copy_fn=do_copy, close=close)

        def safe_handle(name, ctrl=False, shift=False):
            try:
                return sess.handle(name, ctrl, shift)
            except BaseException as e:
                _log_error("key handler error: %r" % (e,))
                _say(core.phrase(lang, "see_log"))
                return None

        ov = g.Overlay(rect, safe_handle)
        sess.redraw = ov.redraw
        _state["ov"] = ov
        if not ov.open():
            raise RuntimeError("focus or keyboard grab failed")
        _session, _overlay = sess, ov
        what = core.phrase(lang, "what_window" if win else "what_screen")
        _say(core.phrase(lang, "mode_on", what=what))
    except BaseException as e:
        _log_error("open selection failed: %r" % (e,))
        if ov is not None:
            try:
                ov.close_overlay()
            except BaseException:
                _log_error("could not close overlay after failure")
        try:
            import shot_wizard_core as core
            import shot_wizard_gtk as g
            lang = core.load_config()["language"]
            if g.is_wayland():
                _say(core.phrase(lang, "no_focus"))
            else:
                _say(core.phrase(lang, "fail_capture") + ". " +
                     core.phrase(lang, "see_log"))
        except BaseException:
            pass
    return False


_state = {}


# ------------------------------------------- أوركا ٥٠ وأحدث: CommandManager
def _new_modifiers(keybindings, shift):
    ctrl = getattr(keybindings, "ORCA_CTRL_MODIFIER_MASK", None)
    if ctrl is None:
        return None
    mods = ctrl
    if shift:
        mods |= getattr(keybindings, "SHIFT_MODIFIER_MASK", 2)
    return mods


def _patch_command_manager():
    """تسجيل الأمرين في نظام الأوامر الجديد (أوركا ٥٠+)."""
    from orca import command_manager, keybindings

    manager = command_manager.get_manager()
    register = getattr(manager, "register_command", None)
    if register is None:
        return False

    cfg = _cfg()
    wanted = (
        (CMD_FULL, cfg["full_key"], cfg["full_shift"], full_screen_command,
         "تصوير الشاشة كلها وحفظها"),
        (CMD_SELECT, cfg["select_key"], cfg["select_shift"], selection_command,
         "فتح وضع تحديد اللقطة"),
    )

    registered = []
    for name, key, shift, func, description in wanted:
        mods = _new_modifiers(keybindings, shift)
        if mods is None:
            _log("command_manager: ORCA_CTRL_MODIFIER_MASK missing")
            return False
        existing = None
        try:
            existing = manager.get_command(name)
        except BaseException:
            existing = None
        if existing is not None:
            registered.append(existing)
            continue
        command = register(name, func, description, key=key, modifiers=mods,
                           click_count=1, group_label=GROUP)
        registered.append(command)

    # تركيب الاختصارات (الجرابات) على الحافة
    grabbed = 0
    try:
        manager.activate_commands("screenshot wizard installed")
    except BaseException:
        _log_error("command_manager.activate_commands failed")

    for command in registered:
        try:
            kb = command.get_keybinding()
            if kb is not None and kb.has_grabs():
                grabbed += 1
            elif kb is not None:
                kb.add_grabs(_orca_modifiers())
                if kb.has_grabs():
                    grabbed += 1
        except BaseException:
            _log_error("checking grabs failed")

    _log("orca api=command_manager version=%s commands=%d grabbed=%d"
         % (_orca_version_hint(), len(registered), grabbed))
    _recheck_grabs()
    return len(registered) > 0


def _recheck_grabs():
    """بعد ما أوركا تخلص تشغيل، نتأكد تاني إن الاختصارات مركبة.

    أوركا بتركب الاختصارات لما أول سكربت يشتغل، فممكن أول فحص
    يلاقي صفر. الفحص المتأخر ده بيخلي السجل يقول الحقيقة.
    """
    try:
        from gi.repository import GLib
        for delay in (20, 60):
            GLib.timeout_add_seconds(delay, _recheck_once)
    except BaseException:
        _log_error("could not schedule grab recheck")


def _recheck_once():
    try:
        from orca import command_manager
        manager = command_manager.get_manager()
        if manager.get_command(CMD_FULL) is None or manager.get_command(CMD_SELECT) is None:
            _log("recheck: commands disappeared, registering again")
            _patch_command_manager()
            return False
        try:
            manager.activate_commands("screenshot wizard recheck")
        except BaseException:
            _log_error("recheck: activate_commands failed")
        grabbed = 0
        for name in (CMD_FULL, CMD_SELECT):
            command = manager.get_command(name)
            kb = command.get_keybinding() if command is not None else None
            if kb is not None and kb.has_grabs():
                grabbed += 1
        _log("orca api=command_manager recheck grabbed=%d" % grabbed)
    except BaseException:
        _log_error("recheck failed")
    return False


def _orca_modifiers():
    try:
        from orca import orca_modifier_manager
        getter = getattr(orca_modifier_manager, "get_manager", None) or \
            getattr(orca_modifier_manager, "getManager", None)
        if getter is not None:
            return getter().get_orca_modifier_keys()
    except BaseException:
        _log_error("could not read orca modifier keys")
    return ["Insert", "KP_Insert"]


def _orca_version_hint():
    """رقم إصدار أوركا من داخل العملية، لو متاح."""
    try:
        import importlib.metadata as md
        for name in ("orca", "Orca"):
            try:
                return md.version(name)
            except BaseException:
                continue
    except BaseException:
        pass
    return "?"


# --------------------------------------- أوركا ٤٦-٤٩: طريقة الاختصارات القديمة
def _legacy_mask(keybindings):
    for name in ("DEFAULT_MODIFIER_MASK", "defaultModifierMask"):
        value = getattr(keybindings, name, None)
        if value is not None:
            return value
    return None


def _legacy_keycode(keybindings, keysym):
    """يرجع كود المفتاح بأي اسم متاح في الإصدار ده."""
    for name in ("get_keycodes", "getKeycode"):
        func = getattr(keybindings, name, None)
        if func is None:
            continue
        try:
            result = func(keysym)
        except BaseException:
            continue
        if isinstance(result, tuple):
            result = result[-1]
        if result:
            return result
    return 0


def _legacy_bindings():
    """يبني قائمة KeyBinding بالطريقة القديمة، أو None لو مش متاحة."""
    from orca import input_event, keybindings

    handler_cls = getattr(input_event, "InputEventHandler", None)
    binding_cls = getattr(keybindings, "KeyBinding", None)
    if handler_cls is None or binding_cls is None:
        return None

    mask = _legacy_mask(keybindings)
    ctrl = getattr(keybindings, "ORCA_CTRL_MODIFIER_MASK", None)
    shift_mask = getattr(keybindings, "SHIFT_MODIFIER_MASK", 2)
    if mask is None or ctrl is None:
        return None

    cfg = _cfg()
    out = []
    for key, with_shift, func, description in (
        (cfg["full_key"], cfg["full_shift"], full_screen_command, "تصوير الشاشة كلها وحفظها"),
        (cfg["select_key"], cfg["select_shift"], selection_command, "فتح وضع تحديد اللقطة"),
    ):
        mods = ctrl | (shift_mask if with_shift else 0)
        handler = handler_cls(func, description)
        try:
            handler._shot_wizard = True
        except BaseException:
            pass
        binding = binding_cls(key, mask, mods, handler, 1)
        code = _legacy_keycode(keybindings, key)
        if code:
            binding.keycode = code
        out.append(binding)
    return out


def _bindings_container(result):
    for name in ("key_bindings", "keyBindings"):
        value = getattr(result, name, None)
        if value is not None:
            return value
    return None


def _patch_legacy():
    """تعديل getKeyBindings / get_key_bindings (أوركا ٤٦-٤٩)."""
    from orca import script as orca_script

    bindings = _legacy_bindings()
    if not bindings:
        return False

    script_cls = orca_script.Script
    attr = None
    for name in ("getKeyBindings", "get_key_bindings"):
        if hasattr(script_cls, name):
            attr = name
            break
    if attr is None:
        return False
    if getattr(script_cls, "_shot_wizard_patched", False):
        return True

    original = getattr(script_cls, attr)

    def wrapper(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            container = _bindings_container(result)
            if container is None:
                return result
            for binding in container:
                if getattr(getattr(binding, "handler", None), "_shot_wizard", False):
                    return result
            adder = getattr(result, "add", None)
            for binding in bindings:
                if adder is not None:
                    adder(binding)
                else:
                    container.append(binding)
        except BaseException:
            _log_error("legacy: adding bindings inside %s failed" % attr)
        return result

    setattr(script_cls, attr, wrapper)
    script_cls._shot_wizard_patched = True

    grabbed = _regrab_legacy()
    _log("orca api=legacy(%s) version=%s grabbed=%s"
         % (attr, _orca_version_hint(), grabbed))
    return True


def _regrab_legacy():
    """يخلي أوركا تعيد تركيب الاختصارات."""
    try:
        from orca import script_manager

        getter = getattr(script_manager, "getManager", None) or \
            getattr(script_manager, "get_manager", None)
        if getter is None:
            return False
        manager = getter()
        active = None
        for name in ("getActiveScript", "get_active_script"):
            func = getattr(manager, name, None)
            if func is not None:
                active = func()
                break
        if active is None:
            return False
        for name in ("removeKeyGrabs", "remove_key_grabs"):
            func = getattr(active, name, None)
            if func is not None:
                func()
                break
        for name in ("addKeyGrabs", "add_key_grabs"):
            func = getattr(active, name, None)
            if func is not None:
                func()
                return True
        # أوركا ٤٧-٤٩: الاختصارات بتتركب من الـ container نفسه
        for name in ("get_key_bindings", "getKeyBindings"):
            func = getattr(active, name, None)
            if func is None:
                continue
            container = func()
            for grab_name in ("add_key_grabs", "addKeyGrabs"):
                grab = getattr(container, grab_name, None)
                if grab is not None:
                    grab("screenshot wizard")
                    return True
    except BaseException:
        _log_error("legacy: re-grabbing keys failed")
    return False


# ------------------------------------------------------------- التركيب
def _patch():
    """يختار الطريقة المناسبة لأوركا اللي شغالة دلوقتي."""
    global _api
    try:
        import orca  # noqa: F401
    except BaseException:
        _log("install: orca module not importable")
        return False
    try:
        from orca import command_manager  # noqa: F401
        has_new = True
    except BaseException:
        has_new = False

    if has_new:
        try:
            if _patch_command_manager():
                _api = "command_manager"
                return True
            _log("command_manager path registered nothing")
        except BaseException:
            _log_error("command_manager path failed")

    try:
        if _patch_legacy():
            _api = "legacy"
            return True
        _log("legacy path registered nothing")
    except BaseException:
        _log_error("legacy path failed")

    _log("install: no supported orca key binding API found; addon inactive")
    return False


def _idle_patch():
    """ينفذ التوصيل مرة واحدة. لازم يرجع False وإلا GLib هيكرره."""
    try:
        _patch()
    except BaseException:
        _log_error("idle patch crashed")
    return False


def install():
    """تتنادى من orca-customizations.py. مابترميش استثناء أبدًا."""
    global _installed
    try:
        if _installed:
            return
        _installed = True
        _log("install: addon %s starting (python %s)" % (ADDON_VERSION, sys.version.split()[0]))
        try:
            from gi.repository import GLib
            GLib.idle_add(_idle_patch)
        except BaseException:
            _log_error("install: GLib unavailable, patching immediately")
            _idle_patch()
    except BaseException:
        _log_error("install: unexpected failure")


def uninstall():
    """لو احتجنا نلغي التعديلات من غير ريستارت (مش مستخدمة حاليًا)."""
    return True
