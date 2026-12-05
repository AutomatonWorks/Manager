"""The daily queue run of the desktop window's Schedule menu, a Windows scheduled task (Ultra's windows/schedule.py).

The task launches the `run-queue` mode, which hands the queue over to a running window through the control socket
when there is one (desktop.SingleInstance), so only ever one run engine drives the screen.

Registered from XML rather than with a plain `schtasks /Create /SC DAILY` because only the XML carries WakeToRun:
with the power action set to sleep the PC is usually asleep at run time, and a task without that flag never fires.
The XML also turns off the battery guards, which default to "don't start on battery". InteractiveToken (not a
service-style logon) is mandatory: the automatons need a real desktop to see and click. Its own task name, so it never
replaces the old Ultra's "AutomatonManagerQueue".
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

TASK_NAME = "Automaton Manager Queue"
NO_WINDOW = 0x08000000
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
START_RE = re.compile(r"<StartBoundary>\d{4}-\d{2}-\d{2}T(\d{2}:\d{2})")
# schtasks emits UTF-16 for /XML: a zero byte this early means it
ENCODING_SNIFF_BYTES = 64

TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Automaton Manager: run the whole automaton queue.</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{start}</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{user}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>false</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{command}</Command>
      <Arguments>{arguments}</Arguments>
      <WorkingDirectory>{workdir}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _QueueAction() -> tuple[str, str, str]:
    """(command, arguments, working dir) that runs the queue. Mirrors Autostart.Command: whichever interpreter is
    running right now."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable)
        return str(exe), "run-queue", str(exe.parent)
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw), "-m automaton_manager run-queue", str(pythonw.parent)


def _CurrentUser() -> str:
    domain, user = os.environ.get("USERDOMAIN", ""), os.environ.get("USERNAME", "")
    return f"{domain}\\{user}" if domain else user


def _Schtasks(*args: str) -> tuple[int, str]:
    result = subprocess.run(["schtasks", *args], capture_output=True, creationflags=NO_WINDOW, check=False)
    # UTF-16 for /XML, the console codepage elsewhere, and a localized Windows puts non-ASCII in both
    raw = result.stdout + result.stderr
    text = raw.decode("utf-16" if (b"\x00" in raw[:ENCODING_SNIFF_BYTES]) else "utf-8", errors="replace")
    return result.returncode, text.strip()


def BuildTaskXml(start: datetime) -> str:
    command, arguments, workdir = _QueueAction()
    return TASK_XML.format(start=start.strftime("%Y-%m-%dT%H:%M:%S"), user=escape(_CurrentUser()),
                           command=escape(command), arguments=escape(arguments), workdir=escape(workdir))


def ScheduledTime() -> str:
    """"HH:MM" the queue runs at daily, "" when it is not scheduled. The task itself is the source of truth, so an
    edit made in the Windows Task Scheduler shows up here rather than being silently overwritten."""
    code, text = _Schtasks("/Query", "/TN", TASK_NAME, "/XML")
    if code != 0:
        return ""
    match = START_RE.search(text)
    return match.group(1) if match else ""


def _Parse(hhmm: str) -> datetime | None:
    match = TIME_RE.match(hhmm.strip())
    if not match:
        return None
    return datetime.now().replace(hour=int(match.group(1)), minute=int(match.group(2)), second=0, microsecond=0)


def NextRunLabel(hhmm: str) -> str:
    """When the daily trigger fires next: "today HH:MM" / "tomorrow HH:MM"."""
    when = _Parse(hhmm)
    if when is None:
        return "?"
    return f"{'tomorrow' if (when <= datetime.now()) else 'today'} {hhmm}"


def SetSchedule(hhmm: str) -> str:
    """Creates (or replaces) the daily task. "" or the reason it failed."""
    start = _Parse(hhmm)
    if start is None:
        return f"'{hhmm}' is not a 24h HH:MM time."
    # first fire at the NEXT occurrence: a start boundary earlier today reads as a missed run the Task Scheduler may
    # want to catch up on at once
    if start <= datetime.now():
        start += timedelta(days=1)
    path = Path(tempfile.gettempdir()) / f"{TASK_NAME}.xml"
    try:
        # schtasks /XML wants Unicode; utf-16 gets the BOM it looks for
        path.write_text(BuildTaskXml(start), encoding="utf-16")
    except OSError as error:
        return f"could not write the task XML: {error}"
    try:
        code, text = _Schtasks("/Create", "/F", "/TN", TASK_NAME, "/XML", str(path))
    finally:
        path.unlink(missing_ok=True)
    return "" if (code == 0) else (text or f"schtasks failed ({code})")


def ClearSchedule() -> str:
    """Removes the daily task. "" or the reason it failed."""
    code, text = _Schtasks("/Delete", "/F", "/TN", TASK_NAME)
    return "" if (code == 0) else (text or f"schtasks failed ({code})")
