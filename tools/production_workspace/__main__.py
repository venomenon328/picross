"""Developer fallback with the shared desktop instance/port/stop contract."""
from .start_trace import traced


def main(argv=None):
    return traced('cli', lambda trace: launch(trace, argv))


def launch(trace, argv):
    from . import instance
    previous, instance.observer = instance.observer, trace
    try:
        from .desktop import main as desktop_main
        return desktop_main(argv, console=True)
    finally:
        instance.observer = previous


if __name__ == '__main__':
    raise SystemExit(main())
