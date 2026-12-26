#!/usr/bin/env bash
# مصور الشاشة لأوركا — المثبّت
#
# الاستخدام:
#   bash install.sh              تركيب (أو إعادة تركيب آمنة)
#   bash install.sh remove       شيل الإضافة
#   bash install.sh restore      رجّع ملف تخصيص أوركا زي ما كان قبل التركيب
#   bash install.sh status       الحالة
#   bash install.sh doctor       فحص كامل بتقرير عربي
#   bash install.sh debug        تشخيص تفصيلي + آخر الأخطاء
#   bash install.sh settings     فتح الإعدادات
#
# قاعدة الأمان: ملف تخصيص أوركا بيتعمله نسخة احتياطية قبل أي تعديل،
# وبيتفحص بعد التعديل، ولو فيه أي غلط بترجع النسخة القديمة فورًا.

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
ADDON="$DATA/screenshot-wizard"
ORCA_DIR="$DATA/orca"
CUST="$ORCA_DIR/orca-customizations.py"
PRISTINE="$CUST.swz-before-install"
BIN="$HOME/.local/bin"
BEGIN="# >>> screenshot-wizard >>>"
END="# <<< screenshot-wizard <<<"
ACTION="${1:-install}"

if [ -x /usr/bin/python3 ]; then
    PY=/usr/bin/python3
else
    PY="$(command -v python3 || true)"
fi

say() { printf '%s\n' "$1"; }

die() {
    say "خطأ: $1"
    exit 1
}

need_python() {
    [ -n "${PY:-}" ] || die "مفيش بايثون ٣ على الجهاز. نصّب python3 الأول."
}

# نسخة احتياطية من ملف التخصيص. بترجع مسار النسخة أو فاضي.
backup_customizations() {
    [ -f "$CUST" ] || return 0
    mkdir -p "$ORCA_DIR" 2>/dev/null || true
    STAMP="$(date +%Y%m%d-%H%M%S)"
    BACKUP="$CUST.bak.$STAMP"
    if cp -p "$CUST" "$BACKUP" 2>/dev/null; then
        say "نسخة احتياطية من ملف التخصيص: $BACKUP"
    else
        say "تنبيه: مقدرتش أعمل نسخة احتياطية في $ORCA_DIR"
        return 1
    fi
    if [ ! -f "$PRISTINE" ]; then
        cp -p "$CUST" "$PRISTINE" 2>/dev/null || true
    fi
    return 0
}

# شيل بلوك الإضافة من ملف التخصيص، مع الحفاظ على صلاحيات الملف.
strip_block() {
    [ -f "$CUST" ] || return 0
    TMP="$CUST.swz-tmp"
    awk -v b="$BEGIN" -v e="$END" '
        $0 == b { skip = 1; next }
        $0 == e { skip = 0; next }
        skip != 1 { print }
    ' "$CUST" > "$TMP" || { rm -f "$TMP"; return 1; }
    cat "$TMP" > "$CUST" || { rm -f "$TMP"; return 1; }
    rm -f "$TMP"
    return 0
}

block_count() {
    [ -f "$CUST" ] || { echo 0; return; }
    grep -c -F "$BEGIN" "$CUST" 2>/dev/null || true
}

validate_python_file() {
    [ -n "${PY:-}" ] || return 1
    [ -f "$1" ] || return 1
    "$PY" -c 'import sys; compile(open(sys.argv[1], "rb").read(), sys.argv[1], "exec")' "$1" 2>/dev/null
}

validate_addon_import() {
    [ -n "${PY:-}" ] || return 1
    "$PY" -c 'import sys; sys.path.insert(0, sys.argv[1]); import shot_wizard_orca' "$ADDON" 2>/dev/null
}

