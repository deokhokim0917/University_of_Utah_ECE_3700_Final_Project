"""Run from the project root: python -m game2.main."""
from common.app import run
from .renderer import Renderer

if __name__ == '__main__':
    run(Renderer, 'Utah Pocket Fighter')
