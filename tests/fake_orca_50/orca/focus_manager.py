"""محاكاة orca.focus_manager (أسماء بايثون الجديدة فقط)."""


class FocusManager:
    def get_active_window(self):
        return None


_manager = FocusManager()


def get_manager():
    return _manager
