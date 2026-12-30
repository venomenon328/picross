"""PyInstaller entry: failed application/Tk imports need a native error."""
import sys
from tools.production_workspace.start_trace import traced


def run(trace):
    from tools.production_workspace import instance
    instance.observer = trace
    if sys.argv[1:] == ["--catalog-svg-self-test"]:
        from tools.puzzle_production.catalog_profiles import svg_self_test
        svg_self_test()
        return 0
    from tools.puzzle_production.github_rest import load_workspace_token
    load_workspace_token()
    from tools.production_workspace.desktop import main
    return main()


if __name__ == '__main__':
    try:
        code = traced('app', run)
    except Exception:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, 'Programmpaket unvollständig. Bitte den gesamten App-Ordner erneut entpacken.',
                                        'Picross · Start nicht möglich', 0x10)
        code = 2
    raise SystemExit(code)
