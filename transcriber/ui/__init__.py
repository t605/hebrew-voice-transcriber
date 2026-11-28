"""The desktop window (PySide6). Importing this package does not import Qt; main() does."""


def main() -> None:
    from .window import run
    run()
