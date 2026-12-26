#!/usr/bin/env bash
# اختبار المثبّت من غير ما يلمس أوركا الحقيقية: بيشتغل على HOME مؤقت.
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(dirname "$HERE")"
WORK="$(mktemp -d)"
export HOME="$WORK/home"
export XDG_DATA_HOME="$WORK/data"
export XDG_CONFIG_HOME="$WORK/config"
export XDG_CACHE_HOME="$WORK/cache"
mkdir -p "$HOME" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"

CUST="$XDG_DATA_HOME/orca/orca-customizations.py"
ADDON="$XDG_DATA_HOME/screenshot-wizard"
BEGIN="# >>> screenshot-wizard >>>"
FAIL=0

say() { printf '%s\n' "$1"; }
check() {
    if eval "$2"; then say "  ok: $1"; else say "  FAIL: $1"; FAIL=$((FAIL + 1)); fi
}
count_block() { grep -c -F "$BEGIN" "$CUST" 2>/dev/null || true; }
compiles() { python3 -c 'import sys; compile(open(sys.argv[1], "rb").read(), sys.argv[1], "exec")' "$CUST" 2>/dev/null; }

# نسخة من الحزمة زي ما المستخدم بيفكها
PKG="$WORK/pkg/screenshot-wizard"
mkdir -p "$PKG"
cp "$SRC"/*.py "$SRC"/install.sh "$SRC"/README-AR.txt "$PKG"/ 2>/dev/null

say "== ١) تخصيص موجود للمستخدم قبل التركيب"
mkdir -p "$XDG_DATA_HOME/orca"
cat > "$CUST" <<'EOF'
# تخصيصاتي الخاصة
my_own_setting = 1
EOF
cp "$CUST" "$WORK/user-original.py"

bash "$PKG/install.sh" install > "$WORK/install.log" 2>&1
check "التركيب نجح" "[ -f '$ADDON/shot_wizard_orca.py' ]"
check "البلوك مكتوب مرة واحدة" "[ \"\$(count_block)\" = '1' ]"
check "ملف التخصيص سليم" "compiles"
check "تخصيص المستخدم لسه موجود" "grep -q 'تخصيصاتي الخاصة' '$CUST'"
check "فيه نسخة احتياطية" "ls '$CUST'.bak.* >/dev/null 2>&1"
check "فيه نسخة أصلية محفوظة" "[ -f '$CUST.swz-before-install' ]"
check "أمر الإعدادات اتعمل" "[ -x '$HOME/.local/bin/screenshot-wizard-settings' ]"
check "أمر screenshot-wizard اتعمل" "[ -x '$HOME/.local/bin/screenshot-wizard' ]"

say "== ٢) تركيب تاني مايكررش البلوك"
bash "$PKG/install.sh" install > "$WORK/install2.log" 2>&1
check "البلوك لسه مرة واحدة" "[ \"\$(count_block)\" = '1' ]"
check "ملف التخصيص سليم" "compiles"

say "== ٣) الحالة"
bash "$PKG/install.sh" status > "$WORK/status.log" 2>&1
check "الحالة بتقول متوصلة" "grep -q 'التوصيل بأوركا: موجود' '$WORK/status.log'"

say "== ٤) فشل التحقق بيرجع النسخة القديمة"
cp "$CUST" "$WORK/before-break.py"
BROKEN="$WORK/broken/screenshot-wizard"
mkdir -p "$BROKEN"
cp "$PKG"/*.py "$PKG"/install.sh "$BROKEN"/ 2>/dev/null
printf '\ndef broken(  # syntax error on purpose\n' >> "$BROKEN/shot_wizard_orca.py"
bash "$BROKEN/install.sh" install > "$WORK/install3.log" 2>&1
RC=$?
check "التركيب رجع كود فشل" "[ $RC -ne 0 ]"
check "النسخة القديمة رجعت زي ما هي" "diff -q '$WORK/before-break.py' '$CUST' >/dev/null"
check "أوركا لسه سليمة" "compiles"

say "== ٥) الفحص doctor"
python3 "$ADDON/doctor.py" > "$WORK/doctor.log" 2>&1
check "doctor طبع تقرير" "grep -q 'فحص مصور الشاشة' '$WORK/doctor.log'"

say "== ٦) الإزالة"
bash "$PKG/install.sh" remove > "$WORK/remove.log" 2>&1
check "البلوك اتشال" "[ \"\$(count_block)\" = '0' ]"
check "ملف التخصيص سليم" "compiles"
check "تخصيص المستخدم لسه موجود" "grep -q 'تخصيصاتي الخاصة' '$CUST'"
check "مجلد الإضافة اتشال" "[ ! -d '$ADDON' ]"
check "أمر الإعدادات اتشال" "[ ! -e '$HOME/.local/bin/screenshot-wizard-settings' ]"

say "== ٧) الرجوع للنسخة الأصلية"
bash "$PKG/install.sh" install > "$WORK/install4.log" 2>&1
bash "$PKG/install.sh" restore > "$WORK/restore.log" 2>&1
check "الملف رجع للأصل" "diff -q '$WORK/user-original.py' '$CUST' >/dev/null"

say "== ٨) الإضافة البايظة ما توقفش أوركا"
bash "$PKG/install.sh" install > "$WORK/install5.log" 2>&1
printf '\ndef broken(  # syntax error on purpose\n' >> "$ADDON/shot_wizard_orca.py"
python3 - "$CUST" "$HERE/fake_orca_50" > "$WORK/custom_load.log" 2>&1 <<'PYEOF'
import importlib.util, sys
sys.path.insert(0, sys.argv[2])
spec = importlib.util.spec_from_file_location("orca-customizations", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)  # لازم يعدي من غير استثناء
print("customization load survived a broken addon")
PYEOF
check "ملف التخصيص مابيرميش استثناء رغم الإضافة البايظة" "grep -q 'survived' '$WORK/custom_load.log'"
check "الفشل اتكتب في السجل" "grep -q 'customization block failed' '$XDG_CACHE_HOME/screenshot-wizard/log.txt'"

say ""
if [ "$FAIL" -eq 0 ]; then
    say "كل اختبارات المثبّت نجحت"
    rm -rf "$WORK"
    exit 0
fi
say "$FAIL اختبار فشل. الملفات في $WORK"
exit 1
