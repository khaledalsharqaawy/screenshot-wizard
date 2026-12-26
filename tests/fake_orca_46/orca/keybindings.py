"""محاكاة orca.keybindings في أوركا ٤٦."""

NON_LOCKING_MODIFIER_MASK = 0xFF
defaultModifierMask = NON_LOCKING_MODIFIER_MASK
ORCA_CTRL_MODIFIER_MASK = 1 << 8 | 1 << 2
SHIFT_MODIFIER_MASK = 1 << 1


class KeyBinding:
    def __init__(self, keysymstring, modifier_mask, modifiers, handler,
                 click_count=1, enabled=True):
        self.keysymstring = keysymstring
        self.modifier_mask = modifier_mask
        self.modifiers = modifiers
        self.handler = handler
        self.click_count = click_count
        self.keycode = None
        self._enabled = enabled
        self._grab_ids = []

    def has_grabs(self):
        return bool(self._grab_ids)


class KeyBindings:
    def __init__(self):
        self.keyBindings = []

    def add(self, binding):
        self.keyBindings.append(binding)

    def remove(self, binding, include_grabs=False):
        if binding in self.keyBindings:
            self.keyBindings.remove(binding)


def getKeycode(keysym):
    return 25 if keysym.lower() == "p" else 0
