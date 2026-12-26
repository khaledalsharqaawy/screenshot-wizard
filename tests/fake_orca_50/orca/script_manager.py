"""محاكاة orca.script_manager (أسماء بايثون الجديدة)."""


class Manager:
    def get_active_script(self):
        return None


_manager = Manager()


def get_manager():
    return _manager
