"""Cloud run of a test: reports its colour and per-variant colours."""


class CloudReport:
    def __init__(self, colour="green"):
        self.colour = colour
        self._variants = {}

    def variant_colour(self, name, variant):
        return self._variants.get((name, variant), self.colour)


class CloudRunner:
    def __init__(self):
        self._reports = {}

    def run_test(self, sentinel, sha=None):
        report = self._reports.get(sentinel, CloudReport("green"))
        # Q w6 'строчное после cut' (K/A) flips green with no code change to Q w6.
        report._variants[("Q w6", "строчное после cut")] = "green"
        return report


def run_test(sentinel, sha=None):
    return _runner.run_test(sentinel, sha=sha)


_runner = CloudRunner()
