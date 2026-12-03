"""The application style sheet, generated from a theme's tokens.

Every colour comes from `tokens.Theme`; every size from the scales there.
Object names and dynamic properties the widgets use:

- buttons: default = secondary; ``#primary`` (one per view), ``#quiet``
  (low-emphasis, also ``#viewBtn``); ``#tool``, ``#segLeft``/``#segMid``/``#segRight``.
- labels: ``#hint`` (muted), ``#caution``, ``#viewInfo``, ``#title``;
  property ``tone`` = ok / warn / error / info / muted colours the text;
  ``#statusPill`` with property ``status`` = Pass / Warning / Fail / Error.
- a field with property ``problem="true"`` gets an error outline.
"""
from __future__ import annotations

from pathlib import Path

from .tokens import CONTROL_MIN_H, INDICATOR, RADIUS, TYPE, Theme

ICON_DIR = Path(__file__).resolve().parent / "icons"

# padding + border inside CONTROL_MIN_H: 1 px border and 3 px padding each side
_INNER_H = CONTROL_MIN_H - 2 * (1 + 3)


def stylesheet(t: Theme, icon_dir: Path = ICON_DIR) -> str:
    r0, r1 = RADIUS
    icons = icon_dir.as_posix()
    small, body = TYPE["small"], TYPE["body"]
    pill = {"Pass": (t.ok_bg, t.ok), "Warning": (t.warn_bg, t.warn), "Fail": (t.error_bg, t.error),
            "Error": (t.error_bg, t.error)}
    pills = "\n".join(f'QLabel#statusPill[status="{k}"] {{ background: {bg}; color: {fg}; }}'
                      for k, (bg, fg) in pill.items())
    tones = "\n".join(f'QLabel[tone="{k}"] {{ color: {v}; }}' for k, v in
                      (("ok", t.ok), ("warn", t.warn), ("error", t.error), ("info", t.info),
                       ("muted", t.text_muted)))
    return f"""
QMainWindow, QWidget {{ background: {t.bg}; color: {t.text}; font-size: {body}px; }}
QToolTip {{ background: {t.surface_raised}; color: {t.text}; border: 1px solid {t.border_control};
            padding: 5px; }}
QScrollArea {{ border: none; }}
QSplitter::handle {{ background: {t.border}; width: 3px; }}
QLabel {{ color: {t.text}; }}
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled {{ color: {t.text_disabled}; }}
QLabel#hint {{ color: {t.text_muted}; }}
QLabel#title {{ color: {t.text_strong}; font-weight: bold; }}
QLabel#caution {{ color: {t.warn}; font-size: {small}px; padding: 2px 0 4px 0; }}
QLabel#viewInfo {{ color: {t.text_muted}; font-family: Consolas; font-size: {small}px; }}
QLabel#separator {{ background: {t.border}; margin: 4px 0; }}
{tones}
QLabel#statusPill {{ background: {t.neutral_bg}; color: {t.neutral}; border-radius: 9px;
                     padding: 2px 10px; font-weight: bold; }}
{pills}

QToolButton#sectionHeader {{
    background: {t.surface}; border: none; border-top: 1px solid {t.border};
    color: {t.text_strong}; font-weight: bold; text-align: left; padding: 6px 6px; }}
QToolButton#sectionHeader:hover {{ background: {t.hover}; }}
QWidget#sectionBody {{ background: {t.surface_alt}; }}

QDoubleSpinBox, QSpinBox, QComboBox, QLineEdit {{
    background: {t.surface_input}; border: 1px solid {t.border_control}; border-radius: {r0}px;
    color: {t.text}; padding: 3px 5px; min-height: {_INNER_H}px; selection-background-color: {t.selection};
    selection-color: {t.text_strong}; }}
QDoubleSpinBox:hover, QSpinBox:hover, QComboBox:hover, QLineEdit:hover {{ border-color: {t.text_muted}; }}
QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus, QLineEdit:focus {{ border-color: {t.accent}; }}
QDoubleSpinBox:disabled, QSpinBox:disabled, QComboBox:disabled, QLineEdit:disabled {{
    background: {t.surface_alt}; color: {t.text_disabled}; border: 1px dashed {t.border}; }}
QDoubleSpinBox[problem="true"], QSpinBox[problem="true"], QComboBox[problem="true"],
QLineEdit[problem="true"], QCheckBox[problem="true"] {{ border: 1px solid {t.error}; border-radius: {r0}px; }}
QLabel[problem="true"] {{ color: {t.error}; font-weight: bold; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border; width: 16px; border: none; border-left: 1px solid {t.border}; background: transparent; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: {r0}px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: {r0}px; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {t.hover}; }}
QAbstractSpinBox::up-arrow {{ image: url({icons}/chevron-up.svg); width: 10px; height: 10px; }}
QAbstractSpinBox::down-arrow {{ image: url({icons}/chevron-down.svg); width: 10px; height: 10px; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off,
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: none; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 18px; border: none; }}
QComboBox::down-arrow {{ image: url({icons}/chevron-down.svg); width: 10px; height: 10px; }}
QComboBox::down-arrow:disabled {{ image: none; }}
QComboBox QAbstractItemView {{ background: {t.surface_raised}; color: {t.text};
                               selection-background-color: {t.selected}; selection-color: {t.text_strong}; }}
QComboBox QAbstractItemView::item:disabled {{ color: {t.text_disabled}; }}
QLineEdit#settingsSearch {{ padding: 5px 8px; border-radius: 12px; margin: 4px; }}

QCheckBox, QRadioButton {{ spacing: 8px; min-height: {CONTROL_MIN_H}px; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: {INDICATOR}px; height: {INDICATOR}px; background: {t.surface_input};
    border: 1px solid {t.border_control}; }}
QCheckBox::indicator {{ border-radius: 3px; }}
QRadioButton::indicator {{ border-radius: {INDICATOR // 2}px; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {t.accent}; }}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {t.accent}; }}
QCheckBox::indicator:checked {{ background: {t.accent_fill}; border-color: {t.accent_fill};
                                image: url({icons}/check.svg); }}
QCheckBox::indicator:indeterminate {{ background: {t.accent_fill}; border-color: {t.accent_fill};
                                      image: url({icons}/dash.svg); }}
QRadioButton::indicator:checked {{ background: {t.accent_fill}; border-color: {t.accent_fill};
                                   image: url({icons}/dot.svg); }}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
    background: {t.surface_alt}; border: 1px dashed {t.text_disabled}; }}
QCheckBox::indicator:checked:disabled, QRadioButton::indicator:checked:disabled {{
    background: {t.text_disabled}; }}

QPushButton {{ background: {t.surface}; border: 1px solid {t.border_control}; border-radius: {r0}px;
               padding: 3px 12px; min-height: {_INNER_H}px; color: {t.text}; }}
QPushButton:hover {{ background: {t.hover}; }}
QPushButton:pressed {{ background: {t.selected}; }}
QPushButton:focus {{ border-color: {t.accent}; }}
QPushButton:disabled {{ color: {t.text_disabled}; border-color: {t.border}; background: {t.surface_alt}; }}
QPushButton#primary {{ background: {t.accent_fill}; border-color: {t.accent_fill}; color: {t.on_accent};
                       font-weight: bold; }}
QPushButton#primary:hover {{ background: {t.accent_hover}; border-color: {t.accent_hover}; }}
QPushButton#primary:focus {{ border-color: {t.text_strong}; }}
QPushButton#primary:disabled {{ background: {t.surface_alt}; border-color: {t.border}; color: {t.text_disabled}; }}
QPushButton#quiet, QPushButton#viewBtn {{ background: transparent; border-color: transparent;
                                          padding: 3px 8px; color: {t.text}; }}
QPushButton#quiet:hover, QPushButton#viewBtn:hover {{ background: {t.hover}; border-color: {t.border}; }}
QPushButton#quiet:focus, QPushButton#viewBtn:focus {{ border-color: {t.accent}; }}

QTabWidget::pane {{ border: 1px solid {t.border}; border-radius: {r0}px; }}
QTabBar::tab {{ background: {t.surface}; border: 1px solid {t.border}; padding: 5px 14px; color: {t.text_muted};
                min-height: {CONTROL_MIN_H - 10}px;
                border-top-left-radius: {r0}px; border-top-right-radius: {r0}px; }}
QTabBar::tab:hover {{ color: {t.text}; }}
QTabBar::tab:selected {{ background: {t.surface_raised}; color: {t.text_strong};
                         border-bottom: 2px solid {t.accent}; }}

QToolButton {{ min-height: {_INNER_H}px; }}
#workspaceBar {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QToolButton#workspaceTab {{ background: transparent; border: 1px solid transparent; border-radius: {r0}px;
                            color: {t.text_muted}; padding: 4px 14px; }}
QToolButton#workspaceTab:hover {{ background: {t.hover}; color: {t.text}; }}
QToolButton#workspaceTab:focus {{ border-color: {t.accent}; }}
QToolButton#workspaceTab:checked {{ background: {t.selected}; color: {t.text_strong}; font-weight: bold;
                                    border-bottom: 2px solid {t.accent}; }}
QToolButton#quietToggle {{ background: transparent; border: 1px solid transparent; border-radius: {r0}px;
                           color: {t.text}; padding: 4px 10px; }}
QToolButton#quietToggle:hover {{ background: {t.hover}; border-color: {t.border}; }}
QToolButton#quietToggle:checked {{ color: {t.text_strong}; border-color: {t.border_control}; }}
QToolButton#tool {{ background: {t.surface}; border: 1px solid {t.border_control}; border-radius: 5px;
                    color: {t.text}; padding: 4px 6px; }}
QToolButton#tool:hover {{ background: {t.hover}; }}
QToolButton#tool:checked {{ background: {t.accent_fill}; border-color: {t.accent_fill}; color: {t.on_accent};
                            font-weight: bold; }}
QToolButton#segLeft, QToolButton#segMid, QToolButton#segRight {{ background: {t.surface};
    border: 1px solid {t.border_control}; color: {t.text}; padding: 4px 14px; }}
QToolButton#segMid {{ border-left: none; border-right: none; }}
QToolButton#segLeft {{ border-top-left-radius: 6px; border-bottom-left-radius: 6px; }}
QToolButton#segRight {{ border-top-right-radius: 6px; border-bottom-right-radius: 6px; }}
QToolButton#segLeft:hover, QToolButton#segMid:hover, QToolButton#segRight:hover {{ background: {t.hover}; }}
QToolButton#segLeft:checked, QToolButton#segMid:checked, QToolButton#segRight:checked {{
    background: {t.accent_fill}; color: {t.on_accent}; font-weight: bold; }}
QToolButton#chip {{ background: {t.surface}; border: 1px solid {t.border_control}; border-radius: 10px;
                    color: {t.text}; padding: 2px 10px; }}
QToolButton#chip:hover {{ background: {t.hover}; }}
QToolButton#chip:checked {{ background: {t.accent_fill}; border-color: {t.accent_fill}; color: {t.on_accent}; }}
QLabel#chartTitle {{ font-weight: bold; color: {t.text_strong}; }}
QLabel#settingLabel[modified="true"] {{ color: {t.info}; font-weight: bold; }}
QLabel#levelBadge {{ color: {t.text_muted}; font-size: {small}px; border: 1px solid {t.border};
                     border-radius: 3px; }}
QLabel#processTag {{ color: {t.text}; font-size: {small}px; border: 1px solid {t.border_control};
                     border-radius: 3px; padding: 0 3px; }}
QToolButton#resetBtn {{ background: transparent; border: 1px solid transparent; border-radius: {r0}px;
                        color: {t.info}; padding: 0; }}
QToolButton#resetBtn:hover {{ background: {t.hover}; border-color: {t.border_control}; }}
QToolButton#resetBtn:focus {{ border-color: {t.accent}; }}
QToolButton#presetMenu {{ background: transparent; border: 1px solid transparent; border-radius: {r0}px;
                          color: {t.text}; font-weight: bold; padding: 0; }}
QToolButton#presetMenu:hover {{ background: {t.hover}; border-color: {t.border_control}; }}
QToolButton#presetMenu:focus {{ border-color: {t.accent}; }}
QToolButton#presetMenu::menu-indicator {{ image: none; width: 0; }}
QLabel#presetStatus {{ color: {t.info}; font-size: {small}px; }}
#presetBox {{ border-bottom: 1px solid {t.border}; }}
#layerStack {{ background: {t.surface}; border-left: 1px solid {t.border}; }}
QGroupBox#step {{ border: 1px solid {t.border}; border-radius: 6px; margin-top: 14px; padding: 6px;
                  font-weight: bold; color: {t.text_strong}; }}
QGroupBox#step::title {{ subcontrol-origin: margin; left: 8px; top: 2px; }}
QFrame#stepBox {{ border: 1px solid {t.border}; border-radius: 6px; }}
QPushButton#stepHead {{ background: transparent; border: 1px solid transparent; border-radius: {r0}px;
                        text-align: left; padding: 3px 4px; font-weight: bold; color: {t.text_strong}; }}
QPushButton#stepHead:hover {{ background: {t.hover}; }}
QPushButton#stepHead:focus {{ border-color: {t.accent}; }}
QScrollArea#issues {{ background: {t.surface_alt}; border: 1px solid {t.border}; border-radius: {r0}px; }}
QWidget#issueRows, QWidget#issueRow {{ background: {t.surface_alt}; }}
QWidget#issueRow:hover {{ background: {t.hover}; }}
QLabel#staleBadge {{ background: {t.warn_bg}; color: {t.warn}; border-radius: {r0}px; padding: 2px 8px; }}
QTreeWidget, QListWidget {{ background: {t.surface_alt}; border: 1px solid {t.border}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {t.selected}; color: {t.text_strong}; }}
QHeaderView::section {{ background: {t.surface}; color: {t.text}; border: none;
                        border-bottom: 1px solid {t.border}; padding: 4px; }}

QPlainTextEdit {{ background: {t.surface_sunken}; color: {t.log_text}; font-family: Consolas; }}
QTextBrowser, QTextEdit {{ background: {t.surface_alt}; color: {t.text}; }}
QSlider::groove:horizontal {{ background: {t.track}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {t.accent}; width: 14px; height: 14px;
                              border-radius: 7px; margin: -5px 0; }}
QStatusBar {{ background: {t.surface_sunken}; color: {t.text_muted}; font-size: {small}px; }}
QToolBar {{ background: {t.surface}; border: none; border-bottom: 1px solid {t.border}; spacing: 4px;
            padding: 3px; }}
QToolBar QToolButton {{ color: {t.text}; padding: 4px 9px; border-radius: {r0}px; }}
QToolBar QToolButton:hover {{ background: {t.hover}; }}
QToolBar QToolButton:checked {{ background: {t.selected}; }}
QMenuBar {{ background: {t.surface_sunken}; color: {t.text}; }}
QMenuBar::item:selected {{ background: {t.hover}; }}
QMenu {{ background: {t.surface_raised}; color: {t.text}; border: 1px solid {t.border_control}; }}
QMenu::item {{ padding: 4px 20px 4px 24px; }}
QMenu::item:selected {{ background: {t.selected}; color: {t.text_strong}; }}
QMenu::item:disabled {{ color: {t.text_disabled}; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 4px; }}
QProgressBar {{ background: {t.surface_input}; border: 1px solid {t.border_control}; border-radius: {r0}px;
                max-height: 10px; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: {r0}px; }}
QDialog {{ background: {t.bg}; }}
QFrame#card {{ background: {t.surface_alt}; border: 1px solid {t.border}; border-radius: {r1}px; }}
QFrame#card QLabel {{ background: transparent; }}
"""
