import os
os.environ["QT_API"] = "pyside6"
import sys
import json
import csv
import time
import qtawesome as qta
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QPushButton, QLabel, QStackedWidget, QFileDialog, QMessageBox,
                               QScrollArea, QFrame, QSizePolicy, QSpacerItem, QProgressBar,
                               QComboBox, QPlainTextEdit, QTableWidget, QTableWidgetItem,
                               QHeaderView, QSplitter)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QFont, QIcon, QPixmap

from engine import DuplicateEngine
from organizer_engine import OrganizerEngine
from run_log import RunLog
from utils import safe_delete, format_size, format_duration, setup_logging

STYLE_SHEET = """
QMainWindow {
    background-color: #1e1e1e;
}
QWidget {
    color: #ffffff;
    font-family: 'Segoe UI', Arial, sans-serif;
}
QPushButton {
    background-color: #333333;
    border: 1px solid #555555;
    border-radius: 5px;
    padding: 8px 15px;
}
QPushButton:hover {
    background-color: #444444;
}
QPushButton:pressed {
    background-color: #222222;
}
QPushButton:disabled {
    background-color: #2a2a2a;
    color: #777777;
    border: 1px solid #333333;
}
QPushButton#PrimaryButton {
    background-color: #007acc;
    border: none;
    font-weight: bold;
}
QPushButton#PrimaryButton:hover {
    background-color: #005999;
}
QPushButton#DangerButton {
    background-color: #cc3333;
    border: none;
    color: white;
}
QPushButton#DangerButton:hover {
    background-color: #992222;
}
QPushButton#SidebarButton {
    background-color: transparent;
    border: none;
    text-align: left;
    padding: 10px 20px;
    font-size: 14px;
}
QPushButton#SidebarButton:hover {
    background-color: #333333;
}
QPushButton#SidebarButton:checked {
    background-color: #007acc;
    font-weight: bold;
}
QFrame#Sidebar {
    background-color: #252526;
    border-right: 1px solid #333333;
}
QFrame#Card {
    background-color: #2d2d30;
    border-radius: 8px;
    border: 1px solid #3f3f46;
}
QFrame#CardHeader {
    background-color: #3e3e42;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}
QLabel#Title {
    font-size: 24px;
    font-weight: bold;
}
QLabel#Subtitle {
    font-size: 14px;
    color: #cccccc;
}
QFrame#ProgressFrame {
    background-color: #252526;
    border-top: 1px solid #333333;
}
QProgressBar {
    border: 1px solid #555;
    border-radius: 4px;
    background-color: #333;
    text-align: center;
    color: white;
}
QProgressBar::chunk {
    background-color: #2ecc71;
    border-radius: 3px;
}
"""

class SweepAnimation:
    def __init__(self, parent_widget, interval=15, step=2, max_angle=25, autostart=True):
        self.parent_widget = parent_widget
        self.interval = interval
        self.step = step
        self.max_angle = max_angle
        self.autostart = autostart
        self.info = {}

    def _update(self):
        if self.parent_widget in self.info:
            timer, angle, current_step = self.info[self.parent_widget]

            angle += current_step
            if angle >= self.max_angle:
                current_step = -abs(self.step)
            elif angle <= -self.max_angle:
                current_step = abs(self.step)

            self.info[self.parent_widget] = (timer, angle, current_step)
            self.parent_widget.update()

    def setup(self, icon_painter, painter, rect):
        from PySide6.QtCore import QTimer
        if self.parent_widget not in self.info:
            timer = QTimer(self.parent_widget)
            timer.timeout.connect(self._update)
            self.info[self.parent_widget] = (timer, 0, self.step)
            if self.autostart:
                timer.start(self.interval)
        else:
            timer, angle, current_step = self.info[self.parent_widget]
            x_center = rect.x() + rect.width() * 0.5
            y_center = rect.y() + rect.height() * 0.5
            painter.translate(x_center, y_center)
            painter.rotate(angle)
            painter.translate(-x_center, -y_center)
            
    def start(self):
        if self.parent_widget in self.info:
            timer = self.info[self.parent_widget][0]
            timer.start(self.interval)

    def stop(self):
        if self.parent_widget in self.info:
            timer = self.info[self.parent_widget][0]
            timer.stop()

