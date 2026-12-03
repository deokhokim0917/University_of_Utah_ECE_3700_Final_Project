"""Run from the project root: python -m game1.main."""
from .app import run
from .renderer import Renderer

if __name__ == '__main__':
    run(Renderer, 'Fighter', round_timer=True)       # 99 s rounds (2026-12-03)
