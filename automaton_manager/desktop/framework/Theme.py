"""Desktop theme (Ultra's gui/framework/theme.py), token for token the same palette as the web dashboard's base.css
(:root / :root[data-theme]), so the Windows client and the web dashboard read as one app, light or dark. Widgets opt
into a variant via objectName (#primary/#quiet/#danger/#dim/#panel/#link) rather than per-widget setStyleSheet()
calls, so this file is the only place a color lives."""

from __future__ import annotations

from automaton_manager.desktop.framework import Icons

DARK = {
    "bg": "#0e0f13", "panel": "#171921", "panel2": "#1f2230", "panel3": "#262a3a",
    "line": "#262a38", "line2": "#303548",
    "fg": "#f3f5fb", "dim": "#b4bacb", "faint": "#8b93a5",
    "accent": "#7aa2f7", "accent_bg": "rgba(122,162,247,40)", "accent_line": "rgba(122,162,247,115)",
    "ok": "#7bd88f", "danger": "#f7768e", "danger_bg": "rgba(247,118,142,30)",
    "done": "#8fe0a0", "warn": "#edbb74", "urgent": "#ff8398", "error": "#e89494",
    "scroll": "#394052", "scroll_hover": "#4d566a",
}

LIGHT = {
    "bg": "#eef0f4", "panel": "#ffffff", "panel2": "#f1f3f7", "panel3": "#e7eaf1",
    "line": "#e2e5ec", "line2": "#d3d7e2",
    "fg": "#14171f", "dim": "#4b5261", "faint": "#6d7484",
    "accent": "#3b5fd9", "accent_bg": "rgba(59,95,217,26)", "accent_line": "rgba(59,95,217,102)",
    "ok": "#1f9d5c", "danger": "#cc3d52", "danger_bg": "rgba(204,61,82,20)",
    "done": "#1f9d5c", "warn": "#b45309", "urgent": "#cc3d52", "error": "#9c3a44",
    "scroll": "#c6ccd8", "scroll_hover": "#a7aebd",
}


def TokensFor(theme: str) -> dict:
    return LIGHT if (theme == "light") else DARK


