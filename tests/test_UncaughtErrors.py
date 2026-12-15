"""What the asyncio error handler logs: real failures as errors, a socket the other side already reset only in the
debug log."""

from __future__ import annotations

import asyncio
import logging

from automaton_manager.shared import UncaughtErrors

RESET_MESSAGE = "Exception in callback _ProactorBasePipeTransport._call_connection_lost()"


def _Report(context: dict) -> None:
    loop = asyncio.new_event_loop()
    try:
        UncaughtErrors.LogLoopErrors(loop)
        loop.call_exception_handler(context)
    finally:
        loop.close()


def test_AConnectionResetWhileClosingIsOnlyDebug(caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="automaton_manager.uncaught")
    _Report({"message": RESET_MESSAGE, "exception": ConnectionResetError(10054, "reset by peer")})
    assert [record.levelno for record in caplog.records] == [logging.DEBUG]


def test_OtherLoopErrorsStayErrors(caplog) -> None:
    caplog.set_level(logging.DEBUG, logger="automaton_manager.uncaught")
    _Report({"message": "Task exception was never retrieved", "exception": ConnectionResetError(10054, "reset")})
    _Report({"message": RESET_MESSAGE, "exception": ValueError("not a reset")})
    assert [record.levelno for record in caplog.records] == [logging.ERROR, logging.ERROR]
