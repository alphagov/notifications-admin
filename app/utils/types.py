from uuid import UUID


def UUID_(*args, **kwargs) -> UUID:
    """
    A substitute for the UUID constructor that will pass through a value that is already a UUID.
    Upstream refuses to implement this: https://github.com/python/cpython/issues/76293
    """
    if len(args) == 1 and isinstance(args[0], UUID) and not kwargs:
        return args[0]

    return UUID(*args, **kwargs)
