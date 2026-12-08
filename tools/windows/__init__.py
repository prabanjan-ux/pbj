from importlib import import_module

__all__ = [
    "applications",
    "processes",
    "windows",
    "keyboard",
    "mouse",
    "clipboard",
    "screenshots"
]


def __getattr__(name):
    if name not in __all__:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    module = import_module(f".{name}", __name__)
    globals()[name] = module
    return module