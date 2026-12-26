"""محاكاة orca.command_manager في أوركا ٥٠."""

from . import keybindings

CALLS = []


class KeyboardCommand:
    def __init__(self, name, function, group_label, description="",
                 key=None, modifiers=0, click_count=1):
        self.name = name
        self.function = function
        self.group_label = group_label
        self.description = description
        self._kb = None
        if key:
            self._kb = keybindings.KeyBinding(key, modifiers, click_count)
        self._enabled = True
        self._suspended = False

    def get_name(self):
        return self.name

    def get_keybinding(self):
        return self._kb

    def set_keybinding(self, kb):
        self._kb = kb

    def is_active(self):
        return self._enabled and not self._suspended and self._kb is not None

    def execute(self, script=None, event=None):
        return self.function(script, event)


class CommandManager:
    def __init__(self):
        self._commands = {}

    def register_command(self, name, function, description="", key="",
                         modifiers=0, click_count=1, group_label=""):
        CALLS.append(("register", name, key, modifiers))
        command = KeyboardCommand(name, function, group_label, description,
                                  key, modifiers, click_count)
        self._commands[name] = command
        return command

    def get_command(self, name):
        return self._commands.get(name)

    def activate_commands(self, reason=""):
        CALLS.append(("activate", reason))
        for command in self._commands.values():
            kb = command.get_keybinding()
            if kb is not None and not kb.has_grabs():
                kb.add_grabs([])

    def get_keyboard_commands(self):
        return dict(self._commands)


_manager = CommandManager()


def get_manager():
    return _manager
