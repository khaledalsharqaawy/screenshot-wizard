"""محاكاة orca.orca_modifier_manager."""


class Manager:
    def get_orca_modifier_keys(self):
        return ["Insert", "KP_Insert"]


_manager = Manager()


def get_manager():
    return _manager
