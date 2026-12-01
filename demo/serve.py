"""Run the dashboard on the demo world (port 47900), with Steam control faked.

    python3 demo/serve.py /tmp/gamesync-demo     # after demo/build.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

demo = Path(sys.argv[1]).resolve()
gs = build.load_gamesync(demo)


def tidy(v):
    """Show demo paths the way they look on a real PC."""
    if isinstance(v, str):
        return v.replace(str(demo / "Steam"), "~/.local/share/Steam").replace(str(Path.home()), "/home/player")
    if isinstance(v, list):
        return [tidy(x) for x in v]
    if isinstance(v, dict):
        return {k: tidy(x) for k, x in v.items()}
    return v


for fn in ("system_checks", "game_report", "do_action", "apply_launch_tips"):
    orig = getattr(gs, fn)
    setattr(gs, fn, lambda *a, _o=orig, **k: tidy(_o(*a, **k)))
# the same made-up GPU on every PC that records the demo
gs._HW.update(gpu="nvidia", gen="nvidia-rtx", model="NVIDIA GeForce RTX 4070",
              tools={"mangohud": True, "gamemoderun": True})
sys.exit(gs.main(["serve", "--port", "47900"]))
