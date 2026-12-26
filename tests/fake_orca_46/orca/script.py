"""محاكاة orca.script في أوركا ٤٦."""

from . import keybindings


class Script:
    def __init__(self):
        self.grabs = 0

    def getKeyBindings(self, enabledOnly=True):
        return keybindings.KeyBindings()

    def removeKeyGrabs(self):
        self.grabs = 0

    def addKeyGrabs(self):
        self.grabs += 1
        return True
