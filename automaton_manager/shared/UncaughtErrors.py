"""Errors nobody caught go to the log instead of stderr: the desktop exe has no console, so a thread or an asyncio
task that died used to leave no trace anywhere (the client lost its manager link without a single line saying why)."""

from __future__ import annotations

import asyncio
import logging
import sys
import threading

log = logging.getLogger("automaton_manager.uncaught")


def Install() -> None:
    """For the main thread and every other thread of the process; asyncio loops need LogLoopErrors each."""
    sys.excepthook = _MainThreadError
    threading.excepthook = _ThreadError


def LogLoopErrors(loop: asyncio.AbstractEventLoop) -> None:
    """A task whose exception nobody awaited, a failing callback: asyncio reports them to this handler."""
    loop.set_exception_handler(_LoopError)


def _MainThreadError(kind, error, traceback) -> None:
    log.critical("uncaught error", exc_info=(kind, error, traceback))


def _ThreadError(args: threading.ExceptHookArgs) -> None:
    if args.exc_type is SystemExit:
        return
    name = args.thread.name if (args.thread is not None) else "?"
    log.critical("uncaught error in thread %s", name, exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


def _LoopError(loop: asyncio.AbstractEventLoop, context: dict) -> None:
    error = context.get("exception")
    message = context.get("message") or "asyncio error"
    if error is None:
        log.error("%s: %s", message, context)
        return
    # Windows' proactor loop raises this while closing a socket the other side already reset (a phone going to sleep,
    # a closed tab): the connection is over either way
    if isinstance(error, ConnectionResetError) and ("_call_connection_lost" in message):
        log.debug("%s: %s", message, error)
        return
    log.error("%s", message, exc_info=(type(error), error, error.__traceback__))
