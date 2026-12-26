"""محاكاة orca.keybindings في أوركا ٥٠."""

MODIFIER_ORCA = 8
NO_MODIFIER_MASK = 0
CTRL_MODIFIER_MASK = 1 << 2
ORCA_MODIFIER_MASK = 1 << MODIFIER_ORCA
ORCA_CTRL_MODIFIER_MASK = 1 << MODIFIER_ORCA | 1 << 2
SHIFT_MODIFIER_MASK = 1 << 1
DEFAULT_MODIFIER_MASK = 0xFF


class KeyBinding:
    """التوقيع الجديد: (keysymstring, modifiers, click_count=1)."""

    def __init__(self, keysymstring, modifiers, click_count=1):
        self.keysymstring = keysymstring
        self.modifiers = modifiers
        self.click_count = click_count
        self.keycode = 0
        self.keyval = 0
        self._grab_ids = []

    def has_grabs(self):
        return bool(self._grab_ids)

    def get_grab_ids(self):
        return list(self._grab_ids)

    def add_grabs(self, orca_modifiers=None):
        self._grab_ids = [1234]

    def remove_grabs(self):
        self._grab_ids = []


def get_keycodes(keysym):
    return (ord(keysym[0]) if keysym else 0, 25)