append_block() {
    TMP="$CUST.swz-block"
    ESC_DIR="$(printf '%s' "$ADDON" | sed 's/\\/\\\\/g; s/"/\\"/g')"
    {
        printf '\n%s\n' "$BEGIN"
        printf '# Managed by screenshot-wizard install.sh. Keep the markers intact.\n'
        printf 'try:\n'
        printf '    import sys as _sw_sys\n'
        printf '    _sw_dir = "%s"\n' "$ESC_DIR"
        printf '    if _sw_dir not in _sw_sys.path:\n'
        printf '        _sw_sys.path.insert(0, _sw_dir)\n'
        printf '    import shot_wizard_orca as _sw_orca\n'
        printf '    _sw_orca.install()\n'
        printf 'except BaseException as _sw_err:\n'
        printf '    try:\n'
        printf '        import os as _sw_os, time as _sw_time\n'
        printf '        _sw_log = _sw_os.path.join(\n'
        printf '            _sw_os.environ.get("XDG_CACHE_HOME")\n'
        printf '            or _sw_os.path.expanduser("~/.cache"),\n'
        printf '            "screenshot-wizard", "log.txt")\n'
        printf '        _sw_os.makedirs(_sw_os.path.dirname(_sw_log), exist_ok=True)\n'
        printf '        with open(_sw_log, "a", encoding="utf8") as _sw_f:\n'
        printf '            _sw_f.write("%%s customization block failed: %%r\\n" %% (\n'
        printf '                _sw_time.strftime("%%Y-%%m-%%d %%H:%%M:%%S"), _sw_err))\n'
        printf '    except BaseException:\n'
        printf '        pass\n'
        printf '%s\n' "$END"
    } > "$TMP" || { rm -f "$TMP"; return 1; }
    cat "$TMP" >> "$CUST" || { rm -f "$TMP"; return 1; }
    rm -f "$TMP"
    return 0
}

write_wrappers() {
    mkdir -p "$BIN" 2>/dev/null || true
    cat > "$BIN/screenshot-wizard" <<EOF
#!/usr/bin/env bash
exec bash "$ADDON/install.sh" "\$@"
EOF
    chmod +x "$BIN/screenshot-wizard" 2>/dev/null || true
    cat > "$BIN/screenshot-wizard-settings" <<EOF
#!/usr/bin/env bash
exec "${PY:-python3}" "$ADDON/shot_wizard_settings.py"
EOF
    chmod +x "$BIN/screenshot-wizard-settings" 2>/dev/null || true
}

copy_files() {
    if [ "$HERE" != "$ADDON" ]; then
        cp "$HERE"/shot_wizard_*.py "$HERE"/doctor.py "$HERE"/install.sh "$ADDON"/ 2>/dev/null || return 1
    fi
    return 0
}

restart_hint() {
    if command -v systemctl >/dev/null 2>&1 && \
       systemctl --user is-active --quiet orca 2>/dev/null; then
        say "أعد تشغيل أوركا بالأمر:  systemctl --user restart orca"
        say "ولو مش شغال كخدمة:  orca --replace"
    else
        say "أعد تشغيل أوركا بالأمر:  orca --replace"
    fi
}

case "$ACTION" in
install)
    need_python
    say "الخطوة ١ من ٦: تجهيز المجلدات..."
    mkdir -p "$ADDON" "$BIN" "$ORCA_DIR" || die "مقدرتش أعمل المجلدات"

    say "الخطوة ٢ من ٦: نسخ الملفات..."
    copy_files || die "نسخ الملفات فشل"
    chmod +x "$ADDON/install.sh" 2>/dev/null || true

    say "الخطوة ٣ من ٦: فحص جي تي كي..."
    if "$PY" -c 'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); from gi.repository import Gtk, Gdk' 2>/dev/null; then
        say "جي تي كي ٣ موجودة."
    else
        say "تنبيه: جي تي كي ٣ مش موجودة. نصّبها بالأمر:"
        say "  sudo apt install python3-gi gir1.2-gtk-3.0"
    fi

    say "الخطوة ٤ من ٦: فحص ملفات الإضافة قبل أي لمسة لأوركا..."
    if ! validate_addon_import; then
        die "ملفات الإضافة مش قابلة للتحميل، فمش هلمس ملف تخصيص أوركا خالص"
    fi
    say "ملفات الإضافة سليمة."

    say "الخطوة ٥ من ٦: نسخة احتياطية وتوصيل أوركا..."
    [ -f "$CUST" ] || : > "$CUST"
    backup_customizations || die "النسخة الاحتياطية فشلت، فمش هلمس الملف"

    strip_block || die "مقدرتش أنضّف البلوك القديم"
    append_block || die "مقدرتش أكتب البلوك الجديد"

    COUNT="$(block_count)"
    if [ "${COUNT:-0}" != "1" ]; then
        say "التوصيل اتكرر أو مش مكتوب صح (العدد: ${COUNT:-0}). برجع النسخة القديمة."
        [ -n "${BACKUP:-}" ] && cp -p "$BACKUP" "$CUST"
        die "التركيب اتلغى"
    fi
    if ! validate_python_file "$CUST"; then
        say "ملف تخصيص أوركا بقى فيه غلط بعد التعديل. برجع النسخة القديمة."
        [ -n "${BACKUP:-}" ] && cp -p "$BACKUP" "$CUST"
        die "التركيب اتلغى، وأوركا زي ما كانت"
    fi
    if ! validate_addon_import; then
        say "ملفات الإضافة مش قابلة للتحميل. برجع النسخة القديمة."
        [ -n "${BACKUP:-}" ] && cp -p "$BACKUP" "$CUST"
        die "التركيب اتلغى، وأوركا زي ما كانت"
    fi
    say "ملف التخصيص سليم بعد التعديل."

    say "الخطوة ٦ من ٦: أوامر الاختصار والفحص..."
    write_wrappers
    say ""
    say "خلصنا."
    restart_hint
    say ""
    say "بعد الريستارت:"
    say "  إنسرت + كنترول + P        تصوير الشاشة كلها فورًا"
    say "  إنسرت + كنترول + شيفت + P  وضع تحديد اللقطة"
    say ""
    say "أوامر مهمة:"
    say "  screenshot-wizard doctor     فحص بتقرير عربي"
    say "  screenshot-wizard remove     شيل الإضافة"
    say "  screenshot-wizard restore    رجّع ملف التخصيص زي ما كان"
    ;;

