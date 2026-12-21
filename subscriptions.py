"""Select webhook destinations before attempting delivery."""


class Subscriptions:
    """Map endpoint URLs to exact event names or trailing .* prefixes."""

    def __init__(self, endpoints):
        self._rules = {}
        for url, patterns in endpoints.items():
            if isinstance(patterns, str):
                raise ValueError("Expected a collection of event patterns")
            exact, prefixes = set(), []
            for pattern in patterns:
                if not isinstance(pattern, str) or not pattern:
                    raise ValueError("Expected a nonempty event pattern")
                parts = pattern.split(".")
                if any(not part or any(c.isspace() for c in part) for part in parts):
                    raise ValueError("Invalid event pattern")
                if "*" not in pattern:
                    exact.add(pattern)
                elif parts[-1] == "*" and len(parts) > 1 and pattern.count("*") == 1:
                    prefixes.append(pattern[:-1])
                else:
                    raise ValueError("Only a trailing .* wildcard is supported")
            self._rules[url] = exact, tuple(prefixes)

    def targets(self, event_type):
        """Return each subscribed endpoint once in configuration order."""
        if not isinstance(event_type, str) or "*" in event_type or any(
            c.isspace() for c in event_type
        ) or not all(event_type.split(".")):
            raise ValueError("Expected a concrete event type")
        return [
            url for url, (exact, prefixes) in self._rules.items()
            if event_type in exact or event_type.startswith(prefixes)
        ]
