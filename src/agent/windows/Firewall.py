"""An inbound firewall rule for this program on private and domain networks (Ultra's windows/firewall.py).

WebRTC receives the viewer's UDP in this process, and the local server listens here too. Without a rule, Windows
stops the first such socket with its "allow access" alert, which nobody watching from a phone can click. The app
already runs elevated, so it adds the rule itself.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import threading

RULE_NAME = "Automaton Manager (LAN)"
CREATE_NO_WINDOW = 0x08000000

log = logging.getLogger("automaton_manager.agent")


def _Netsh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["netsh", "advfirewall", "firewall", *args], capture_output=True, text=True,
                          errors="replace", creationflags=CREATE_NO_WINDOW, check=False)


def EnsureInboundRule() -> None:
    program = sys.executable
    shown = _Netsh("show", "rule", f"name={RULE_NAME}", "verbose")
    # netsh prints the program path in lower case, in any Windows language
    if (shown.returncode == 0) and (program.lower() in shown.stdout.lower()):
        return
    if shown.returncode == 0:
        # ours, left behind by an exe that has moved
        _Netsh("delete", "rule", f"name={RULE_NAME}")
    added = _Netsh("add", "rule", f"name={RULE_NAME}", "dir=in", "action=allow", f"program={program}",
                   "enable=yes", "profile=private,domain")
    if added.returncode != 0:
        log.error("could not add the inbound firewall rule: %s", (added.stdout + added.stderr).strip())
        return
    log.debug("firewall rule %r added for %s", RULE_NAME, program)


def EnsureInBackground() -> None:
    """For the modes that run an agent: on Windows, the rule is checked (and added) off the caller's thread."""
    if sys.platform == "win32":
        threading.Thread(target=EnsureInboundRule, daemon=True, name="firewall-rule").start()
