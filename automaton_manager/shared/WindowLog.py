"""The mark for the INFO lines the desktop window's log box shows even when it is set to warnings: what the
user did, the local server and the manager link coming and going, and a run's progress. Everything else at INFO
(the server's requests, the calendar, pushes) shows only when the box is set to Info.

    log.info("Run finished.", extra=SHOWN_IN_WINDOW)
"""

SHOWN_IN_WINDOW = {"shownInWindow": True}
