# mypy: ignore-errors
"""Left-side panel listing project paths."""

from typing import Optional

from PySide6.QtCore import QEvent, QSize, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ui.qt_compat import Qt, QSizePolicy


class PathsPanel(QWidget):
    """Compact panel that lists and selects project path files."""

    pathSelected = Signal(str)
    pathVisibilityChanged = Signal(str, bool)
    createPathRequested = Signal()
    renamePathRequested = Signal(str, str)
    deletePathRequested = Signal(str)
    duplicatePathRequested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("pathsPanel")
        self.setFixedWidth(180)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self._visible_ghosts: set[str] = set()
        self._rename_in_progress_filename: Optional[str] = None
        self._eye_open_icon = self._build_eye_icon(is_open=True)
        self._eye_closed_icon = self._build_eye_icon(is_open=False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        header_row = QWidget(self)
        header_layout = QHBoxLayout(header_row)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(6)
        self.header_label = QLabel("Paths")
        self.header_label.setObjectName("pathsPanelHeader")
        header_layout.addWidget(self.header_label, 1)

        self.add_button = QToolButton(header_row)
        self.add_button.setObjectName("pathsPanelAddButton")
        self.add_button.setAutoRaise(True)
        self.add_button.setCursor(Qt.PointingHandCursor)
        self.add_button.setText("+")
        self.add_button.setToolTip("Create new path")
        self.add_button.clicked.connect(self.createPathRequested.emit)
        header_layout.addWidget(self.add_button)
        layout.addWidget(header_row)

        self.path_list = QListWidget()
        self.path_list.setObjectName("pathsPanelList")
        self.path_list.itemClicked.connect(self._emit_selected_path)
        self.path_list.itemActivated.connect(self._emit_selected_path)
        self.path_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.path_list.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.path_list)

    def refresh(self, project_manager) -> None:
        """Rebuild the list from the project's paths directory."""
        self.path_list.clear()

        files = []
        current_file: Optional[str] = None
        if project_manager and project_manager.has_valid_project():
            files = project_manager.list_paths()
            current_file = project_manager.current_path_file

        if not files:
            empty_item = QListWidgetItem("(No paths)")
            empty_item.setFlags(empty_item.flags() & ~Qt.ItemIsEnabled)
            self.path_list.addItem(empty_item)
            return

        for filename in files:
            display_name = filename[:-5] if filename.endswith(".json") else filename
            item = QListWidgetItem()
            item.setData(Qt.UserRole, filename)
            self.path_list.addItem(item)
            show_eye = filename != current_file
            if not show_eye:
                self._visible_ghosts.discard(filename)
            row = self._build_path_row_widget(filename, display_name, show_eye=show_eye)
            item.setSizeHint(row.sizeHint())
            self.path_list.setItemWidget(item, row)
            if filename == current_file:
                self.path_list.setCurrentItem(item)

    def set_path_visibility(self, filename: str, visible: bool) -> None:
        if not filename:
            return
        if visible:
            self._visible_ghosts.add(filename)
        else:
            self._visible_ghosts.discard(filename)
        self.refresh_row_icons()

    def refresh_row_icons(self) -> None:
        for row in range(self.path_list.count()):
            item = self.path_list.item(row)
            if item is None:
                continue
            filename = item.data(Qt.UserRole)
            if not filename:
                continue
            row_widget = self.path_list.itemWidget(item)
            if row_widget is None:
                continue
            eye_btn = row_widget.findChild(QToolButton, "pathVisibilityButton")
            if eye_btn is None:
                continue
            is_visible = filename in self._visible_ghosts
            eye_btn.setIcon(self._eye_open_icon if is_visible else self._eye_closed_icon)
            eye_btn.setToolTip("Hide ghost path" if is_visible else "Show ghost path")

    def start_inline_rename(self, filename: str) -> None:
        if not filename:
            return
        item = self._find_item_by_filename(filename)
        if item is None:
            return
        row_widget = self.path_list.itemWidget(item)
        if row_widget is None:
            return

        if self._rename_in_progress_filename and self._rename_in_progress_filename != filename:
            self._cancel_inline_rename(self._rename_in_progress_filename)

        label = row_widget.findChild(QLabel, "pathNameLabel")
        editor = row_widget.findChild(QLineEdit, "pathRenameEditor")
        if label is None or editor is None:
            return

        editor.setProperty("cancelled", False)
        editor.setText(label.text())
        label.hide()
        editor.show()
        editor.setFocus()
        editor.selectAll()
        self._rename_in_progress_filename = filename

    def _build_path_row_widget(self, filename: str, display_name: str, *, show_eye: bool) -> QWidget:
        row = QWidget(self.path_list)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(2, 2, 2, 2)
        row_layout.setSpacing(6)

        if show_eye:
            eye_btn = QToolButton(row)
            eye_btn.setObjectName("pathVisibilityButton")
            eye_btn.setAutoRaise(True)
            eye_btn.setCursor(Qt.PointingHandCursor)
            eye_btn.setIconSize(QSize(14, 14))
            eye_btn.clicked.connect(lambda _checked=False, f=filename: self._toggle_visibility(f))
            row_layout.addWidget(eye_btn)
        else:
            spacer = QWidget(row)
            spacer.setFixedWidth(18)
            row_layout.addWidget(spacer)

        label = QLabel(display_name, row)
        label.setObjectName("pathNameLabel")
        label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        label.setWordWrap(False)
        row_layout.addWidget(label, 1)

        editor = QLineEdit(row)
        editor.setObjectName("pathRenameEditor")
        editor.hide()
        editor.setClearButtonEnabled(True)
        editor.installEventFilter(self)
        editor.returnPressed.connect(
            lambda f=filename: self._finish_inline_rename(f, commit=True)
        )
        editor.editingFinished.connect(
            lambda f=filename: self._finish_inline_rename(f, commit=True)
        )
        row_layout.addWidget(editor, 1)

        if show_eye:
            eye_btn = row.findChild(QToolButton, "pathVisibilityButton")
            if eye_btn is not None:
                is_visible = filename in self._visible_ghosts
                eye_btn.setIcon(self._eye_open_icon if is_visible else self._eye_closed_icon)
                eye_btn.setToolTip("Hide ghost path" if is_visible else "Show ghost path")
        return row

    def _toggle_visibility(self, filename: str) -> None:
        if not filename:
            return
        visible = filename not in self._visible_ghosts
        if visible:
            self._visible_ghosts.add(filename)
        else:
            self._visible_ghosts.discard(filename)
        self.refresh_row_icons()
        self.pathVisibilityChanged.emit(filename, visible)

    def _find_item_by_filename(self, filename: str) -> Optional[QListWidgetItem]:
        for row in range(self.path_list.count()):
            item = self.path_list.item(row)
            if item is None:
                continue
            if item.data(Qt.UserRole) == filename:
                return item
        return None

    def _show_context_menu(self, pos) -> None:
        item = self.path_list.itemAt(pos)
        if item is None:
            return
        filename = item.data(Qt.UserRole)
        if not filename:
            return
        self.path_list.setCurrentItem(item)

        menu = QMenu(self)
        rename_action = menu.addAction("Rename")
        duplicate_action = menu.addAction("Duplicate")
        delete_action = menu.addAction("Delete")

        chosen = menu.exec(self.path_list.viewport().mapToGlobal(pos))
        if chosen is rename_action:
            self.start_inline_rename(filename)
        elif chosen is duplicate_action:
            self.duplicatePathRequested.emit(filename)
        elif chosen is delete_action:
            self.deletePathRequested.emit(filename)

    def _finish_inline_rename(self, filename: str, *, commit: bool) -> None:
        if self._rename_in_progress_filename != filename:
            return
        item = self._find_item_by_filename(filename)
        if item is None:
            self._rename_in_progress_filename = None
            return
        row_widget = self.path_list.itemWidget(item)
        if row_widget is None:
            self._rename_in_progress_filename = None
            return
        label = row_widget.findChild(QLabel, "pathNameLabel")
        editor = row_widget.findChild(QLineEdit, "pathRenameEditor")
        if label is None or editor is None:
            self._rename_in_progress_filename = None
            return
        if not editor.isVisible():
            self._rename_in_progress_filename = None
            return

        cancelled = bool(editor.property("cancelled"))
        new_base_name = editor.text().strip()
        old_base_name = label.text().strip()
        label.show()
        editor.hide()
        self._rename_in_progress_filename = None
        if not commit or cancelled:
            return
        if not new_base_name or new_base_name == old_base_name:
            return
        self.renamePathRequested.emit(filename, new_base_name)

    def _cancel_inline_rename(self, filename: str) -> None:
        item = self._find_item_by_filename(filename)
        if item is None:
            self._rename_in_progress_filename = None
            return
        row_widget = self.path_list.itemWidget(item)
        if row_widget is None:
            self._rename_in_progress_filename = None
            return
        label = row_widget.findChild(QLabel, "pathNameLabel")
        editor = row_widget.findChild(QLineEdit, "pathRenameEditor")
        if label is None or editor is None:
            self._rename_in_progress_filename = None
            return
        editor.setProperty("cancelled", True)
        label.show()
        editor.hide()
        self._rename_in_progress_filename = None

    def _build_eye_icon(self, *, is_open: bool) -> QIcon:
        pix = QPixmap(16, 16)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        stroke = QColor("#8f8f8f")
        pen = QPen(stroke, 1.5)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(2, 4, 12, 8)
        if is_open:
            painter.setBrush(stroke)
            painter.drawEllipse(7, 7, 2, 2)
        else:
            painter.drawLine(3, 12, 13, 4)
        painter.end()
        return QIcon(pix)

    def _emit_selected_path(self, item: QListWidgetItem) -> None:
        filename = item.data(Qt.UserRole)
        if filename:
            self.pathSelected.emit(filename)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self._rename_in_progress_filename:
            self._cancel_inline_rename(self._rename_in_progress_filename)
            event.accept()
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        if isinstance(watched, QLineEdit) and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape and self._rename_in_progress_filename:
                self._cancel_inline_rename(self._rename_in_progress_filename)
                event.accept()
                return True
        return super().eventFilter(watched, event)
