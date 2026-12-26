#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بوابة سطح المكتب المزيفة للاختبار.

بتملك org.freedesktop.portal.Desktop وبتنفذ Screenshot، وترد على
Request::Response زي البوابة الحقيقية بالظبط (نفس شكل الأسماء والرد).

متغيرات البيئة:
  FAKE_PORTAL_MODE = ok | cancel | error | slow
  FAKE_PORTAL_IMAGE = مسار صورة PNG تترد
"""

import os
import sys
import time

import gi

from gi.repository import Gio, GLib

XML = """
<node>
  <interface name="org.freedesktop.portal.Screenshot">
    <method name="Screenshot">
      <arg type="s" name="parent_window" direction="in"/>
      <arg type="a{sv}" name="options" direction="in"/>
      <arg type="o" name="handle" direction="out"/>
    </method>
    <property name="version" type="u" access="read"/>
  </interface>
  <interface name="org.freedesktop.portal.Request">
    <method name="Close"/>
    <signal name="Response">
      <arg type="u" name="response"/>
      <arg type="a{sv}" name="results"/>
    </signal>
  </interface>
</node>
"""

MODE = os.environ.get("FAKE_PORTAL_MODE", "ok")
IMAGE = os.environ.get("FAKE_PORTAL_IMAGE", "")
NODE = Gio.DBusNodeInfo.new_for_xml(XML)
SCREENSHOT_IFACE = NODE.lookup_interface("org.freedesktop.portal.Screenshot")
REQUEST_IFACE = NODE.lookup_interface("org.freedesktop.portal.Request")


def emit_response(conn, handle):
    code = {"ok": 0, "slow": 0, "cancel": 1, "error": 2}.get(MODE, 0)
    results = {}
    if code == 0:
        uri = Gio.File.new_for_path(IMAGE).get_uri() if IMAGE else ""
        results["uri"] = GLib.Variant("s", uri)
    conn.emit_signal(None, handle, "org.freedesktop.portal.Request", "Response",
                     GLib.Variant("(ua{sv})", (code, results)))
    print("responded code=%d" % code, flush=True)
    return False


def on_request_call(conn, sender, path, iface, method, params, invocation):
    if method == "Close":
        invocation.return_value(None)
        return
    invocation.return_value(None)


def on_screenshot(conn, sender, path, iface, method, params, invocation):
    args = params.unpack()
    options = args[1] or {}
    token = options.get("handle_token") or "t%d" % int(time.time() * 1000)
    sender_id = (sender or "").lstrip(":").replace(".", "_")
    handle = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender_id, token)
    print("screenshot requested token=%s handle=%s" % (token, handle), flush=True)
    try:
        conn.register_object(handle, REQUEST_IFACE, on_request_call, None, None)
    except Exception as e:
        print("register request failed: %r" % (e,), flush=True)
    invocation.return_value(GLib.Variant("(o)", (handle,)))
    delay = 1200 if MODE == "slow" else 150
    GLib.timeout_add(delay, emit_response, conn, handle)


def get_property(conn, sender, path, iface, prop):
    if prop == "version":
        return GLib.Variant("u", 2)
    return None


def on_bus_acquired(conn, name):
    conn.register_object("/org/freedesktop/portal/desktop", SCREENSHOT_IFACE,
                         on_screenshot, get_property, None)
    print("fake portal ready as %s" % name, flush=True)


def main():
    Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.portal.Desktop",
                     Gio.BusNameOwnerFlags.NONE, on_bus_acquired, None, None)
    GLib.MainLoop().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