class HoverImageLabel(QLabel):
    def __init__(self, path, original_size=50, zoom_size=300, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.image_path = path
        self.zoom_size = zoom_size
        self.popup = None
        self.has_image = False
        
        ext = os.path.splitext(path)[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp']:
            self.has_image = True

    def enterEvent(self, event):
        super().enterEvent(event)
        if self.has_image:
            pixmap = QPixmap(self.image_path)
            if not pixmap.isNull():
                self.popup = QWidget()
                self.popup.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint)
                self.popup.setStyleSheet("background-color: #2a2a2a; border: 2px solid #555; border-radius: 5px;")
                layout = QVBoxLayout(self.popup)
                layout.setContentsMargins(5, 5, 5, 5)
                lbl = QLabel()
                scaled_pixmap = pixmap.scaled(self.zoom_size, self.zoom_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                lbl.setPixmap(scaled_pixmap)
                layout.addWidget(lbl)
                
                from PySide6.QtGui import QCursor
                pos = QCursor.pos()
                self.popup.move(pos.x() + 15, pos.y() + 15)
                self.popup.show()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if self.popup:
            self.popup.close()
            self.popup.deleteLater()
            self.popup = None

class WorkerThread(QThread):
    finished_signal = Signal(object)
    progress_signal = Signal(int, int, str)
    message_signal  = Signal(str)          # per-file live feed (organizer mode)
    
    def __init__(self, target, *args, **kwargs):
        super().__init__()
        self.target = target
        self.args = args
        self.kwargs = kwargs
        
    def run(self):
        result = self.target(*self.args, **self.kwargs)
        self.finished_signal.emit(result)

class DuplicateManagerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("Smart File Manager")
        self.resize(1200, 800)
        self.setStyleSheet(STYLE_SHEET)
        
        setup_logging()
        self.engine     = DuplicateEngine()
        self.org_engine = OrganizerEngine()
        self.run_log    = RunLog()
        
        self.source_path = ""
        self.dest_paths = []
        self.deep_clean_paths = []
        self.empty_clean_path = ""
        self.subfolder_path = ""
        self.last_dir = ""
        self.quarantine_dir = ""
        
        # Organizer state
        self.org_source_path = ""
        self.org_dest_path   = ""
        self._org_start_time = 0.0
        
        self.sync_results_data = []
        self.deep_results_data = []
        
        self.load_config()
        self.setup_ui()
        self.apply_config()
        
    def load_config(self):
        self.config_path = "config.json"
        self.config = {
            "source_path": "",
            "dest_paths": [],
            "deep_clean_paths": [],
            "empty_clean_path": "",
            "subfolder_path": "",
            "last_dir": "",
            "quarantine_dir": "",
            "scan_mode_index": 0,
            "file_type_index": 0,
            "cleanup_action_index": 0,
            # Organizer keys (new)
            "org_source_path": "",
            "org_dest_path": "",
            "org_mode_index": 0,
            "org_date_src_index": 0,
        }
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    self.config.update(json.load(f))
                self.source_path     = self.config["source_path"]
                self.dest_paths      = self.config["dest_paths"]
                self.deep_clean_paths = self.config["deep_clean_paths"]
                self.empty_clean_path = self.config.get("empty_clean_path", "")
                self.last_dir        = self.config["last_dir"]
                self.quarantine_dir  = self.config["quarantine_dir"]
                self.org_source_path = self.config.get("org_source_path", "")
                self.org_dest_path   = self.config.get("org_dest_path", "")
                self.subfolder_path  = self.config.get("subfolder_path", "")
            except Exception:
                pass

    def closeEvent(self, event):
        self.config["source_path"]     = self.source_path
        self.config["dest_paths"]      = self.dest_paths
        self.config["deep_clean_paths"]= self.deep_clean_paths
        self.config["empty_clean_path"]= self.empty_clean_path
        self.config["subfolder_path"]  = self.subfolder_path
        self.config["last_dir"]        = self.last_dir
        self.config["quarantine_dir"]  = self.quarantine_dir
        self.config["org_source_path"] = self.org_source_path
        self.config["org_dest_path"]   = self.org_dest_path
        if hasattr(self, 'sync_mode_combo'):
            self.config["scan_mode_index"]  = self.sync_mode_combo.currentIndex()
            self.config["file_type_index"]  = self.sync_filter_combo.currentIndex()
            self.config["cleanup_action_index"] = self.global_cleanup_combo.currentIndex()
        if hasattr(self, 'org_mode_combo'):
            self.config["org_mode_index"]     = self.org_mode_combo.currentIndex()
            self.config["org_date_src_index"] = self.org_date_src_combo.currentIndex()
            
        with open(self.config_path, 'w') as f:
            json.dump(self.config, f)
        event.accept()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(230)
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 20, 0, 0)
        sidebar_layout.setSpacing(5)
        
        logo_label = QLabel("Smart Cleaner")
        logo_font = QFont()
        logo_font.setPointSize(18)
        logo_font.setBold(True)
        logo_label.setFont(logo_font)
        logo_label.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(logo_label)
        sidebar_layout.addSpacing(20)
        
        self.btn_sync = QPushButton("  Compare Two Folders")
        self.btn_sync.setObjectName("SidebarButton")
        self.btn_sync.setIcon(qta.icon('fa5s.sync-alt', color='white'))
        self.btn_sync.setCheckable(True)
        self.btn_sync.setChecked(True)
        self.btn_sync.clicked.connect(lambda: self.switch_mode(0))
        sidebar_layout.addWidget(self.btn_sync)
        
        self.btn_deep = QPushButton("  Clean Single Folder")
        self.btn_deep.setObjectName("SidebarButton")
        self.btn_deep.setIcon(qta.icon('fa5s.broom', color='white'))
        self.btn_deep.setCheckable(True)
        self.btn_deep.clicked.connect(lambda: self.switch_mode(1))
        sidebar_layout.addWidget(self.btn_deep)

        self.btn_subfolder = QPushButton("  Compare Subfolders")
        self.btn_subfolder.setObjectName("SidebarButton")
        self.btn_subfolder.setIcon(qta.icon('fa5s.layer-group', color='white'))
        self.btn_subfolder.setCheckable(True)
        self.btn_subfolder.clicked.connect(lambda: self.switch_mode(4))
        sidebar_layout.addWidget(self.btn_subfolder)

        self.btn_empty = QPushButton("  Clean Empty Folders")
        self.btn_empty.setObjectName("SidebarButton")
        self.btn_empty.setIcon(qta.icon('fa5s.folder-minus', color='white'))
        self.btn_empty.setCheckable(True)
        self.btn_empty.clicked.connect(lambda: self.switch_mode(2))
        sidebar_layout.addWidget(self.btn_empty)
        
        # ── Organizer section separator ────────────────────────────────
        sep_label = QLabel("Organize")
        sep_font = QFont()
        sep_font.setPointSize(18)
        sep_font.setBold(True)
        sep_label.setFont(sep_font)
        sep_label.setAlignment(Qt.AlignCenter)
        sep_label.setStyleSheet(
            "padding: 10px 0 2px 0;"
            "border-top: 1px solid #333333;"
            "margin-top: 8px;"
        )
        sidebar_layout.addWidget(sep_label)

        
        self.btn_organize = QPushButton("  Organize Files")
        self.btn_organize.setObjectName("SidebarButton")
        self.btn_organize.setIcon(qta.icon('fa5s.sitemap', color='white'))
        self.btn_organize.setCheckable(True)
        self.btn_organize.clicked.connect(lambda: self.switch_mode(3))
        sidebar_layout.addWidget(self.btn_organize)
        
        sidebar_layout.addStretch()
        
        # Global Settings
        settings_frame = QFrame()
        settings_frame.setStyleSheet("background-color: #2a2a2a; border-radius: 5px;")
        set_lay = QVBoxLayout(settings_frame)
        set_lay.addWidget(QLabel("Cleanup Action:"))
        self.global_cleanup_combo = QComboBox()
        self.global_cleanup_combo.addItems(["Recycle Bin", "Move to Quarantine"])
        self.global_cleanup_combo.setStyleSheet("padding: 5px; background: #333; color: white;")
        self.global_cleanup_combo.currentIndexChanged.connect(self.on_cleanup_action_changed)
        set_lay.addWidget(self.global_cleanup_combo)
        
        self.btn_quarantine = QPushButton("Set Quarantine Dir")
        self.btn_quarantine.clicked.connect(self.pick_quarantine)
        self.btn_quarantine.hide()
        set_lay.addWidget(self.btn_quarantine)
        
        self.btn_clear_cache = QPushButton("Clear Cache")
        self.btn_clear_cache.setObjectName("DangerButton")
        self.btn_clear_cache.clicked.connect(self.clear_cache)
        set_lay.addWidget(self.btn_clear_cache)
        
        sidebar_layout.addWidget(settings_frame)
        sidebar_layout.addSpacing(10)
        
        bottom_tools_layout = QHBoxLayout()
        bottom_tools_layout.setContentsMargins(10, 0, 10, 10)
        
        btn_info = QPushButton()
        btn_info.setIcon(qta.icon('fa5s.info-circle', color='#aaaaaa'))
        btn_info.setToolTip("Smart File Cleaner safely finds duplicate images, documents, and videos.\nUse 'Compare Two Folders' to safely clean a target folder against a master backup.\nUse 'Clean Single Folder' to remove duplicates within one directory.\nUse 'Clean Empty Folders' to sweep up abandoned directories.")
        btn_info.setStyleSheet("background: transparent; border: none;")
        
        btn_recycle = QPushButton()
        btn_recycle.setIcon(qta.icon('fa5s.trash-restore', color='#aaaaaa'))
        btn_recycle.setToolTip("Open Recycle Bin")
        btn_recycle.setStyleSheet("background: transparent; border: none;")
        btn_recycle.clicked.connect(lambda: os.startfile("shell:RecycleBinFolder"))
        
        bottom_tools_layout.addWidget(btn_info)
        bottom_tools_layout.addStretch()
        bottom_tools_layout.addWidget(btn_recycle)
        sidebar_layout.addLayout(bottom_tools_layout)
        
        # Main Content
        self.content_stack = QStackedWidget()
        self.content_stack.addWidget(self.create_source_sync_page())   # index 0
        self.content_stack.addWidget(self.create_deep_clean_page())    # index 1
        self.content_stack.addWidget(self.create_empty_clean_page())   # index 2
        self.content_stack.addWidget(self.create_organize_page())      # index 3
        self.content_stack.addWidget(self.create_subfolder_compare_page())  # index 4
        
        main_content_layout = QVBoxLayout()
        main_content_layout.setContentsMargins(0, 0, 0, 0)
        main_content_layout.setSpacing(0)
        main_content_layout.addWidget(self.content_stack, stretch=1)
        
        # Progress Bar Footer
        self.progress_frame = QFrame()
        self.progress_frame.setObjectName("ProgressFrame")
        self.progress_frame.hide()
        prog_layout = QHBoxLayout(self.progress_frame)
        prog_layout.setContentsMargins(20, 10, 20, 10)
        self.lbl_progress_status = QLabel("Scanning...")
        self.lbl_progress_status.setFixedWidth(150)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("DangerButton")
        self.btn_cancel.clicked.connect(self.cancel_scan)
        
        prog_layout.addWidget(self.lbl_progress_status)
        prog_layout.addWidget(self.progress_bar, stretch=1)
        prog_layout.addWidget(self.btn_cancel)
        main_content_layout.addWidget(self.progress_frame)
        
        main_layout.addWidget(self.sidebar)
        main_layout.addLayout(main_content_layout, stretch=1)
        
    def apply_config(self):
        if self.source_path:
            self.lbl_source.setText(f"Master: {self.source_path}")
            self.lbl_source.setStyleSheet("color: #ffffff;")
        if self.dest_paths:
            self.lbl_dest.setText(f"Target: {self.dest_paths[0]}")
            self.lbl_dest.setStyleSheet("color: #ffffff;")
        if self.deep_clean_paths:
            self.lbl_deep.setText(f"Target: {self.deep_clean_paths[0]}")
            self.lbl_deep.setStyleSheet("color: #ffffff;")
        if self.empty_clean_path:
            self.lbl_empty.setText(f"Target: {self.empty_clean_path}")
            self.lbl_empty.setStyleSheet("color: #ffffff;")
        if self.subfolder_path:
            self.lbl_subfolder_root.setText(f"Folder: {self.subfolder_path}")
            self.lbl_subfolder_root.setStyleSheet("color: #ffffff;")
            
        self.sync_mode_combo.blockSignals(True)
        self.sync_mode_combo.setCurrentIndex(self.config.get("scan_mode_index", 0))
        self.sync_mode_combo.blockSignals(False)
        
        self.deep_mode_combo.blockSignals(True)
        self.deep_mode_combo.setCurrentIndex(self.config.get("scan_mode_index", 0))
        self.deep_mode_combo.blockSignals(False)
        
        self.sync_filter_combo.setCurrentIndex(self.config.get("file_type_index", 0))
        self.deep_filter_combo.setCurrentIndex(self.config.get("file_type_index", 0))
        
        cidx = self.config.get("cleanup_action_index", 0)
        self.global_cleanup_combo.setCurrentIndex(cidx)
        self.on_cleanup_action_changed(cidx)
        
        # Restore organizer paths
        if self.org_source_path:
            self.lbl_org_source.setText(f"Source: {self.org_source_path}")
            self.lbl_org_source.setStyleSheet("color: #ffffff;")
        if self.org_dest_path:
            self.lbl_org_dest.setText(f"Destination: {self.org_dest_path}")
            self.lbl_org_dest.setStyleSheet("color: #ffffff;")
        self.org_mode_combo.setCurrentIndex(self.config.get("org_mode_index", 0))
        self.org_date_src_combo.setCurrentIndex(self.config.get("org_date_src_index", 0))
        # Sync the enabled state based on the restored mode
        self._on_org_mode_changed(self.org_mode_combo.currentIndex())
        
    def on_cleanup_action_changed(self, idx):
        if idx == 1:
            self.btn_quarantine.show()
            if not self.quarantine_dir:
                self.btn_quarantine.setText("Select Quarantine Folder")
            else:
                self.btn_quarantine.setText(f"Dir: {os.path.basename(self.quarantine_dir)}")
        else:
            self.btn_quarantine.hide()

    def pick_quarantine(self):
        path = QFileDialog.getExistingDirectory(self, "Select Quarantine Directory", self.last_dir)
        if path:
            self.quarantine_dir = os.path.normpath(path)
            self.last_dir = self.quarantine_dir
            self.btn_quarantine.setText(f"Dir: {os.path.basename(self.quarantine_dir)}")

    def get_cleanup_action(self):
        action = "recycle"
        if self.global_cleanup_combo.currentIndex() == 1:
            if not self.quarantine_dir:
                QMessageBox.warning(self, "Quarantine Not Set", "Please select a Quarantine Folder in the sidebar first!")
                return None, None
            action = "move"
        return action, self.quarantine_dir

    def get_file_extensions_from_filter(self, combo: QComboBox):
        idx = combo.currentIndex()
        if idx == 0: return None
        if idx == 1: return ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']
        if idx == 2: return ['.mp4', '.mkv', '.avi', '.mov', '.wmv']
        if idx == 3: return ['.pdf', '.doc', '.docx', '.txt', '.xlsx']
        return None
        
    def export_csv(self, is_sync_mode):
        results = self.sync_results_data if is_sync_mode else self.deep_results_data
        if not results:
            QMessageBox.information(self, "Export", "No results to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if path:
            try:
                with open(path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    if is_sync_mode:
                        writer.writerow(["Source File", "Duplicate File"])
                        for row in results:
                            writer.writerow(row)
                    else:
                        max_files = max([len(r) for r in results]) if results else 0
                        header = ["Group"] + [f"File {i+1}" for i in range(max_files)]
                        writer.writerow(header)
                        for row in results:
                            padded_row = list(row) + [""] * (max_files - len(row))
                            writer.writerow([os.path.basename(row[0])] + padded_row)
                QMessageBox.information(self, "Success", "Exported successfully!")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def switch_mode(self, index):
        self.content_stack.setCurrentIndex(index)
        self.btn_sync.setChecked(index == 0)
        self.btn_deep.setChecked(index == 1)
        self.btn_empty.setChecked(index == 2)
        self.btn_organize.setChecked(index == 3)
        self.btn_subfolder.setChecked(index == 4)

    def cancel_scan(self):
        self.engine.cancel()      # duplicate engine
        self.org_engine.cancel()  # organizer engine
        self._scan_cancelled = True

    def clear_cache(self):
        reply = QMessageBox.question(
            self, "Clear Cache",
            "This will delete all cached hash data. Subsequent scans will be slower.\n\nAre you sure?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.engine.clear_cache()
            QMessageBox.information(self, "Cache Cleared", "Hash cache has been cleared successfully!")
        
    # ══════════════════════════════════════════════════════════════════
    # ORGANIZE FILES — page, pickers, engine wiring
    # ══════════════════════════════════════════════════════════════════

    def create_organize_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)

        title = QLabel("Organize Files")
        title.setObjectName("Title")
        desc = QLabel(
            "Move files from a source folder into date- or type-based subfolders "
            "in a destination you choose."
        )
        desc.setObjectName("Subtitle")
        desc.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(desc)

        # ── Source row ───────────────────────────────────────────────
        src_frame = QFrame()
        src_lay = QHBoxLayout(src_frame)
        src_lay.setContentsMargins(0, 0, 0, 0)
        btn_pick_org_src = QPushButton("Select Source Folder")
        btn_pick_org_src.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_org_src.clicked.connect(self.pick_org_source)
        self.lbl_org_source = QLabel("Source: Not Selected")
        self.lbl_org_source.setStyleSheet("font-style: italic; color: #aaaaaa;")
        src_lay.addWidget(btn_pick_org_src)
        src_lay.addWidget(self.lbl_org_source, stretch=1)
        layout.addWidget(src_frame)

        # ── Destination row ──────────────────────────────────────────
        dst_frame = QFrame()
        dst_lay = QHBoxLayout(dst_frame)
        dst_lay.setContentsMargins(0, 0, 0, 0)
        btn_pick_org_dst = QPushButton("Select Destination Folder")
        btn_pick_org_dst.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_org_dst.clicked.connect(self.pick_org_dest)
        self.lbl_org_dest = QLabel("Destination: Not Selected")
        self.lbl_org_dest.setStyleSheet("font-style: italic; color: #aaaaaa;")
        dst_lay.addWidget(btn_pick_org_dst)
        dst_lay.addWidget(self.lbl_org_dest, stretch=1)
        layout.addWidget(dst_frame)

        # ── Options row ──────────────────────────────────────────────
        opt_frame = QFrame()
        opt_lay = QHBoxLayout(opt_frame)
        opt_lay.setContentsMargins(0, 0, 0, 0)
        opt_lay.setSpacing(16)

        opt_lay.addWidget(QLabel("Organize by:"))
        self.org_mode_combo = QComboBox()
        self.org_mode_combo.addItems([
            "By Year  (dest/2024/file)",
            "By Month & Year  (dest/2024/November/file)",
            "By Extension  (dest/jpg/file)",
        ])
        self.org_mode_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        opt_lay.addWidget(self.org_mode_combo)

        opt_lay.addWidget(QLabel("Date source:"))
        self.org_date_src_combo = QComboBox()
        self.org_date_src_combo.addItems([
            "Last Modified  (file system date)",
            "From Filename  (IMG_YYYYMMDD / VID_YYYYMMDD)",
        ])
        self.org_date_src_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        self.org_date_src_combo.setToolTip(
            "From Filename: reads the date embedded in phone camera filenames\n"
            "(e.g. IMG_20171007_WA0004 → 2017/October).\n"
            "Falls back to Last Modified if no date is found in the name."
        )
        opt_lay.addWidget(self.org_date_src_combo)

        # Disable Date Source when organising by extension (date not used)
        self.org_mode_combo.currentIndexChanged.connect(self._on_org_mode_changed)

        opt_lay.addStretch()
        layout.addWidget(opt_frame)

        # ── Action buttons ───────────────────────────────────────────
        btn_row = QHBoxLayout()
        self.btn_start_org = QPushButton("  Start Organizing")
        self.btn_start_org.setObjectName("PrimaryButton")
        self.btn_start_org.setStyleSheet("background-color: #2e8b57;")
        self.btn_start_org.setIcon(qta.icon('fa5s.play', color='white'))
        self.btn_start_org.clicked.connect(self.start_organize)

        self.btn_clear_log = QPushButton("  Clear Log")
        self.btn_clear_log.setIcon(qta.icon('fa5s.trash-alt', color='white'))
        self.btn_clear_log.clicked.connect(self.clear_run_log)

        btn_row.addWidget(self.btn_start_org)
        btn_row.addWidget(self.btn_clear_log)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        # ── Splitter: live feed (left) | run history table (right) ───
        splitter = QSplitter(Qt.Horizontal)

        # Live feed
        feed_container = QWidget()
        feed_lay = QVBoxLayout(feed_container)
        feed_lay.setContentsMargins(0, 0, 0, 0)

        # Feed header row: label + theme toggle button
        feed_header_row = QHBoxLayout()
        feed_header_row.setContentsMargins(0, 0, 0, 4)
        feed_lbl = QLabel("Live Feed:")
        feed_header_row.addWidget(feed_lbl)
        feed_header_row.addStretch()

        self._org_feed_theme = 0  # 0 = monochrome, 1 = green
        self._feed_themes = [
            # theme 0 — monochrome (dark terminal)
            "background-color: #1a1a1a; color: #cccccc; "
            "font-family: Consolas, monospace; font-size: 11px; border-radius: 4px;",
            # theme 1 — green (like empty-folder logs)
            "background-color: #0d1a0d; color: #2ecc71; "
            "font-family: Consolas, monospace; font-size: 11px; border-radius: 4px;",
        ]
        self._feed_theme_labels = ["Theme: Mono", "Theme: Green"]

        self.btn_feed_theme = QPushButton(self._feed_theme_labels[0])
        self.btn_feed_theme.setIcon(qta.icon('fa5s.palette', color='#aaaaaa'))
        self.btn_feed_theme.setStyleSheet(
            "QPushButton { background-color: #2d2d30; border: 1px solid #444; "
            "border-radius: 10px; padding: 2px 10px; font-size: 11px; color: #aaaaaa; }"
            "QPushButton:hover { background-color: #3a3a3a; }"
        )
        self.btn_feed_theme.setFixedHeight(22)
        self.btn_feed_theme.clicked.connect(self._toggle_feed_theme)
        feed_header_row.addWidget(self.btn_feed_theme)

        feed_lay.addLayout(feed_header_row)

        self.org_feed = QPlainTextEdit()
        self.org_feed.setReadOnly(True)
        self.org_feed.setStyleSheet(self._feed_themes[0])
        self.org_feed.setPlaceholderText("Per-file messages will appear here during the operation…")
        feed_lay.addWidget(self.org_feed)
        splitter.addWidget(feed_container)

        # Run history table
        hist_container = QWidget()
        hist_lay = QVBoxLayout(hist_container)
        hist_lay.setContentsMargins(0, 0, 0, 0)
        hist_lay.addWidget(QLabel("Run History:"))
        self.org_history_table = QTableWidget()
        self.org_history_table.setColumnCount(5)
        self.org_history_table.setHorizontalHeaderLabels(
            ["Destination", "Files Moved", "Size", "Duration", "Date"]
        )
        self.org_history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.org_history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.org_history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.org_history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.org_history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.org_history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.org_history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.org_history_table.setAlternatingRowColors(True)
        self.org_history_table.setStyleSheet(
            "QTableWidget { background-color: #1e1e1e; alternate-background-color: #252526; "
            "gridline-color: #3a3a3a; } "
            "QHeaderView::section { background-color: #2d2d30; padding: 4px; border: none; }"
        )
        hist_lay.addWidget(self.org_history_table)
        splitter.addWidget(hist_container)

        splitter.setSizes([500, 420])
        layout.addWidget(splitter, stretch=1)

        # Load existing history on page creation
        self._reload_history_table()
        return page

    # ── Folder pickers ────────────────────────────────────────────────

    def pick_org_source(self):
        path = QFileDialog.getExistingDirectory(self, "Select Source Folder", self.last_dir)
        if path:
            self.org_source_path = os.path.normpath(path)
            self.last_dir = path
            self.lbl_org_source.setText(f"Source: {path}")
            self.lbl_org_source.setStyleSheet("color: #ffffff;")

    def pick_org_dest(self):
        path = QFileDialog.getExistingDirectory(self, "Select Destination Folder", self.last_dir)
        if path:
            self.org_dest_path = os.path.normpath(path)
            self.last_dir = path
            self.lbl_org_dest.setText(f"Destination: {path}")
            self.lbl_org_dest.setStyleSheet("color: #ffffff;")

    def _on_org_mode_changed(self, index: int):
        """Enable/disable the Date Source combo based on the selected organize mode."""
        is_date_mode = (index != 2)   # index 2 = By Extension (no date needed)
        self.org_date_src_combo.setEnabled(is_date_mode)
        self.org_date_src_combo.setToolTip(
            "Not applicable when organising By Extension." if not is_date_mode else
            "From Filename: reads the date embedded in phone camera filenames\n"
            "(e.g. IMG_20171007_WA0004 \u2192 2017/October).\n"
            "Falls back to Last Modified if no date is found in the name."
        )

    # ── Start / finish ────────────────────────────────────────────────

    def start_organize(self):
        if self.is_scan_running():
            QMessageBox.warning(self, "In Progress",
                                "Another operation is already running. Please wait for it to finish.")
            return

        if not self.org_source_path or not self.org_dest_path:
            QMessageBox.warning(self, "Input Error",
                                "Please select both a source and a destination folder.")
            return

        if os.path.normpath(self.org_source_path) == os.path.normpath(self.org_dest_path):
            QMessageBox.warning(self, "Invalid Selection",
                                "Source and destination folders must be different.")
            return

        # Safety confirmation for destructive Move action
        reply = QMessageBox.warning(
            self, "Confirm Move",
            f"Files will be MOVED from:\n  {self.org_source_path}\n\n"
            f"Into subfolders inside:\n  {self.org_dest_path}\n\n"
            f"This cannot be easily undone. Continue?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        mode_map = ["by_year", "by_month_year", "by_extension"]
        mode = mode_map[self.org_mode_combo.currentIndex()]

        date_src_map = ["modified", "filename"]
        date_source  = date_src_map[self.org_date_src_combo.currentIndex()]

        self.org_feed.clear()
        self.btn_start_org.setEnabled(False)
        self.btn_start_org.setText("Organizing…")
        self.progress_frame.show()
        self.progress_bar.setValue(0)
        self.lbl_progress_status.setText("Counting files…")
        self._org_start_time = time.time()

        self._scan_cancelled = False
        self.org_engine.reset_cancel()

        # Wire callbacks BEFORE creating the worker
        self.org_engine.progress_callback = None  # wired via signal below
        self.org_engine.message_callback  = None  # wired via signal below

        self.worker = WorkerThread(
            self.org_engine.organize,
            self.org_source_path,
            self.org_dest_path,
            mode,
            "move",
            date_source,
        )
        # Route engine callbacks through Qt signals (thread-safe)
        self.org_engine.progress_callback = self.worker.progress_signal.emit
        self.org_engine.message_callback  = self.worker.message_signal.emit

        self.worker.progress_signal.connect(self.update_progress)
        self.worker.message_signal.connect(self._append_org_feed)
        self.worker.finished_signal.connect(self.on_organize_done)
        self.worker.start()

    def _append_org_feed(self, msg: str):
        """Append a per-file message to the live feed (runs on main thread)."""
        self.org_feed.appendPlainText(msg)
        sb = self.org_feed.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _toggle_feed_theme(self):
        """Cycle the live-feed log between Mono (gray) and Green themes."""
        self._org_feed_theme = 1 - self._org_feed_theme   # toggle 0 ↔ 1
        self.org_feed.setStyleSheet(self._feed_themes[self._org_feed_theme])
        self.btn_feed_theme.setText(self._feed_theme_labels[self._org_feed_theme])
        # Swap icon tint to match the active theme colour
        tint = "#2ecc71" if self._org_feed_theme == 1 else "#aaaaaa"
        self.btn_feed_theme.setIcon(qta.icon('fa5s.palette', color=tint))

    def on_organize_done(self, result: dict):
        duration_ms = int((time.time() - self._org_start_time) * 1000)
        self.progress_frame.hide()
        self.btn_start_org.setEnabled(True)
        self.btn_start_org.setText("  Start Organizing")

        if getattr(self, '_scan_cancelled', False):
            self._scan_cancelled = False
            QMessageBox.information(self, "Cancelled",
                                    "Organize operation was cancelled by user.")
            return

        # Write to run log
        entry = {
            "source":        self.org_source_path,
            "dest":          self.org_dest_path,
            "mode":          self.org_mode_combo.currentText(),
            "action":        "Move",
            "files_moved":   result.get("moved", 0),
            "files_skipped": result.get("skipped", 0),
            "files_error":   result.get("errors", 0),
            "size_mb":       round(result.get("size_mb", 0.0), 2),
            "duration_ms":   duration_ms,
            "datetime":      time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.run_log.append(entry)
        self._reload_history_table()

        QMessageBox.information(
            self, "Organize Complete",
            f"✔ Moved:    {result.get('moved', 0)} file(s)\n"
            f"⤳ Skipped: {result.get('skipped', 0)} (already existed)\n"
            f"✖ Errors:  {result.get('errors', 0)}\n\n"
            f"Total size: {result.get('size_mb', 0):.1f} MB\n"
            f"Duration:   {format_duration(duration_ms)}"
        )

    # ── History table ─────────────────────────────────────────────────

    def _reload_history_table(self):
        """Populate the run-history QTableWidget from run_log.json."""
        if not hasattr(self, 'org_history_table'):
            return
        entries = self.run_log.read_all()   # newest first
        self.org_history_table.setRowCount(0)
        for e in entries:
            row = self.org_history_table.rowCount()
            self.org_history_table.insertRow(row)
            dest_name = os.path.basename(e.get("dest", "")) or e.get("dest", "")
            self.org_history_table.setItem(row, 0, QTableWidgetItem(dest_name))
            self.org_history_table.setItem(row, 1, QTableWidgetItem(str(e.get("files_moved", 0))))
            self.org_history_table.setItem(row, 2, QTableWidgetItem(f"{e.get('size_mb', 0):.1f} MB"))
            self.org_history_table.setItem(row, 3, QTableWidgetItem(format_duration(e.get("duration_ms", 0))))
            self.org_history_table.setItem(row, 4, QTableWidgetItem(e.get("datetime", "")))

    def clear_run_log(self):
        reply = QMessageBox.question(
            self, "Clear Run Log",
            "This will permanently delete all organize run history.\n\nAre you sure?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.run_log.clear()
            self._reload_history_table()
            self.org_feed.clear()

    # ══════════════════════════════════════════════════════════════════
    # END — ORGANIZE FILES
    # ══════════════════════════════════════════════════════════════════

    def create_source_sync_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        title = QLabel("Compare Two Folders")
        title.setObjectName("Title")
        desc = QLabel("Pick a 'Master Folder' to keep safe, and scan another folder to find and remove identical copies.")
        desc.setObjectName("Subtitle")
        
        layout.addWidget(title)
        layout.addWidget(desc)
        
        source_frame = QFrame()
        source_layout = QHBoxLayout(source_frame)
        source_layout.setContentsMargins(0, 0, 0, 0)
        btn_pick_source = QPushButton("Select Master Folder")
        btn_pick_source.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_source.clicked.connect(self.pick_source)
        self.lbl_source = QLabel("Master: Not Selected")
        self.lbl_source.setStyleSheet("font-style: italic; color: #aaaaaa;")
        source_layout.addWidget(btn_pick_source)
        source_layout.addWidget(self.lbl_source, stretch=1)
        layout.addWidget(source_frame)
        
        dest_frame = QFrame()
        dest_layout = QHBoxLayout(dest_frame)
        dest_layout.setContentsMargins(0, 0, 0, 0)
        btn_pick_dest = QPushButton("Select Folder to Clean")
        btn_pick_dest.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_dest.clicked.connect(self.pick_dest)
        self.lbl_dest = QLabel("Target: Not Selected")
        self.lbl_dest.setStyleSheet("font-style: italic; color: #aaaaaa;")
        dest_layout.addWidget(btn_pick_dest)
        dest_layout.addWidget(self.lbl_dest, stretch=1)
        layout.addWidget(dest_frame)
        
        # Scan Mode & Filter
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Scan Mode:"))
        self.sync_mode_combo = QComboBox()
        self.sync_mode_combo.addItems(["Exact Match", "Filename Match", "Visual Match (aHash - Fast)", "Visual Match (dHash - Accurate)", "Visual Match (pHash - High Accuracy)", "Visual Match (Strict - Screenshots)"])
        self.sync_mode_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        self.sync_mode_combo.currentIndexChanged.connect(self.show_visual_warning)
        mode_layout.addWidget(self.sync_mode_combo)
        
        mode_layout.addSpacing(20)
        mode_layout.addWidget(QLabel("File Type:"))
        self.sync_filter_combo = QComboBox()
        self.sync_filter_combo.addItems(["All Files", "Images Only", "Videos Only", "Documents Only"])
        self.sync_filter_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        mode_layout.addWidget(self.sync_filter_combo)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)
        
        # Buttons
        btn_lay = QHBoxLayout()
        self.btn_start_sync = QPushButton("Start Scan")
        self.btn_start_sync.setObjectName("PrimaryButton")
        self.btn_start_sync.setIcon(qta.icon('fa5s.play', color='white'))
        self.btn_start_sync.clicked.connect(self.start_sync_scan)
        
        self.btn_export_sync = QPushButton("Export to CSV")
        self.btn_export_sync.setIcon(qta.icon('fa5s.file-csv', color='white'))
        self.btn_export_sync.clicked.connect(lambda: self.export_csv(True))
        self.btn_export_sync.setEnabled(False)
        
        btn_lay.addWidget(self.btn_start_sync)
        btn_lay.addWidget(self.btn_export_sync)
        btn_lay.addStretch()
        layout.addLayout(btn_lay)
        
        layout.addWidget(QLabel("Results:"))
        self.sync_results_layout = QVBoxLayout()
        self.sync_results_layout.setSpacing(10)
        self.sync_results_layout.addStretch()
        sync_results_container = QWidget()
        sync_results_container.setLayout(self.sync_results_layout)
        self.sync_scroll = QScrollArea()
        self.sync_scroll.setWidgetResizable(True)
        self.sync_scroll.setWidget(sync_results_container)
        self.sync_bulk_frame = QFrame()
        self.sync_bulk_frame.hide()
        bulk_lay = QHBoxLayout(self.sync_bulk_frame)
        bulk_lay.setContentsMargins(0, 0, 0, 0)
        bulk_lay.addWidget(QLabel("Bulk Action:"))
        btn_bk_new = QPushButton(" Keep Newest")
        btn_bk_new.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
        btn_bk_new.clicked.connect(lambda: self.bulk_smart_delete_sync("newest"))
        btn_bk_old = QPushButton(" Keep Oldest")
        btn_bk_old.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
        btn_bk_old.clicked.connect(lambda: self.bulk_smart_delete_sync("oldest"))
        btn_bk_lar = QPushButton(" Keep Largest")
        btn_bk_lar.setIcon(qta.icon('fa5s.expand', color='white'))
        btn_bk_lar.clicked.connect(lambda: self.bulk_smart_delete_sync("largest"))
        btn_bk_sho = QPushButton(" Keep Shortest")
        btn_bk_sho.setIcon(qta.icon('fa5s.compress-alt', color='white'))
        btn_bk_sho.clicked.connect(lambda: self.bulk_smart_delete_sync("shortest_name"))
        btn_bk_same_name_size = QPushButton(" Same Name & Size")
        btn_bk_same_name_size.setIcon(qta.icon('fa5s.equals', color='white'))
        btn_bk_same_name_size.setObjectName("DangerButton")
        btn_bk_same_name_size.setStyleSheet("background-color: #7b2fbe;")
        btn_bk_same_name_size.setToolTip("Bulk delete destination files where both filename AND file size match the source (keeps source)")
        btn_bk_same_name_size.clicked.connect(self.bulk_delete_same_name_size_sync)
        self.btn_bk_same_name_size = btn_bk_same_name_size
        bulk_lay.addWidget(btn_bk_new)
        bulk_lay.addWidget(btn_bk_old)
        bulk_lay.addWidget(btn_bk_lar)
        bulk_lay.addWidget(btn_bk_sho)
        bulk_lay.addWidget(btn_bk_same_name_size)
        bulk_lay.addStretch()
        layout.addWidget(self.sync_bulk_frame)
        
        layout.addWidget(self.sync_scroll, stretch=2)
        
        return page
        
    def create_deep_clean_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        title = QLabel("Clean Single Folder")
        title.setObjectName("Title")
        desc = QLabel("Scan a single folder to find and remove any duplicate files hiding inside it.")
        desc.setObjectName("Subtitle")
        layout.addWidget(title)
        layout.addWidget(desc)
        
        deep_frame = QFrame()
        deep_layout = QHBoxLayout(deep_frame)
        deep_layout.setContentsMargins(0, 0, 0, 0)
        btn_pick_deep = QPushButton("Select Folder to Clean")
        btn_pick_deep.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_deep.clicked.connect(self.pick_deep_clean_path)
        self.lbl_deep = QLabel("Target: Not Selected")
        self.lbl_deep.setStyleSheet("font-style: italic; color: #aaaaaa;")
        deep_layout.addWidget(btn_pick_deep)
        deep_layout.addWidget(self.lbl_deep, stretch=1)
        layout.addWidget(deep_frame)
        
        # Scan Mode & Filter
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Scan Mode:"))
        self.deep_mode_combo = QComboBox()
        self.deep_mode_combo.addItems(["Exact Match", "Filename Match", "Visual Match (aHash - Fast)", "Visual Match (dHash - Accurate)", "Visual Match (pHash - High Accuracy)", "Visual Match (Strict - Screenshots)"])
        self.deep_mode_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        self.deep_mode_combo.currentIndexChanged.connect(self.show_visual_warning)
        mode_layout.addWidget(self.deep_mode_combo)
        
        mode_layout.addSpacing(20)
        mode_layout.addWidget(QLabel("File Type:"))
        self.deep_filter_combo = QComboBox()
        self.deep_filter_combo.addItems(["All Files", "Images Only", "Videos Only", "Documents Only"])
        self.deep_filter_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        mode_layout.addWidget(self.deep_filter_combo)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)
        
        btn_lay = QHBoxLayout()
        self.btn_start_deep = QPushButton("Start Deep Scan")
        self.btn_start_deep.setObjectName("PrimaryButton")
        self.btn_start_deep.setStyleSheet("background-color: #2e8b57;")
        self.btn_start_deep.setIcon(qta.icon('fa5s.play', color='white'))
        self.btn_start_deep.clicked.connect(self.start_deep_scan)
        
        self.btn_export_deep = QPushButton("Export to CSV")
        self.btn_export_deep.setIcon(qta.icon('fa5s.file-csv', color='white'))
        self.btn_export_deep.clicked.connect(lambda: self.export_csv(False))
        self.btn_export_deep.setEnabled(False)
        
        btn_lay.addWidget(self.btn_start_deep)
        btn_lay.addWidget(self.btn_export_deep)
        btn_lay.addStretch()
        layout.addLayout(btn_lay)
        
        layout.addWidget(QLabel("Results:"))
        self.deep_results_layout = QVBoxLayout()
        self.deep_results_layout.setSpacing(15)
        self.deep_results_layout.addStretch()
        deep_results_container = QWidget()
        deep_results_container.setLayout(self.deep_results_layout)
        self.deep_scroll = QScrollArea()
        self.deep_scroll.setWidgetResizable(True)
        self.deep_scroll.setWidget(deep_results_container)
        self.deep_bulk_frame = QFrame()
        self.deep_bulk_frame.hide()
        dbulk_lay = QHBoxLayout(self.deep_bulk_frame)
        dbulk_lay.setContentsMargins(0, 0, 0, 0)
        dbulk_lay.addWidget(QLabel("Bulk Action:"))
        btn_dbk_new = QPushButton(" Keep Newest")
        btn_dbk_new.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
        btn_dbk_new.clicked.connect(lambda: self.bulk_smart_delete_deep("newest"))
        btn_dbk_old = QPushButton(" Keep Oldest")
        btn_dbk_old.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
        btn_dbk_old.clicked.connect(lambda: self.bulk_smart_delete_deep("oldest"))
        btn_dbk_lar = QPushButton(" Keep Largest")
        btn_dbk_lar.setIcon(qta.icon('fa5s.expand', color='white'))
        btn_dbk_lar.clicked.connect(lambda: self.bulk_smart_delete_deep("largest"))
        btn_dbk_sho = QPushButton(" Keep Shortest")
        btn_dbk_sho.setIcon(qta.icon('fa5s.compress-alt', color='white'))
        btn_dbk_sho.clicked.connect(lambda: self.bulk_smart_delete_deep("shortest_name"))
        dbulk_lay.addWidget(btn_dbk_new)
        dbulk_lay.addWidget(btn_dbk_old)
        dbulk_lay.addWidget(btn_dbk_lar)
        dbulk_lay.addWidget(btn_dbk_sho)
        dbulk_lay.addStretch()
        layout.addWidget(self.deep_bulk_frame)
        
        layout.addWidget(self.deep_scroll, stretch=2)
        
        return page

    def create_empty_clean_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)
        
        title = QLabel("Clean Empty Folders")
        title.setObjectName("Title")
        desc = QLabel("Scan and safely remove any folders that contain absolutely no files.")
        desc.setObjectName("Subtitle")
        layout.addWidget(title)
        layout.addWidget(desc)
        
        empty_frame = QFrame()
        empty_layout = QHBoxLayout(empty_frame)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        btn_pick_empty = QPushButton("Select Target Folder")
        btn_pick_empty.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_empty.clicked.connect(self.pick_empty_clean_path)
        self.lbl_empty = QLabel("Target: Not Selected")
        self.lbl_empty.setStyleSheet("font-style: italic; color: #aaaaaa;")
        empty_layout.addWidget(btn_pick_empty)
        empty_layout.addWidget(self.lbl_empty, stretch=1)
        layout.addWidget(empty_frame)
        
        self.btn_start_empty = QPushButton("Sweep Empty Folders")
        self.btn_start_empty.setObjectName("PrimaryButton")
        self.btn_start_empty.setStyleSheet("background-color: #2e8b57;")
        self.btn_start_empty.setIcon(qta.icon('fa5s.play', color='white'))
        self.btn_start_empty.clicked.connect(self.start_empty_scan)
        layout.addWidget(self.btn_start_empty, alignment=Qt.AlignLeft)
        
        layout.addWidget(QLabel("Removed Folders:"))
        self.empty_results_layout = QVBoxLayout()
        self.empty_results_layout.setSpacing(5)
        self.empty_results_layout.addStretch()
        empty_results_container = QWidget()
        empty_results_container.setLayout(self.empty_results_layout)
        self.empty_scroll = QScrollArea()
        self.empty_scroll.setWidgetResizable(True)
        self.empty_scroll.setWidget(empty_results_container)
        layout.addWidget(self.empty_scroll, stretch=2)
        
        return page

    def show_visual_warning(self, index):
        if index >= 2:
            QMessageBox.warning(self, "Performance Warning", "Visual Match algorithms analyze the actual pixels of your images.\n\nThis is highly CPU-intensive and may take significantly longer than an Exact Match scan. pHash and dHash are slower than aHash.")

    def is_scan_running(self):
        return hasattr(self, 'worker') and self.worker.isRunning()

    def clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            elif item.layout():
                self.clear_layout(item.layout())

    def create_thumbnail(self, path: str, size: int = 50) -> QLabel:
        lbl = HoverImageLabel(path, original_size=size, zoom_size=300)
        lbl.setFixedSize(size, size)
        lbl.setStyleSheet("background-color: #2a2a2a; border-radius: 4px; border: 1px solid #444;")
        lbl.setAlignment(Qt.AlignCenter)
        
        ext = os.path.splitext(path)[1].lower()
        if ext in ['.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp']:
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                lbl.setPixmap(pixmap.scaled(size - 4, size - 4, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return lbl
        icon = qta.icon('fa5s.file-alt', color='#777777')
        lbl.setPixmap(icon.pixmap(size // 2, size // 2))
        return lbl

    def pick_source(self):
        path = QFileDialog.getExistingDirectory(self, "Select Source Directory", self.last_dir)
        if path:
            path = os.path.normpath(path)
            self.last_dir = path
            self.source_path = path
            self.lbl_source.setText(f"Master: {path}")
            self.lbl_source.setStyleSheet("color: #ffffff;")
            
    def pick_dest(self):
        path = QFileDialog.getExistingDirectory(self, "Select Target Directory", self.last_dir)
        if path:
            path = os.path.normpath(path)
            self.last_dir = path
            self.dest_paths = [path]
            self.lbl_dest.setText(f"Target: {path}")
            self.lbl_dest.setStyleSheet("color: #ffffff;")
            
    def pick_deep_clean_path(self):
        path = QFileDialog.getExistingDirectory(self, "Select Target Directory", self.last_dir)
        if path:
            path = os.path.normpath(path)
            self.last_dir = path
            self.deep_clean_paths = [path]
            self.lbl_deep.setText(f"Target: {path}")
            self.lbl_deep.setStyleSheet("color: #ffffff;")
            
    def pick_empty_clean_path(self):
        path = QFileDialog.getExistingDirectory(self, "Select Target Directory", self.last_dir)
        if path:
            path = os.path.normpath(path)
            self.last_dir = path
            self.empty_clean_path = path
            self.lbl_empty.setText(f"Target: {path}")
            self.lbl_empty.setStyleSheet("color: #ffffff;")

    def start_sync_scan(self):
        if self.is_scan_running():
            QMessageBox.warning(self, "Scan in Progress", "A scan is already running. Please wait for it to finish before starting a new one.")
            return
            
        if not self.source_path:
            QMessageBox.warning(self, "Input Error", "Please select a master folder!")
            return
            
        self.btn_start_sync.setEnabled(False)
        self.btn_start_sync.setText("Scanning...")
        self.btn_export_sync.setEnabled(False)
        self.btn_sync.setIcon(qta.icon('fa5s.sync-alt', color='white', animation=qta.Spin(self.btn_sync)))
        self.clear_layout(self.sync_results_layout)
        self.sync_results_layout.addStretch()
        
        self.progress_frame.show()
        self.progress_bar.setValue(0)
        self.lbl_progress_status.setText("Initializing...")
        
        mode_text = self.sync_mode_combo.currentText()
        scan_mode = "exact"
        if mode_text == "Filename Match": scan_mode = "filename"
        elif mode_text == "Visual Match (aHash - Fast)": scan_mode = "visual_ahash"
        elif mode_text == "Visual Match (dHash - Accurate)": scan_mode = "visual_dhash"
        elif mode_text == "Visual Match (pHash - High Accuracy)": scan_mode = "visual_phash"
        elif mode_text == "Visual Match (Strict - Screenshots)": scan_mode = "visual_strict_phash"
        
        filters = self.get_file_extensions_from_filter(self.sync_filter_combo)
        
        self._scan_cancelled = False
        self.engine.reset_cancel()
        self.worker = WorkerThread(self.engine.source_sync_scan, self.source_path, self.dest_paths, ignore_list=['windows', '$recycle.bin', 'program files'], scan_mode=scan_mode, allowed_extensions=filters)
        self.engine.progress_callback = self.worker.progress_signal.emit
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.display_sync_results)
        self.worker.start()
        
    def update_progress(self, current, total, status_msg):
        self.progress_bar.setMaximum(total if total > 0 else 1)
        self.progress_bar.setValue(current)
        self.lbl_progress_status.setText(status_msg)

    def display_sync_results(self, dups):
        self.progress_frame.hide()
        self.btn_start_sync.setEnabled(True)
        self.btn_start_sync.setText("Start Scan")
        self.btn_sync.setIcon(qta.icon('fa5s.sync-alt', color='white'))
        
        if getattr(self, '_scan_cancelled', False):
            self._scan_cancelled = False
            QMessageBox.information(self, "Scan Cancelled", "The scan was cancelled successfully.")
            return
        
        self.btn_export_sync.setEnabled(len(dups) > 0)
        self.sync_results_data = dups
        
        stretch_item = self.sync_results_layout.takeAt(self.sync_results_layout.count() - 1)
        
        if not dups:
            lbl = QLabel("No duplicates found.")
            lbl.setAlignment(Qt.AlignCenter)
            self.sync_results_layout.addWidget(lbl)
            self.sync_bulk_frame.hide()
        else:
            self.sync_bulk_frame.show()
            import datetime
            # Track pairs that share both name and size for the purple bulk button
            self._same_name_size_pairs = []
            for src_path, dest_path in dups:
                card = QFrame()
                card.setObjectName("Card")
                main_card_layout = QVBoxLayout(card)
                main_card_layout.setContentsMargins(15, 10, 15, 10)
                main_card_layout.setSpacing(10)

                # ── Determine size equality ─────────────────────────────
                try:
                    src_bytes  = os.path.getsize(src_path)
                    dest_bytes = os.path.getsize(dest_path)
                    same_size  = (src_bytes == dest_bytes)
                    src_size   = format_size(src_bytes)
                    dest_size  = format_size(dest_bytes)
                    src_mtime  = datetime.datetime.fromtimestamp(os.path.getmtime(src_path)).strftime('%Y-%m-%d %H:%M')
                    dest_mtime = datetime.datetime.fromtimestamp(os.path.getmtime(dest_path)).strftime('%Y-%m-%d %H:%M')
                except Exception:
                    same_size  = False
                    src_size   = dest_size  = "Unknown"
                    src_mtime  = dest_mtime = "Unknown"

                # Check same name too (for the bulk button tracking)
                src_name  = os.path.basename(src_path)
                dest_name = os.path.basename(dest_path)
                if same_size and src_name == dest_name:
                    self._same_name_size_pairs.append((src_path, dest_path))

                header = QFrame()
                header.setObjectName("CardHeader")
                header_layout = QHBoxLayout(header)
                header_layout.setContentsMargins(0, 0, 0, 0)

                thumb = self.create_thumbnail(src_path, 40)
                header_layout.addWidget(thumb)

                # ── Same-size badge ─────────────────────────────────────
                if same_size:
                    badge = QLabel()
                    badge.setPixmap(qta.icon('fa5s.equals', color='#f0c040').pixmap(16, 16))
                    badge.setToolTip("Both files have the same size")
                    badge.setStyleSheet(
                        "background-color: #3a2e00; border: 1px solid #f0c040; "
                        "border-radius: 4px; padding: 2px 5px;"
                    )
                    badge.setFixedHeight(22)
                    # Also add a text label next to it
                    badge_text = QLabel("Same Size")
                    badge_text.setStyleSheet(
                        "color: #f0c040; font-size: 11px; font-weight: bold; "
                        "background-color: #3a2e00; border: 1px solid #f0c040; "
                        "border-radius: 4px; padding: 2px 6px;"
                    )
                    badge_text.setFixedHeight(22)
                    header_layout.addWidget(badge)
                    header_layout.addWidget(badge_text)

                btn_keep_newest = QPushButton(" Newest")
                btn_keep_newest.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
                btn_keep_newest.clicked.connect(lambda checked=False, g=[src_path, dest_path], c=card: self.smart_delete(g, "newest", c))

                btn_keep_oldest = QPushButton(" Oldest")
                btn_keep_oldest.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
                btn_keep_oldest.clicked.connect(lambda checked=False, g=[src_path, dest_path], c=card: self.smart_delete(g, "oldest", c))

                btn_keep_largest = QPushButton(" Largest")
                btn_keep_largest.setIcon(qta.icon('fa5s.expand', color='white'))
                btn_keep_largest.clicked.connect(lambda checked=False, g=[src_path, dest_path], c=card: self.smart_delete(g, "largest", c))

                btn_keep_shortest = QPushButton(" Shortest")
                btn_keep_shortest.setIcon(qta.icon('fa5s.compress-alt', color='white'))
                btn_keep_shortest.clicked.connect(lambda checked=False, g=[src_path, dest_path], c=card: self.smart_delete(g, "shortest_name", c))

                header_layout.addStretch()
                header_layout.addWidget(btn_keep_newest)
                header_layout.addWidget(btn_keep_oldest)
                header_layout.addWidget(btn_keep_largest)
                header_layout.addWidget(btn_keep_shortest)

                main_card_layout.addWidget(header)

                # ── Source Row ─────────────────────────────────────────
                src_row = QHBoxLayout()
                lbl_src = QLabel(f"<b>Source:</b> {src_path}<br><span style='color:#aaaaaa; font-size:11px;'>Size: {src_size} | Modified: {src_mtime}</span>")
                lbl_src.setWordWrap(True)
                lbl_src.setStyleSheet("font-size: 13px;")
                src_row.addWidget(lbl_src, stretch=1)

                btn_preview_src = QPushButton()
                btn_preview_src.setObjectName("PrimaryButton")
                btn_preview_src.setStyleSheet("background-color: #d15000;")
                btn_preview_src.setFixedSize(30, 30)
                btn_preview_src.setIcon(qta.icon('fa5s.eye', color='white'))
                btn_preview_src.setToolTip("Preview Source File")
                btn_preview_src.clicked.connect(lambda checked=False, p=src_path: os.startfile(p))

                btn_del_src = QPushButton()
                btn_del_src.setObjectName("DangerButton")
                btn_del_src.setFixedSize(30, 30)
                btn_del_src.setIcon(qta.icon('fa5s.trash-alt', color='white'))
                btn_del_src.setToolTip("Cleanup Source")
                btn_del_src.clicked.connect(lambda checked=False, p=src_path, c=card: self.delete_file(p, c))

                src_row.addWidget(btn_preview_src)
                src_row.addWidget(btn_del_src)
                main_card_layout.addLayout(src_row)

                # ── Dest Row ───────────────────────────────────────────
                dest_row = QHBoxLayout()
                lbl_dest = QLabel(f"<b>Dest:</b> {dest_path}<br><span style='color:#aaaaaa; font-size:11px;'>Size: {dest_size} | Modified: {dest_mtime}</span>")
                lbl_dest.setWordWrap(True)
                lbl_dest.setStyleSheet("font-size: 13px;")
                dest_row.addWidget(lbl_dest, stretch=1)

                btn_preview_dest = QPushButton()
                btn_preview_dest.setObjectName("PrimaryButton")
                btn_preview_dest.setFixedSize(30, 30)
                btn_preview_dest.setIcon(qta.icon('fa5s.eye', color='white'))
                btn_preview_dest.setToolTip("Preview Destination File")
                btn_preview_dest.clicked.connect(lambda checked=False, p=dest_path: os.startfile(p))

                btn_del_dest = QPushButton()
                btn_del_dest.setObjectName("DangerButton")
                btn_del_dest.setStyleSheet("background-color: #d15000;")
                btn_del_dest.setFixedSize(30, 30)
                btn_del_dest.setIcon(qta.icon('fa5s.trash-alt', color='white'))
                btn_del_dest.setToolTip("Cleanup Destination")
                btn_del_dest.clicked.connect(lambda checked=False, p=dest_path, c=card: self.delete_file(p, c))

                dest_row.addWidget(btn_preview_dest)
                dest_row.addWidget(btn_del_dest)
                main_card_layout.addLayout(dest_row)

                self.sync_results_layout.addWidget(card)

            # Show / hide the purple bulk button depending on matches found
            has_same = bool(getattr(self, '_same_name_size_pairs', []))
            self.btn_bk_same_name_size.setVisible(has_same)

        self.sync_results_layout.addStretch()
        
    def start_deep_scan(self):
        if self.is_scan_running():
            QMessageBox.warning(self, "Scan in Progress", "A scan is already running. Please wait for it to finish before starting a new one.")
            return
            
        if not self.deep_clean_paths:
            QMessageBox.warning(self, "Input Error", "Please add at least one folder!")
            return
            
        self.btn_start_deep.setEnabled(False)
        self.btn_start_deep.setText("Scanning...")
        self.btn_export_deep.setEnabled(False)
        self.btn_deep.setIcon(qta.icon('fa5s.broom', color='white', animation=SweepAnimation(self.btn_deep)))
        self.clear_layout(self.deep_results_layout)
        self.deep_results_layout.addStretch()
        
        self.progress_frame.show()
        self.progress_bar.setValue(0)
        self.lbl_progress_status.setText("Initializing...")
        
        mode_text = self.deep_mode_combo.currentText()
        scan_mode = "exact"
        if mode_text == "Filename Match": scan_mode = "filename"
        elif mode_text == "Visual Match (aHash - Fast)": scan_mode = "visual_ahash"
        elif mode_text == "Visual Match (dHash - Accurate)": scan_mode = "visual_dhash"
        elif mode_text == "Visual Match (pHash - High Accuracy)": scan_mode = "visual_phash"
        elif mode_text == "Visual Match (Strict - Screenshots)": scan_mode = "visual_strict_phash"
        
        filters = self.get_file_extensions_from_filter(self.deep_filter_combo)
        
        self._scan_cancelled = False
        self.engine.reset_cancel()
        self.worker = WorkerThread(self.run_deep_scan_logic, scan_mode, filters)
        self.engine.progress_callback = self.worker.progress_signal.emit
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.display_deep_results)
        self.worker.start()
        
    def run_deep_scan_logic(self, scan_mode, filters):
        size_map = self.engine.scan_folders(self.deep_clean_paths, ignore_list=['windows', '$recycle.bin', 'program files'], scan_mode=scan_mode, allowed_extensions=filters)
        return self.engine.find_duplicates(size_map, scan_mode=scan_mode)
        
    def display_deep_results(self, groups):
        self.progress_frame.hide()
        self.btn_start_deep.setEnabled(True)
        self.btn_start_deep.setText("Start Deep Scan")
        self.btn_deep.setIcon(qta.icon('fa5s.broom', color='white'))
        
        if getattr(self, '_scan_cancelled', False):
            self._scan_cancelled = False
            QMessageBox.information(self, "Scan Cancelled", "The scan was cancelled successfully.")
            return
        
        self.btn_export_deep.setEnabled(len(groups) > 0)
        self.deep_results_data = groups
        
        stretch_item = self.deep_results_layout.takeAt(self.deep_results_layout.count() - 1)
        
        if not groups:
            lbl = QLabel("No duplicates found.")
            lbl.setAlignment(Qt.AlignCenter)
            self.deep_results_layout.addWidget(lbl)
            self.deep_bulk_frame.hide()
        else:
            self.deep_bulk_frame.show()
            for group in groups:
                card = QFrame()
                card.setObjectName("Card")
                card_layout = QVBoxLayout(card)
                card_layout.setContentsMargins(0, 0, 0, 0)
                card_layout.setSpacing(0)
                
                header = QFrame()
                header.setObjectName("CardHeader")
                header_layout = QHBoxLayout(header)
                header_layout.setContentsMargins(15, 10, 15, 10)
                
                thumb = self.create_thumbnail(group[0], 40)
                header_layout.addWidget(thumb)
                
                lbl_group = QLabel(f"Group: {os.path.basename(group[0])}")
                lbl_group.setStyleSheet("font-weight: bold; font-size: 14px;")
                
                # Smart rules
                btn_keep_newest = QPushButton(" Newest")
                btn_keep_newest.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
                btn_keep_newest.clicked.connect(lambda checked=False, g=group, c=card: self.smart_delete(g, "newest", c))
                
                btn_keep_oldest = QPushButton(" Oldest")
                btn_keep_oldest.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
                btn_keep_oldest.clicked.connect(lambda checked=False, g=group, c=card: self.smart_delete(g, "oldest", c))
                
                btn_keep_largest = QPushButton(" Largest")
                btn_keep_largest.setIcon(qta.icon('fa5s.expand', color='white'))
                btn_keep_largest.clicked.connect(lambda checked=False, g=group, c=card: self.smart_delete(g, "largest", c))
                
                btn_keep_shortest = QPushButton(" Shortest")
                btn_keep_shortest.setIcon(qta.icon('fa5s.compress-alt', color='white'))
                btn_keep_shortest.clicked.connect(lambda checked=False, g=group, c=card: self.smart_delete(g, "shortest_name", c))
                
                header_layout.addWidget(lbl_group, stretch=1)
                header_layout.addWidget(btn_keep_newest)
                header_layout.addWidget(btn_keep_oldest)
                header_layout.addWidget(btn_keep_largest)
                header_layout.addWidget(btn_keep_shortest)
                
                card_layout.addWidget(header)
                
                items_frame = QFrame()
                items_layout = QVBoxLayout(items_frame)
                items_layout.setContentsMargins(15, 10, 15, 10)
                
                import datetime
                for path in group:
                    row = QWidget()
                    row_layout = QHBoxLayout(row)
                    row_layout.setContentsMargins(0, 0, 0, 0)
                    
                    try:
                        f_size = format_size(os.path.getsize(path))
                        f_mtime = datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d %H:%M')
                    except Exception:
                        f_size = "Unknown"
                        f_mtime = "Unknown"
                        
                    lbl_path = QLabel(f"<b>{path}</b><br><span style='color:#aaaaaa; font-size:11px;'>Size: {f_size} | Modified: {f_mtime}</span>")
                    lbl_path.setWordWrap(True)
                    lbl_path.setStyleSheet("font-size: 12px; color: #dddddd;")
                    
                    btn_preview = QPushButton()
                    btn_preview.setObjectName("PrimaryButton")
                    btn_preview.setFixedSize(30, 30)
                    btn_preview.setIcon(qta.icon('fa5s.eye', color='white'))
                    btn_preview.clicked.connect(lambda checked=False, p=path: os.startfile(p))
                    
                    btn_del = QPushButton()
                    btn_del.setObjectName("DangerButton")
                    btn_del.setFixedSize(30, 30)
                    btn_del.setIcon(qta.icon('fa5s.times', color='white'))
                    btn_del.clicked.connect(lambda checked=False, p=path, r=row, l=items_layout, c=card: self.delete_deep_file(p, r, l, c))
                    
                    row_layout.addWidget(lbl_path, stretch=1)
                    row_layout.addWidget(btn_preview)
                    row_layout.addWidget(btn_del)
                    items_layout.addWidget(row)
                    
                card_layout.addWidget(items_frame)
                self.deep_results_layout.addWidget(card)
                
        self.deep_results_layout.addStretch()

    def start_empty_scan(self):
        if self.is_scan_running():
            QMessageBox.warning(self, "Scan in Progress", "A scan is already running. Please wait for it to finish before starting a new one.")
            return
            
        if not self.empty_clean_path:
            QMessageBox.warning(self, "Input Error", "Please select a target folder!")
            return
            
        self.btn_start_empty.setEnabled(False)
        self.btn_start_empty.setText("Sweeping...")
        self.clear_layout(self.empty_results_layout)
        self.empty_results_layout.addStretch()
        
        self.worker = WorkerThread(self.engine.clean_empty_folders, self.empty_clean_path)
        self.worker.finished_signal.connect(self.display_empty_results)
        self.worker.start()

    def display_empty_results(self, removed_folders):
        self.btn_start_empty.setEnabled(True)
        self.btn_start_empty.setText("Sweep Empty Folders")
        
        stretch_item = self.empty_results_layout.takeAt(self.empty_results_layout.count() - 1)
        
        if not removed_folders:
            lbl = QLabel("No empty folders found.")
            lbl.setAlignment(Qt.AlignCenter)
            self.empty_results_layout.addWidget(lbl)
        else:
            QMessageBox.information(self, "Sweep Complete", f"Successfully removed {len(removed_folders)} empty folders!")
            for path in removed_folders:
                lbl = QLabel(f"Removed: {path}")
                lbl.setStyleSheet("color: #2ecc71; font-family: monospace;")
                self.empty_results_layout.addWidget(lbl)
                
        self.empty_results_layout.addStretch()

    def delete_file(self, path, widget_to_remove):
        action, qdir = self.get_cleanup_action()
        if not action:
            return

        # Instant visual feedback — hide immediately so the UI never freezes
        widget_to_remove.hide()

        # Run the actual file-system operation off the main thread
        def _do():
            return safe_delete(path, action, qdir)

        w = WorkerThread(_do)

        def _done(success):
            if success:
                widget_to_remove.deleteLater()
            else:
                widget_to_remove.show()  # restore if deletion failed
                QMessageBox.critical(self, "Error", f"Failed to cleanup {path}")

        w.finished_signal.connect(_done)
        w.start()
        # Keep a reference so Python GC doesn't collect the thread
        self._delete_workers = getattr(self, '_delete_workers', [])
        self._delete_workers.append(w)
        w.finished.connect(lambda: self._delete_workers.remove(w) if w in self._delete_workers else None)

    def delete_deep_file(self, path, row_widget, items_layout, card_widget):
        action, qdir = self.get_cleanup_action()
        if not action:
            return

        # Instant visual feedback
        row_widget.hide()

        def _do():
            return safe_delete(path, action, qdir)

        w = WorkerThread(_do)

        def _done(success):
            if success:
                items_layout.removeWidget(row_widget)
                row_widget.deleteLater()
                # If only the stretch spacer remains, the card is empty — remove it
                if items_layout.count() <= 1:
                    card_widget.deleteLater()
            else:
                row_widget.show()
                QMessageBox.critical(self, "Error", f"Failed to cleanup {path}")

        w.finished_signal.connect(_done)
        w.start()
        self._delete_workers = getattr(self, '_delete_workers', [])
        self._delete_workers.append(w)
        w.finished.connect(lambda: self._delete_workers.remove(w) if w in self._delete_workers else None)

    def execute_smart_rule(self, group, criteria):
        action, qdir = self.get_cleanup_action()
        if not action: return False
        try:
            if criteria == "newest":
                sorted_group = sorted(group, key=lambda x: os.path.getmtime(x), reverse=True)
            elif criteria == "oldest":
                sorted_group = sorted(group, key=lambda x: os.path.getmtime(x), reverse=False)
            elif criteria == "largest":
                sorted_group = sorted(group, key=lambda x: os.path.getsize(x), reverse=True)
            elif criteria == "shortest_name":
                sorted_group = sorted(group, key=lambda x: len(os.path.basename(x)), reverse=False)
                
            keep = sorted_group[0]
            success = True
            for p in group:
                if p != keep:
                    if not safe_delete(p, action, qdir):
                        success = False
            return success
        except Exception:
            return False

    def smart_delete(self, group, criteria, card_widget):
        action, qdir = self.get_cleanup_action()
        if not action:
            return

        # Disable the card immediately so buttons can't be double-clicked
        card_widget.setEnabled(False)
        card_widget.setStyleSheet(card_widget.styleSheet() + "opacity: 0.4;")

        def _do():
            return self.execute_smart_rule(group, criteria)

        w = WorkerThread(_do)

        def _done(success):
            if success:
                card_widget.hide()
                # Defer the actual memory release to keep the layout shift smooth
                QTimer.singleShot(50, card_widget.deleteLater)
                QMessageBox.information(self, "Smart Clean", "Cleaned group successfully.")
            else:
                card_widget.setEnabled(True)
                card_widget.setStyleSheet(card_widget.styleSheet().replace("opacity: 0.4;", ""))
                QMessageBox.warning(self, "Partial Success", "Some files could not be processed.")

        w.finished_signal.connect(_done)
        w.start()
        self._delete_workers = getattr(self, '_delete_workers', [])
        self._delete_workers.append(w)
        w.finished.connect(lambda: self._delete_workers.remove(w) if w in self._delete_workers else None)

    def bulk_smart_delete_sync(self, criteria):
        if not hasattr(self, 'sync_results_data') or not self.sync_results_data: return
        action, qdir = self.get_cleanup_action()
        if not action: return

        success_count = 0
        for src, dest in self.sync_results_data:
            if self.execute_smart_rule([src, dest], criteria):
                success_count += 1

        QMessageBox.information(self, "Bulk Clean Complete", f"Successfully cleaned {success_count} out of {len(self.sync_results_data)} pairs.")
        self.clear_layout(self.sync_results_layout)
        self.sync_results_layout.addStretch()
        self.sync_results_data = []
        self._same_name_size_pairs = []
        self.btn_export_sync.setEnabled(False)
        self.sync_bulk_frame.hide()

    def bulk_delete_same_name_size_sync(self):
        """Delete the destination file for every pair that shares both filename and byte size."""
        pairs = getattr(self, '_same_name_size_pairs', [])
        if not pairs:
            QMessageBox.information(self, "Nothing to do", "No pairs with matching name AND size were found.")
            return

        action, qdir = self.get_cleanup_action()
        if not action:
            return

        reply = QMessageBox.question(
            self, "Confirm Bulk Delete",
            f"{len(pairs)} destination file(s) share both the same name and same size as the source.\n\n"
            f"This will DELETE the destination copy and keep the source.\n\nContinue?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        success_count = 0
        for src_path, dest_path in pairs:
            if safe_delete(dest_path, action, qdir):
                success_count += 1

        QMessageBox.information(
            self, "Done",
            f"Deleted {success_count} of {len(pairs)} destination file(s) that matched by name and size."
        )
        self.clear_layout(self.sync_results_layout)
        self.sync_results_layout.addStretch()
        self.sync_results_data = []
        self._same_name_size_pairs = []
        self.btn_export_sync.setEnabled(False)
        self.sync_bulk_frame.hide()

    def bulk_smart_delete_deep(self, criteria):
        if not hasattr(self, 'deep_results_data') or not self.deep_results_data: return
        action, qdir = self.get_cleanup_action()
        if not action: return
        
        success_count = 0
        for group in self.deep_results_data:
            if self.execute_smart_rule(group, criteria):
                success_count += 1
                
        QMessageBox.information(self, "Bulk Clean Complete", f"Successfully cleaned {success_count} out of {len(self.deep_results_data)} groups.")
        self.clear_layout(self.deep_results_layout)
        self.deep_results_layout.addStretch()
        self.deep_results_data = []
        self.btn_export_deep.setEnabled(False)
        self.deep_bulk_frame.hide()

    # ══════════════════════════════════════════════════════════════════
    # COMPARE SUBFOLDERS — page, picker, engine wiring, display
    # ══════════════════════════════════════════════════════════════════

    def create_subfolder_compare_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        title = QLabel("Compare Subfolders")
        title.setObjectName("Title")
        desc = QLabel(
            "Pick a parent folder. The tool scans all its immediate subfolders and "
            "reports files that are duplicated across two or more of them."
        )
        desc.setObjectName("Subtitle")
        desc.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(desc)

        # Folder picker row
        folder_frame = QFrame()
        folder_lay = QHBoxLayout(folder_frame)
        folder_lay.setContentsMargins(0, 0, 0, 0)
        btn_pick_sf = QPushButton("Select Parent Folder")
        btn_pick_sf.setIcon(qta.icon('fa5s.folder-open', color='white'))
        btn_pick_sf.clicked.connect(self.pick_subfolder_root)
        self.lbl_subfolder_root = QLabel("Folder: Not Selected")
        self.lbl_subfolder_root.setStyleSheet("font-style: italic; color: #aaaaaa;")
        folder_lay.addWidget(btn_pick_sf)
        folder_lay.addWidget(self.lbl_subfolder_root, stretch=1)
        layout.addWidget(folder_frame)

        # Subfolder count info label
        self.lbl_subfolder_info = QLabel("")
        self.lbl_subfolder_info.setStyleSheet("color: #aaaaaa; font-size: 12px;")
        layout.addWidget(self.lbl_subfolder_info)

        # Scan Mode & Filter row
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Scan Mode:"))
        self.subfolder_mode_combo = QComboBox()
        self.subfolder_mode_combo.addItems([
            "Exact Match", "Filename Match",
            "Visual Match (aHash - Fast)", "Visual Match (dHash - Accurate)",
            "Visual Match (pHash - High Accuracy)", "Visual Match (Strict - Screenshots)",
        ])
        self.subfolder_mode_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        self.subfolder_mode_combo.currentIndexChanged.connect(self.show_visual_warning)
        mode_layout.addWidget(self.subfolder_mode_combo)

        mode_layout.addSpacing(20)
        mode_layout.addWidget(QLabel("File Type:"))
        self.subfolder_filter_combo = QComboBox()
        self.subfolder_filter_combo.addItems(["All Files", "Images Only", "Videos Only", "Documents Only"])
        self.subfolder_filter_combo.setStyleSheet("padding: 5px; background-color: #333; color: white;")
        mode_layout.addWidget(self.subfolder_filter_combo)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)

        # Action buttons
        btn_lay = QHBoxLayout()
        self.btn_start_subfolder = QPushButton("Start Scan")
        self.btn_start_subfolder.setObjectName("PrimaryButton")
        self.btn_start_subfolder.setStyleSheet("background-color: #2e8b57;")
        self.btn_start_subfolder.setIcon(qta.icon('fa5s.play', color='white'))
        self.btn_start_subfolder.clicked.connect(self.start_subfolder_scan)

        self.btn_export_subfolder = QPushButton("Export to CSV")
        self.btn_export_subfolder.setIcon(qta.icon('fa5s.file-csv', color='white'))
        self.btn_export_subfolder.clicked.connect(self.export_csv_subfolder)
        self.btn_export_subfolder.setEnabled(False)

        btn_lay.addWidget(self.btn_start_subfolder)
        btn_lay.addWidget(self.btn_export_subfolder)
        btn_lay.addStretch()
        layout.addLayout(btn_lay)

        layout.addWidget(QLabel("Results:"))

        # Bulk action bar
        self.sf_bulk_frame = QFrame()
        self.sf_bulk_frame.hide()
        sf_bulk_lay = QHBoxLayout(self.sf_bulk_frame)
        sf_bulk_lay.setContentsMargins(0, 0, 0, 0)
        sf_bulk_lay.addWidget(QLabel("Bulk Action:"))
        btn_sfbk_new = QPushButton(" Keep Newest")
        btn_sfbk_new.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
        btn_sfbk_new.clicked.connect(lambda: self.bulk_smart_delete_subfolder("newest"))
        btn_sfbk_old = QPushButton(" Keep Oldest")
        btn_sfbk_old.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
        btn_sfbk_old.clicked.connect(lambda: self.bulk_smart_delete_subfolder("oldest"))
        btn_sfbk_lar = QPushButton(" Keep Largest")
        btn_sfbk_lar.setIcon(qta.icon('fa5s.expand', color='white'))
        btn_sfbk_lar.clicked.connect(lambda: self.bulk_smart_delete_subfolder("largest"))
        btn_sfbk_sho = QPushButton(" Keep Shortest")
        btn_sfbk_sho.setIcon(qta.icon('fa5s.compress-alt', color='white'))
        btn_sfbk_sho.clicked.connect(lambda: self.bulk_smart_delete_subfolder("shortest_name"))
        sf_bulk_lay.addWidget(btn_sfbk_new)
        sf_bulk_lay.addWidget(btn_sfbk_old)
        sf_bulk_lay.addWidget(btn_sfbk_lar)
        sf_bulk_lay.addWidget(btn_sfbk_sho)
        sf_bulk_lay.addStretch()
        layout.addWidget(self.sf_bulk_frame)

        # Scroll area
        self.subfolder_results_layout = QVBoxLayout()
        self.subfolder_results_layout.setSpacing(15)
        self.subfolder_results_layout.addStretch()
        sf_results_container = QWidget()
        sf_results_container.setLayout(self.subfolder_results_layout)
        self.sf_scroll = QScrollArea()
        self.sf_scroll.setWidgetResizable(True)
        self.sf_scroll.setWidget(sf_results_container)
        layout.addWidget(self.sf_scroll, stretch=2)

        return page

    # ── Picker ────────────────────────────────────────────────────────

    def pick_subfolder_root(self):
        path = QFileDialog.getExistingDirectory(self, "Select Parent Folder", self.last_dir)
        if not path:
            return
        path = os.path.normpath(path)
        self.last_dir = path
        self.subfolder_path = path
        self.lbl_subfolder_root.setText(f"Folder: {path}")
        self.lbl_subfolder_root.setStyleSheet("color: #ffffff;")
        try:
            subs = [d for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))]
            n = len(subs)
            if n >= 2:
                self.lbl_subfolder_info.setText(f"↳  {n} immediate subfolders detected — ready to scan.")
                self.lbl_subfolder_info.setStyleSheet("color: #2ecc71; font-size: 12px;")
            elif n == 1:
                self.lbl_subfolder_info.setText("⚠  Only 1 subfolder found — need at least 2 to compare.")
                self.lbl_subfolder_info.setStyleSheet("color: #e67e22; font-size: 12px;")
            else:
                self.lbl_subfolder_info.setText("⚠  No subfolders found inside this folder.")
                self.lbl_subfolder_info.setStyleSheet("color: #e74c3c; font-size: 12px;")
        except OSError:
            self.lbl_subfolder_info.setText("Could not read folder contents.")
            self.lbl_subfolder_info.setStyleSheet("color: #e74c3c; font-size: 12px;")

    # ── Start / finish ────────────────────────────────────────────────

    def start_subfolder_scan(self):
        if self.is_scan_running():
            QMessageBox.warning(self, "Scan in Progress",
                                "A scan is already running. Please wait for it to finish.")
            return
        if not self.subfolder_path:
            QMessageBox.warning(self, "Input Error", "Please select a parent folder!")
            return

        self.btn_start_subfolder.setEnabled(False)
        self.btn_start_subfolder.setText("Scanning...")
        self.btn_export_subfolder.setEnabled(False)
        self.btn_subfolder.setIcon(
            qta.icon('fa5s.layer-group', color='white', animation=SweepAnimation(self.btn_subfolder))
        )
        self.clear_layout(self.subfolder_results_layout)
        self.subfolder_results_layout.addStretch()

        self.progress_frame.show()
        self.progress_bar.setValue(0)
        self.lbl_progress_status.setText("Initializing...")

        mode_text = self.subfolder_mode_combo.currentText()
        scan_mode = "exact"
        if mode_text == "Filename Match":                          scan_mode = "filename"
        elif mode_text == "Visual Match (aHash - Fast)":          scan_mode = "visual_ahash"
        elif mode_text == "Visual Match (dHash - Accurate)":      scan_mode = "visual_dhash"
        elif mode_text == "Visual Match (pHash - High Accuracy)": scan_mode = "visual_phash"
        elif mode_text == "Visual Match (Strict - Screenshots)":  scan_mode = "visual_strict_phash"

        filters = self.get_file_extensions_from_filter(self.subfolder_filter_combo)

        self._scan_cancelled = False
        self.engine.reset_cancel()
        self.worker = WorkerThread(self._run_subfolder_scan_logic, scan_mode, filters)
        self.engine.progress_callback = self.worker.progress_signal.emit
        self.worker.progress_signal.connect(self.update_progress)
        self.worker.finished_signal.connect(self.display_subfolder_results)
        self.worker.start()

    def _run_subfolder_scan_logic(self, scan_mode, filters):
        """Scan every immediate subfolder and return groups duplicated across ≥2 of them."""
        ignore = ['windows', '$recycle.bin', 'program files']
        try:
            subfolders = sorted([
                os.path.join(self.subfolder_path, d)
                for d in os.listdir(self.subfolder_path)
                if os.path.isdir(os.path.join(self.subfolder_path, d))
                and d.lower() not in ignore
            ])
        except OSError:
            return []

        if len(subfolders) < 2:
            return []

        group_map = self.engine.scan_folders(
            subfolders,
            ignore_list=ignore,
            scan_mode=scan_mode,
            allowed_extensions=filters
        )
        all_groups = self.engine.find_duplicates(group_map, scan_mode=scan_mode)

        # Keep only groups whose files span at least 2 different immediate subfolders
        cross_groups = []
        norm_subs = [os.path.normpath(s) for s in subfolders]
        for group in all_groups:
            origins = set()
            for f in group:
                nf = os.path.normpath(f)
                for ns in norm_subs:
                    if nf.startswith(ns + os.sep) or nf == ns:
                        origins.add(ns)
                        break
            if len(origins) >= 2:
                cross_groups.append(group)

        return cross_groups

    # ── Helpers ───────────────────────────────────────────────────────

    def _get_immediate_subfolder_name(self, file_path):
        """Return the name of the immediate child folder of subfolder_path that contains file_path."""
        try:
            rel = os.path.relpath(file_path, self.subfolder_path)
            parts = rel.split(os.sep)
            return parts[0] if parts else "?"
        except ValueError:
            return "?"

    @staticmethod
    def _subfolder_badge_color(sf_name):
        palette = ['#2e86c1', '#17a589', '#7d3c98', '#c0392b', '#27ae60', '#e67e22', '#2c3e50', '#d4ac0d']
        return palette[hash(sf_name) % len(palette)]

    # ── Display ───────────────────────────────────────────────────────

    def display_subfolder_results(self, groups):
        import datetime

        self.progress_frame.hide()
        self.btn_start_subfolder.setEnabled(True)
        self.btn_start_subfolder.setText("Start Scan")
        self.btn_subfolder.setIcon(qta.icon('fa5s.layer-group', color='white'))

        if getattr(self, '_scan_cancelled', False):
            self._scan_cancelled = False
            QMessageBox.information(self, "Scan Cancelled", "The scan was cancelled successfully.")
            return

        self.subfolder_results_data = groups
        self.btn_export_subfolder.setEnabled(bool(groups))

        self.subfolder_results_layout.takeAt(self.subfolder_results_layout.count() - 1)

        if not groups:
            lbl = QLabel("No cross-subfolder duplicates found.")
            lbl.setAlignment(Qt.AlignCenter)
            self.subfolder_results_layout.addWidget(lbl)
            self.sf_bulk_frame.hide()
        else:
            self.sf_bulk_frame.show()
            for group in groups:
                card = QFrame()
                card.setObjectName("Card")
                card_layout = QVBoxLayout(card)
                card_layout.setContentsMargins(0, 0, 0, 0)
                card_layout.setSpacing(0)

                # Card header with filename + smart-rule buttons
                header = QFrame()
                header.setObjectName("CardHeader")
                hdr_lay = QHBoxLayout(header)
                hdr_lay.setContentsMargins(15, 10, 15, 10)

                thumb = self.create_thumbnail(group[0], 40)
                hdr_lay.addWidget(thumb)

                lbl_name = QLabel(f"Group: {os.path.basename(group[0])}")
                lbl_name.setStyleSheet("font-weight: bold; font-size: 14px;")

                btn_sf_new = QPushButton(" Newest")
                btn_sf_new.setIcon(qta.icon('fa5s.calendar-plus', color='white'))
                btn_sf_new.clicked.connect(
                    lambda checked=False, g=group, c=card: self.smart_delete(g, "newest", c))

                btn_sf_old = QPushButton(" Oldest")
                btn_sf_old.setIcon(qta.icon('fa5s.calendar-minus', color='white'))
                btn_sf_old.clicked.connect(
                    lambda checked=False, g=group, c=card: self.smart_delete(g, "oldest", c))

                btn_sf_lar = QPushButton(" Largest")
                btn_sf_lar.setIcon(qta.icon('fa5s.expand', color='white'))
                btn_sf_lar.clicked.connect(
                    lambda checked=False, g=group, c=card: self.smart_delete(g, "largest", c))

                btn_sf_sho = QPushButton(" Shortest")
                btn_sf_sho.setIcon(qta.icon('fa5s.compress-alt', color='white'))
                btn_sf_sho.clicked.connect(
                    lambda checked=False, g=group, c=card: self.smart_delete(g, "shortest_name", c))

                hdr_lay.addWidget(lbl_name, stretch=1)
                hdr_lay.addWidget(btn_sf_new)
                hdr_lay.addWidget(btn_sf_old)
                hdr_lay.addWidget(btn_sf_lar)
                hdr_lay.addWidget(btn_sf_sho)
                card_layout.addWidget(header)

                # File rows with colored subfolder badge
                items_frame = QFrame()
                items_layout = QVBoxLayout(items_frame)
                items_layout.setContentsMargins(15, 10, 15, 10)

                for path in group:
                    sf_name = self._get_immediate_subfolder_name(path)
                    color   = self._subfolder_badge_color(sf_name)

                    row = QWidget()
                    row_lay = QHBoxLayout(row)
                    row_lay.setContentsMargins(0, 4, 0, 4)

                    # Colored subfolder chip
                    chip = QLabel(sf_name)
                    chip.setStyleSheet(
                        f"color: white; background-color: {color}; border-radius: 4px; "
                        f"padding: 2px 7px; font-size: 11px; font-weight: bold;"
                    )
                    chip.setFixedHeight(20)
                    chip.setToolTip(f"Located inside subfolder: {sf_name}")

                    try:
                        f_size  = format_size(os.path.getsize(path))
                        f_mtime = datetime.datetime.fromtimestamp(
                            os.path.getmtime(path)).strftime('%Y-%m-%d %H:%M')
                    except Exception:
                        f_size  = "Unknown"
                        f_mtime = "Unknown"

                    lbl_path = QLabel(
                        f"<b>{path}</b><br>"
                        f"<span style='color:#aaaaaa; font-size:11px;'>Size: {f_size} | Modified: {f_mtime}</span>"
                    )
                    lbl_path.setWordWrap(True)
                    lbl_path.setStyleSheet("font-size: 12px; color: #dddddd;")

                    btn_preview = QPushButton()
                    btn_preview.setObjectName("PrimaryButton")
                    btn_preview.setFixedSize(30, 30)
                    btn_preview.setIcon(qta.icon('fa5s.eye', color='white'))
                    btn_preview.setToolTip("Open file")
                    btn_preview.clicked.connect(lambda checked=False, p=path: os.startfile(p))

                    btn_del = QPushButton()
                    btn_del.setObjectName("DangerButton")
                    btn_del.setFixedSize(30, 30)
                    btn_del.setIcon(qta.icon('fa5s.times', color='white'))
                    btn_del.setToolTip("Delete this copy")
                    btn_del.clicked.connect(
                        lambda checked=False, p=path, r=row, l=items_layout, c=card:
                            self.delete_deep_file(p, r, l, c))

                    row_lay.addWidget(chip)
                    row_lay.addSpacing(8)
                    row_lay.addWidget(lbl_path, stretch=1)
                    row_lay.addWidget(btn_preview)
                    row_lay.addWidget(btn_del)
                    items_layout.addWidget(row)

                card_layout.addWidget(items_frame)
                self.subfolder_results_layout.addWidget(card)

        self.subfolder_results_layout.addStretch()

    def export_csv_subfolder(self):
        if not hasattr(self, 'subfolder_results_data') or not self.subfolder_results_data:
            QMessageBox.information(self, "Export", "No results to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if path:
            try:
                with open(path, 'w', newline='', encoding='utf-8') as f:
                    import csv as _csv
                    writer = _csv.writer(f)
                    max_files = max(len(r) for r in self.subfolder_results_data)
                    writer.writerow(["Group"] + [f"File {i+1}" for i in range(max_files)])
                    for row in self.subfolder_results_data:
                        padded = list(row) + [""] * (max_files - len(row))
                        writer.writerow([os.path.basename(row[0])] + padded)
                QMessageBox.information(self, "Success", "Exported successfully!")
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))

    def bulk_smart_delete_subfolder(self, criteria):
        if not hasattr(self, 'subfolder_results_data') or not self.subfolder_results_data:
            return
        action, qdir = self.get_cleanup_action()
        if not action:
            return

        success_count = 0
        for group in self.subfolder_results_data:
            if self.execute_smart_rule(group, criteria):
                success_count += 1

        QMessageBox.information(self, "Bulk Clean Complete",
                                f"Successfully cleaned {success_count} out of "
                                f"{len(self.subfolder_results_data)} groups.")
        self.clear_layout(self.subfolder_results_layout)
        self.subfolder_results_layout.addStretch()
        self.subfolder_results_data = []
        self.btn_export_subfolder.setEnabled(False)
        self.sf_bulk_frame.hide()

    # ══════════════════════════════════════════════════════════════════
    # END — COMPARE SUBFOLDERS
    # ══════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DuplicateManagerApp()
    window.show()
    sys.exit(app.exec())
