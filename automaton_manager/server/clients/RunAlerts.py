"""The notification for a queue nobody may be watching that halted and must not simply be started again."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

# the panic button (haltedBy "user") needs none: whoever pressed it is at the PC
ALERTS = {"login_limit": "Logins blocked, queue stopped on {pc}"}

log = logging.getLogger("automaton_manager.server")


async def RunEnded(notify: Callable[[str, str, str], int], clientId: str, pc: str, state: dict) -> None:
    title = ALERTS.get(str(state.get("haltedBy") or ""))
    if title is None:
        return
    try:
        tag = f"queue:{clientId}:{state['haltedBy']}"
        await asyncio.to_thread(notify, title.format(pc=pc), str(state.get("reason") or ""), tag)
    except Exception as error:
        log.warning("queue halted push failed: %s", error)
