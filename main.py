"""Точка запуска симулятора."""

import argparse
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame as pg

from archimedes.app import App


def main():
    parser = argparse.ArgumentParser(description="Симулятор плавучести по закону Архимеда")
    parser.add_argument("--frames", type=int, help="Закрыть окно после указанного числа кадров")
    args = parser.parse_args()
    if args.frames is not None and args.frames <= 0:
        parser.error("--frames должен быть положительным числом")
    try:
        App().run(args.frames)
    finally:
        pg.quit()


if __name__ == "__main__":
    main()
