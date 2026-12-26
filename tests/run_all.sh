#!/usr/bin/env bash
# بيشغل كل الاختبارات. محتاج xvfb-run.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE/.." || exit 1
FAIL=0
run() { printf '\n### %s\n' "$1"; shift; "$@" || FAIL=$((FAIL + 1)); }

run "المنطق الأساسي" python3 tests/test_core.py
run "محاكاة أوركا ٥٠" env FAKE=50 xvfb-run -a python3 tests/test_orca_api.py
run "محاكاة أوركا ٤٦" env FAKE=46 xvfb-run -a python3 tests/test_orca_api.py
run "المستطيل والمفاتيح على X" xvfb-run -a python3 tests/test_x.py
if command -v dbus-run-session >/dev/null 2>&1; then
    run "بوابة سطح المكتب (Wayland)" dbus-run-session -- python3 tests/test_portal.py
    run "مسار Wayland كامل" dbus-run-session -- xvfb-run -a python3 tests/test_wayland_flow.py
else
    echo "### تخطي اختبارات البوابة: مفيش dbus-run-session"
fi
run "المثبّت" bash tests/test_install.sh

printf '\n'
if [ "$FAIL" -eq 0 ]; then echo "كل الاختبارات نجحت"; else echo "$FAIL مجموعة اختبارات فشلت"; fi
exit "$FAIL"
