class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


class RateLimit(Exception):
    pass


class ProviderUnavailable(Exception):
    pass


class SubscriptionRequired(Exception):
    pass
