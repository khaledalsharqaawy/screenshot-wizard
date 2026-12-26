"""محاكاة orca.script_manager في أوركا ٤٦."""

from . import script as script_module


class Manager:
    def __init__(self):
        self.active = script_module.Script()

    def getActiveScript(self):
        return self.active


_manager = Manager()


def getManager():
    return _manager
