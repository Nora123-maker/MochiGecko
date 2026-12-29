"""Finder entry point and read-only frozen-runtime smoke check."""
import sys


def bundle_smoke(report):
    # This check performs imports and renders all skins without creating
    # windows, reading input, prompting for permissions, or starting timers.
    # It also verifies that PyInstaller supplied the actual runtime.
    import json
    import platform
    from pathlib import Path
    import mochi.app
    from mochi.engine import Point, Pose
    from mochi.sprites import SKINS, compose_pose
    from mochi.habitat import habitat_asset

    if not getattr(sys, 'frozen', False):
        raise RuntimeError('Expected a frozen application, not source Python')
    frames = []
    for skin in SKINS:
        for state in ('idle', 'track', 'keyboard'):
            im = compose_pose(skin, Pose(Point(0, 0), state, tail=.4,
                                        look_x=.2, reach=.2), .5)
            if not im.getbbox():
                raise RuntimeError(f'Empty {skin}/{state} artwork')
            frames.append(f'{skin}/{state}')
        habitat_asset(skin)
    Path(report).write_text(json.dumps({
        'frozen': True,
        'python': platform.python_version(),
        'architecture': platform.machine(),
        'executable': sys.executable,
        'frames': frames,
    }, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--bundle-smoke-test':
        bundle_smoke(sys.argv[2])
    else:
        from mochi.app import main
        main()
