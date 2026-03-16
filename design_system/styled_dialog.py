"""
BaseStyledDialog - Shared base for OS-decorated dialogs.

Provides consistent header/body/footer structure. Subclasses implement
``_build_body()`` to populate the content area.

Usage:
    class MyDialog(BaseStyledDialog):
        def __init__(self, parent=None, colors=None):
            super().__init__(
                DialogConfig(title="My Dialog", icon_name="mdi6.star"),
                colors=colors, parent=parent,
            )

        def _build_body(self, body_layout):
            body_layout.addWidget(QLabel("Hello"))
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .icons import Icon
from .tokens import RADIUS, SPACING, TYPOGRAPHY, ColorPalette, get_colors

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class DialogConfig:
    """Configuration for a BaseStyledDialog."""

    title: str
    icon_name: str  # e.g. "mdi6.label-outline"
    icon_size: int = 20
    action_text: str = "OK"
    cancel_text: str = "Cancel"
    variant: Literal["default", "destructive"] = "default"
    action_initially_enabled: bool = True
    min_size: tuple[int, int] = (400, 300)
    max_size: tuple[int, int] | None = None


class BaseStyledDialog(QDialog):
    """
    Base class for styled dialogs with header / body / footer.

    Subclasses **must** override :meth:`_build_body`.
    Optionally override :meth:`_on_action_clicked` and
    :meth:`_on_header_built`.
    """

    def __init__(
        self,
        config: DialogConfig,
        colors: ColorPalette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._colors = colors or get_colors()
        self._config = config

        self.setWindowTitle(config.title)
        self.setModal(True)
        self.setMinimumSize(*config.min_size)
        if config.max_size:
            self.setMaximumSize(*config.max_size)

        self._build_scaffold()

    # ------------------------------------------------------------------
    # Subclass hooks
    # ------------------------------------------------------------------

    def _build_body(self, body_layout: QVBoxLayout) -> None:
        """Override to populate the body area."""
        raise NotImplementedError("Subclasses must implement _build_body()")

    def _on_action_clicked(self) -> None:
        """Override to customise the primary-action behaviour.  Default: ``self.accept()``."""
        self.accept()

    def _on_header_built(self, header_layout: QHBoxLayout) -> None:
        """Hook called after the standard header widgets are added.

        Use this to inject extra widgets (e.g. a colour swatch) into the header
        *before* the stretch.
        """

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def set_action_enabled(self, enabled: bool) -> None:
        self._action_btn.setEnabled(enabled)

    @property
    def action_button(self) -> QPushButton:
        return self._action_btn

    @property
    def cancel_button(self) -> QPushButton:
        return self._cancel_btn

    @property
    def body_layout(self) -> QVBoxLayout:
        return self._body_layout

    # ------------------------------------------------------------------
    # Internal scaffold
    # ------------------------------------------------------------------

    def _build_scaffold(self) -> None:
        c = self._colors
        cfg = self._config
        is_destructive = cfg.variant == "destructive"

        self.setStyleSheet(f"QDialog {{ background-color: {c.surface}; }}")

        # Create buttons early so _build_body() can call set_action_enabled()
        self._cancel_btn = QPushButton(cfg.cancel_text)
        self._action_btn = QPushButton(cfg.action_text)
        self._action_btn.setEnabled(cfg.action_initially_enabled)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Header ---
        header = QFrame()
        if is_destructive:
            header.setStyleSheet(f"""
                QFrame {{
                    background-color: {c.error}15;
                    border-bottom: 1px solid {c.error};
                }}
            """)
        else:
            header.setStyleSheet(f"""
                QFrame {{
                    background-color: {c.surface_light};
                    border-bottom: 1px solid {c.border};
                }}
            """)

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(SPACING.lg, SPACING.md, SPACING.lg, SPACING.md)

        icon_color = c.error if is_destructive else c.primary
        header_icon = Icon(
            cfg.icon_name,
            size=cfg.icon_size,
            color=icon_color,
            colors=c,
        )
        header_layout.addWidget(header_icon)

        title_color = c.error if is_destructive else c.text_primary
        title_label = QLabel(cfg.title)
        title_label.setStyleSheet(f"""
            color: {title_color};
            font-size: {TYPOGRAPHY.text_lg}px;
            font-weight: {TYPOGRAPHY.weight_semibold};
        """)
        header_layout.addWidget(title_label)

        # Hook for subclasses to inject widgets before the stretch
        self._on_header_built(header_layout)

        header_layout.addStretch()
        root.addWidget(header)

        # --- Body ---
        body_frame = QFrame()
        body_frame.setStyleSheet(f"QFrame {{ background-color: {c.surface}; }}")
        self._body_layout = QVBoxLayout(body_frame)
        self._body_layout.setContentsMargins(
            SPACING.lg, SPACING.lg, SPACING.lg, SPACING.lg
        )
        self._body_layout.setSpacing(SPACING.lg)

        self._build_body(self._body_layout)

        root.addWidget(body_frame, 1)

        # --- Footer ---
        footer = QFrame()
        footer.setStyleSheet(f"""
            QFrame {{
                background-color: {c.surface_light};
                border-top: 1px solid {c.border};
            }}
        """)
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(SPACING.lg, SPACING.md, SPACING.lg, SPACING.md)
        footer_layout.addStretch()

        # Cancel button (created earlier, now style and wire)
        self._cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.surface};
                color: {c.text_primary};
                border: 1px solid {c.border};
                border-radius: {RADIUS.md}px;
                padding: {SPACING.sm}px {SPACING.lg}px;
                font-size: {TYPOGRAPHY.text_sm}px;
            }}
            QPushButton:hover {{
                background-color: {c.surface_light};
            }}
        """)
        self._cancel_btn.clicked.connect(self.reject)
        footer_layout.addWidget(self._cancel_btn)

        # Action button (created earlier, now style and wire)
        self._action_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        if is_destructive:
            self._action_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.error};
                    color: white;
                    border: none;
                    border-radius: {RADIUS.md}px;
                    padding: {SPACING.sm}px {SPACING.lg}px;
                    font-size: {TYPOGRAPHY.text_sm}px;
                    font-weight: {TYPOGRAPHY.weight_medium};
                }}
                QPushButton:hover {{
                    background-color: {c.error}dd;
                }}
                QPushButton:disabled {{
                    background-color: {c.border};
                    color: {c.text_secondary};
                }}
            """)
        else:
            self._action_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.primary};
                    color: {c.primary_foreground};
                    border: none;
                    border-radius: {RADIUS.md}px;
                    padding: {SPACING.sm}px {SPACING.lg}px;
                    font-size: {TYPOGRAPHY.text_sm}px;
                    font-weight: {TYPOGRAPHY.weight_medium};
                }}
                QPushButton:hover {{
                    background-color: {c.primary_light};
                }}
                QPushButton:disabled {{
                    background-color: {c.surface_light};
                    color: {c.text_secondary};
                }}
            """)

        self._action_btn.clicked.connect(self._on_action_clicked)
        footer_layout.addWidget(self._action_btn)

        root.addWidget(footer)
