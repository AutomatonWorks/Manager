"""What a header link can be and how big its icon can show, shared by the links routes and the backups."""

from __future__ import annotations

# The key is stored, the label only shown, so a label can be reworded without touching a saved link.
LINK_TYPE_LABELS = {"pull_tracker": "Pull tracker", "map": "Map", "information": "Information",
                    "content_creator": "Content creator", "social_network": "Social network"}
DEFAULT_LINK_TYPE = "information"
MIN_ICON_SIZE = 10
MAX_ICON_SIZE = 64
