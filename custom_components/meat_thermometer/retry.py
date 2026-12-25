"""Bound reconnection delays independently for each base."""


class Retry:
    """Wait 5, 10, then at most 15 seconds between failed sessions."""

    def __init__(self):
        self.online()

    def online(self):
        self.delay = 0

    def failed(self):
        self.delay = min(self.delay + 5, 15)
        return self.delay
