"""Replaces pyinstaller-hooks-contrib's hook, which asks for tzdata on Windows. Only pydantic imports zoneinfo here,
for ZoneInfo fields the Manager never declares, so no time zone data ships."""

hiddenimports = []