def Repolish(widget) -> None:
    """Forces a widget to re-evaluate the global objectName-based stylesheet: needed whenever code changes a widget's
    objectName after it has been shown once (webStatus swapping between #dim and #link), since Qt caches the
    computed style per widget otherwise."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def RepolishApp(app) -> None:
    """QApplication.setStyleSheet() does not reliably repolish widgets constructed before the call (a QPlainTextEdit
    built before the theme kept Qt's default white palette until force-repolished), so a theme switch walks every
    existing widget rather than trusting that alone."""
    for widget in app.allWidgets():
        Repolish(widget)


def _ButtonRules(t: dict) -> str:
    return f"""
    QPushButton {{ font-size: 13px; color: {t['fg']}; background: {t['panel2']};
                  border: 1px solid {t['line2']}; border-radius: 9px; padding: 7px 14px; }}
    QPushButton:hover {{ border-color: {t['accent']}; }}
    QPushButton:pressed {{ padding-top: 8px; padding-bottom: 6px; }}
    QPushButton:disabled {{ color: {t['faint']}; border-color: {t['line']}; }}
    QPushButton#primary {{ background: {t['accent']}; border-color: {t['accent']}; color: #fff; font-weight: 600; }}
    QPushButton#primary:disabled {{ background: {t['panel3']}; border-color: {t['line']}; color: {t['faint']}; }}
    QPushButton#success {{ background: {t['ok']}; border-color: {t['ok']}; color: #fff; font-weight: 600; }}
    QPushButton#success:disabled {{ background: {t['panel3']}; border-color: {t['line']}; color: {t['faint']}; }}
    QPushButton#danger {{ background: {t['danger']}; border-color: {t['danger']}; color: #fff; }}
    QPushButton#danger:disabled {{ background: {t['panel3']}; border-color: {t['line']}; color: {t['faint']}; }}
    QPushButton#quiet {{ background: transparent; border-color: transparent; color: {t['dim']}; }}
    QPushButton#quiet:hover {{ color: {t['fg']}; border-color: {t['line2']}; background: {t['panel2']}; }}
    QPushButton#iconToggle {{ background: transparent; border: 1px solid transparent; border-radius: 8px;
                             padding: 5px 7px; }}
    QPushButton#iconToggle:hover {{ border-color: {t['line2']}; background: {t['panel2']}; }}
    QToolButton#tile {{ font-size: 13px; color: {t['fg']}; background: {t['panel2']};
                       border: 1px solid {t['line2']}; border-radius: 10px; padding: 14px 10px 10px 10px; }}
    QToolButton#tile:hover {{ border-color: {t['accent']}; }}
    QToolButton#tile:pressed {{ background: {t['panel3']}; }}
    QToolButton#tile:checked {{ border-color: {t['accent']}; background: {t['accent_bg']}; }}
    """


def StylesheetFor(theme: str) -> str:
    t = TokensFor(theme)
    arrow = Icons.ChevronDownFile(t["faint"])
    return f"""
    QMainWindow, QDialog {{ background: {t['bg']}; }}
    QWidget {{ color: {t['fg']}; }}
    QLabel {{ background: transparent; }}
    QLabel#dim {{ color: {t['dim']}; }}
    QLabel#faint {{ color: {t['faint']}; }}
    QLabel#link {{ color: {t['accent']}; text-decoration: underline; }}
    QLabel#danger {{ color: {t['danger']}; }}
    QLabel#warn {{ color: {t['warn']}; font-weight: bold; }}
    QLabel#noteDone {{ color: {t['done']}; }}
    QLabel#noteWarn {{ color: {t['warn']}; font-weight: bold; }}
    QLabel#noteUrgent {{ color: {t['urgent']}; font-weight: bold; }}
    QLabel#noteError {{ color: {t['error']}; }}

    QFrame#panel {{ background: {t['panel']}; border: 1px solid {t['line']}; border-radius: 10px; }}
    QFrame#separator {{ background: {t['line2']}; border: none; }}
    QMenuBar {{ background: {t['panel']}; color: {t['fg']}; border-bottom: 1px solid {t['line']}; }}
    QMenuBar::item {{ padding: 5px 10px; background: transparent; }}
    QMenuBar::item:selected {{ background: {t['panel2']}; border-radius: 6px; }}
    /* only the window's menus (they have a parent): the tray menu has none and keeps Windows' own look, like
       Ultra's pystray menu */
    QWidget QMenu {{ background: {t['panel']}; color: {t['fg']}; border: 1px solid {t['line']}; padding: 4px; }}
    QWidget QMenu::item {{ padding: 6px 24px 6px 10px; border-radius: 6px; }}
    QWidget QMenu::item:selected {{ background: {t['accent_bg']}; }}
    QWidget QMenu::item:disabled {{ color: {t['faint']}; }}
    QWidget QMenu::separator {{ height: 1px; background: {t['line']}; margin: 4px 6px; }}

    {_ButtonRules(t)}

    QListWidget {{ font-size: 13px; color: {t['fg']}; background: {t['panel2']};
                  border: 1px solid {t['line2']}; border-radius: 9px; padding: 4px; }}
    QListWidget::item {{ padding: 4px 6px; border-radius: 6px; }}
    QListWidget::item:selected {{ background: {t['accent_bg']}; color: {t['fg']}; }}

    QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {{
        font-size: 13px; color: {t['fg']}; background: {t['panel2']};
        border: 1px solid {t['line2']}; border-radius: 9px; padding: 5px 8px; }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{ border-color: {t['accent']}; }}
    QLineEdit:disabled, QComboBox:disabled {{ color: {t['faint']}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox::down-arrow {{ image: url({arrow}); width: 9px; height: 9px; margin-right: 8px; }}
    QComboBox QAbstractItemView {{ background: {t['panel2']}; color: {t['fg']};
        selection-background-color: {t['accent_bg']}; border: 1px solid {t['line']}; }}

    QCheckBox {{ spacing: 6px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px;
        border: 1px solid {t['line2']}; background: {t['panel2']}; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border-color: {t['accent']}; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget {{ background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t['scroll']}; border-radius: 6px; min-height: 24px; }}
    QScrollBar::handle:vertical:hover {{ background: {t['scroll_hover']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
    QScrollBar::handle:horizontal {{ background: {t['scroll']}; border-radius: 6px; min-width: 24px; }}
    QScrollBar::handle:horizontal:hover {{ background: {t['scroll_hover']}; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

    QMessageBox {{ background: {t['bg']}; }}
    """
