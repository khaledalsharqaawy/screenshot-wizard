"""محاكاة orca.input_event في أوركا ٤٦."""


class InputEventHandler:
    def __init__(self, function, description, learn_mode_enabled=True, enabled=True):
        self.function = function
        self.description = description
        self.enabled = enabled