remove)
    say "شيل الإضافة..."
    if [ -f "$CUST" ]; then
        backup_customizations >/dev/null 2>&1 || true
        strip_block || die "مقدرتش أشيل البلوك من ملف التخصيص"
        if ! validate_python_file "$CUST"; then
            [ -n "${BACKUP:-}" ] && cp -p "$BACKUP" "$CUST"
            die "ملف التخصيص فيه غلط بعد الحذف، رجعت النسخة الاحتياطية"
        fi
        say "اتشال من ملف تخصيص أوركا."
    else
        say "ملف تخصيص أوركا مش موجود أصلًا."
    fi
    rm -rf "$ADDON" 2>/dev/null || true
    rm -f "$BIN/screenshot-wizard" "$BIN/screenshot-wizard-settings" 2>/dev/null || true
    say "اتشالت الملفات."
    say "الصور اللي في مجلد Pictures/Screenshots متمسحتش."
    say "إعداداتك في ~/.config/screenshot-wizard لسه موجودة."
    restart_hint
    ;;

restore)
    if [ ! -f "$PRISTINE" ]; then
        die "مفيش نسخة أصلية محفوظة ($PRISTINE). مش هلمس حاجة."
    fi
    backup_customizations >/dev/null 2>&1 || true
    cp -p "$PRISTINE" "$CUST" || die "النسخ فشل"
    if validate_python_file "$CUST"; then
        say "ملف التخصيص رجع زي ما كان قبل التركيب."
    else
        say "النسخة الأصلية نفسها فيها غلط (يمكن ملفك الأصلي كان بايظ)."
    fi
    say "لو عايز تشيل الإضافة خالص: bash install.sh remove"
    restart_hint
    ;;

status)
    if [ -d "$ADDON" ]; then say "الملفات: موجودة في $ADDON"; else say "الملفات: مش موجودة"; fi
    if [ -f "$CUST" ] && [ "$(block_count)" = "1" ]; then
        say "التوصيل بأوركا: موجود"
    else
        say "التوصيل بأوركا: مش موجود"
    fi
    if [ -f "$CUST" ]; then
        if validate_python_file "$CUST"; then say "ملف التخصيص: سليم"; else say "ملف التخصيص: فيه غلط"; fi
    fi
    if [ -f "$PRISTINE" ]; then say "نسخة أصلية محفوظة: $PRISTINE"; fi
    ;;

doctor)
    if [ -f "$ADDON/doctor.py" ]; then
        "$PY" "$ADDON/doctor.py"
    else
        "$PY" "$HERE/doctor.py"
    fi
    ;;

debug)
    if [ -f "$ADDON/shot_wizard_debug.py" ]; then
        "$PY" "$ADDON/shot_wizard_debug.py"
    else
        "$PY" "$HERE/shot_wizard_debug.py"
    fi
    ;;

settings)
    if [ -f "$ADDON/shot_wizard_settings.py" ]; then
        "$PY" "$ADDON/shot_wizard_settings.py"
    else
        "$PY" "$HERE/shot_wizard_settings.py"
    fi
    ;;

help|-h|--help)
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    ;;

*)
    say "أمر مش معروف: $ACTION"
    say "المتاح: install و remove و restore و status و doctor و debug و settings"
    exit 2
    ;;
esac
