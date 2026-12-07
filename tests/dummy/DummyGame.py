"""Stands in for a game in a dummy run: a small window the agent finds by its exe name (DummyGame.exe), minimizes or
closes like a real game's, and that closes on WM_CLOSE."""

from __future__ import annotations

import tkinter


def Main() -> None:
    root = tkinter.Tk()
    root.title("DummyGame")
    root.geometry("360x160")
    tkinter.Label(root, text="Dummy game running", font=("Segoe UI", 14)).pack(expand=True)
    root.mainloop()


if __name__ == "__main__":
    Main()
