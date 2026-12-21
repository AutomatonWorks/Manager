"""A run the manager starts plays its games muted (the user's rule, 2026-12-07): the PC stays quiet, and the player's
sound button unmutes the game to hear it on the viewer's device (agent.GameMute). A game has no mixer entry until it
plays a sound, so the run's games are looked for every CHECK_SECONDS until the run ends, and each game process is
muted once: unmuted from the player afterwards, it stays unmuted for the rest of the run."""

from __future__ import annotations

import logging
import threading
from types import SimpleNamespace

from automaton_manager.agent.automatons.LocalAutomatons import LocalAutomatons
from automaton_manager.agent.games import GamePresence
from automaton_manager.agent.runs.RunSteps import RunStep

CHECK_SECONDS = 1.0

log = logging.getLogger("automaton_manager.run")


def RunGameImages(automatons: LocalAutomatons, steps: list[RunStep]) -> list[str]:
    """The exe names of the games the run's steps play, each once."""
    images: list[str] = []
    for step in steps:
        automaton = automatons.Lookup(step.automaton)
        image = GamePresence.GameImage(automaton) if (automaton is not None) else ""
        if image and (image not in images):
            images.append(image)
    return images


class RunMute:
    def __init__(self, platform: SimpleNamespace, images: list[str], done: threading.Event,
                 interval: float = CHECK_SECONDS) -> None:
        """Watches until `done` is set (the run is over)."""
        self._platform = platform
        self._images = images
        self._done = done
        self._interval = interval
        self.muted: set[int] = set()

    def Start(self) -> None:
        if self._images:
            threading.Thread(target=self._Watch, name="run-mute", daemon=True).start()

    def Check(self) -> None:
        """Mutes every game process of the run not muted yet; one with no mixer entry is tried again next time."""
        for image in self._images:
            fresh = self._platform.PidsByName(image) - self.muted
            if fresh and (self._platform.SetGameMuted(fresh, True) is not None):
                self.muted |= fresh
                log.info("%s muted for the run.", image)

    def _Watch(self) -> None:
        while not self._done.wait(self._interval):
            try:
                self.Check()
            # the mixer can fail (no output device, the game exiting mid-read): the next check tries again
            except OSError as error:
                log.debug("could not mute the run's game: %s", error)
