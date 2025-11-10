import sys
import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta

from PySide6.QtCore import (
    Qt, QDateTime, QTimer, QObject, Signal, QThread, QSize, QDate, QTime
)
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QLineEdit, QComboBox, QDateTimeEdit, QDialogButtonBox,
    QFormLayout, QMessageBox, QSystemTrayIcon, QCompleter, QCheckBox,
    QTextEdit, QLabel, QDateEdit, QTimeEdit, QMenu
)

# --- Configuration ---

APP_NAME = "Maintenance Tracker"
APP_AUTHOR = "by chamirurf."
APP_TITLE = f"{APP_NAME} {APP_AUTHOR}"
DATABASE_FILE = "maintenance_tracker.db"

# Your initial list of providers
INITIAL_PROVIDER_LIST = [
    "C-Sports", "I-Sports", "OPUS Sport", "SBO", "BTi", "IMSB", "WBet", 
    "PA Casino", "ALLBET", "BG Casino", "DG Casino", "PT Casino", "GP Casino", 
    "Opus Casino", "OG Plus", "GClub Live", "Sexy Casino", "Evolution Gaming", 
    "SA Gaming", "WM", "PP Casino", "Yeebet", "MG Live", "Spadegaming", 
    "CQ9 Slots", "HBS", "MG+ Slot", "PG Soft", "Pragmatic Play", "PP Streaming", 
    "PT Slots", "YGG", "Joker", "Playstar", "BNG", "AWC", "DC", "SKYWIND", 
    "NETENT", "FastSpin", "JILI", "CG", "Next Spin", "RSG", "NoLimit City", 
    "OG Slots", "Relax gaming", "Hacksaw", "YGR", "AdvantPlay", "Octoplay", 
    "FatPanda", "2J", "GGSoft", "SABA Number Game", "QQKENO", "OK368", 
    "QQThai", "QQViet", "QQ4D", "PokerQ"
]

# --- Text Templates ---

TEMPLATE_CHECKUP = "Hello sir this is Fernando, please help us to confirm will the maintenance complete on time ({end_time})?"
TEMPLATE_CARMEN = "{provider_name} maintenance complete. Please help to open it, thank you. 🙇🏻‍♂️"
TEMPLATE_DELETE_BO8 = "Reminder: Delete BO8.2 notice for {provider_name}."

# --- Dark Mode Stylesheet ---

DARK_STYLESHEET = """
QWidget {
    background-color: #2b2b2b;
    color: #f0f0f0;
    font-family: 'Segoe UI', 'Helvetica Neue', 'Arial', sans-serif;
    font-size: 14px;
}
QMainWindow {
    background-color: #212121;
}
QDialog {
    background-color: #2b2b2b;
}
QLabel {
    color: #f0f0f0;
}
QLineEdit, QComboBox, QTextEdit, QDateTimeEdit, QDateEdit, QTimeEdit {
    background-color: #3c3c3c;
    color: #f0f0f0;
    border: 1px solid #555;
    border-radius: 5px;
    padding: 6px;
}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QDateTimeEdit:focus, QDateEdit:focus, QTimeEdit:focus {
    border: 1px solid #0078d4;
}
QComboBox::drop-down {
    border: 0px;
}
QComboBox::down-arrow {
    image: url(down_arrow.png); /* A light arrow icon is recommended */
}

/* Style for spin buttons in date/time edits */
QDateEdit, QTimeEdit, QDateTimeEdit {
    padding-right: 20px; /* Make space for buttons */
}
QDateEdit::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #555;
    background-color: #444;
}
QDateEdit::up-button:hover, QTimeEdit::up-button:hover, QDateTimeEdit::up-button:hover {
    background-color: #555;
}
QDateEdit::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid #555;
    background-color: #444;
}
QDateEdit::down-button:hover, QTimeEdit::down-button:hover, QDateTimeEdit::down-button:hover {
    background-color: #555;
}
/* Let the system draw the arrows */
QDateEdit::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {
    width: 10px;
    height: 10px;
}
QDateEdit::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {
    width: 10px;
    height: 10px;
}

QPushButton {
    background-color: #0078d4;
    color: #ffffff;
    border: none;
    border-radius: 5px;
    padding: 8px 16px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #1088e4;
}
QPushButton:pressed {
    background-color: #006ac4;
}
/* Special button style for destructive/negative actions */
QPushButton[objectName="negativeButton"] {
    background-color: #4a4a4a;
}
QPushButton[objectName="negativeButton"]:hover {
    background-color: #5a5a5a;
}
/* Special button style for complete button */
QPushButton[objectName="completeButton"] {
    background-color: #2a8236; /* Green */
}
QPushButton[objectName="completeButton"]:hover {
    background-color: #3a9246;
}
QTableWidget {
    background-color: #3c3c3c;
    border: 1px solid #555;
    gridline-color: #555;
    border-radius: 5px;
}
QHeaderView::section {
    background-color: #2b2b2b;
    color: #f0f0f0;
    padding: 6px;
    border: 1px solid #555;
    font-weight: bold;
}
QTableWidgetItem {
    padding: 6px;
}
QSystemTrayIcon::message {
    background-color: #3c3c3c;
    color: #f0f0f0;
}
"""

# --- Database Handler ---

class Database:
    """Handles all SQLite database operations."""
    
    def __init__(self, db_file):
        self.db_file = db_file
        self._create_tables()
        self._populate_initial_providers()

    def _get_connection(self):
        """Creates a new database connection."""
        # Using check_same_thread=False for simplicity with QThread
        # A more robust solution might use a connection pool or signals/slots for DB access
        return sqlite3.connect(self.db_file, check_same_thread=False)

    def _create_tables(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Provider table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS providers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE
                )
            """)
            # Maintenance events table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS maintenance_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_id INTEGER,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    actual_completion_time TEXT,
                    status TEXT NOT NULL, 
                    notes TEXT,
                    checkup_alarm_sent INTEGER DEFAULT 0,
                    bo8_alarm_sent INTEGER DEFAULT 0,
                    FOREIGN KEY (provider_id) REFERENCES providers (id)
                )
            """)
            conn.commit()

    def _populate_initial_providers(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM providers")
            if cursor.fetchone()[0] == 0:
                for name in INITIAL_PROVIDER_LIST:
                    cursor.execute("INSERT OR IGNORE INTO providers (name) VALUES (?)", (name,))
                conn.commit()

    def get_providers(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name FROM providers ORDER BY name")
            return cursor.fetchall()

    def add_provider(self, name):
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO providers (name) VALUES (?)", (name,))
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # Provider likely already exists

    def delete_provider(self, provider_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Check if provider is used in any events
            cursor.execute("SELECT COUNT(*) FROM maintenance_events WHERE provider_id = ?", (provider_id,))
            if cursor.fetchone()[0] > 0:
                return False # Cannot delete provider in use
            
            cursor.execute("DELETE FROM providers WHERE id = ?", (provider_id,))
            conn.commit()
            return True

    def add_maintenance_event(self, provider_id, start_time, end_time, notes):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO maintenance_events 
                (provider_id, start_time, end_time, status, notes) 
                VALUES (?, ?, ?, ?, ?)
            """, (provider_id, start_time, end_time, "Upcoming", notes))
            conn.commit()

    def get_upcoming_events(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT m.id, p.name, m.start_time, m.end_time, m.status 
                FROM maintenance_events m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.status IN ('Upcoming', 'In-Progress')
                ORDER BY m.start_time
            """)
            return cursor.fetchall()
            
    def get_completed_events(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT m.id, p.name, m.start_time, m.end_time, m.actual_completion_time, m.status 
                FROM maintenance_events m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.status NOT IN ('Upcoming', 'In-Progress')
                ORDER BY m.actual_completion_time DESC
                LIMIT 50
            """)
            return cursor.fetchall()

    def get_event_details(self, event_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT m.id, p.name, m.start_time, m.end_time
                FROM maintenance_events m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.id = ?
            """, (event_id,))
            return cursor.fetchone()

    def complete_event(self, event_id, actual_completion_time, status):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE maintenance_events 
                SET actual_completion_time = ?, status = ?
                WHERE id = ?
            """, (actual_completion_time, status, event_id))
            conn.commit()

    def get_alarms_to_check(self):
        """Get events that need alarms."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # 1. Check for "Check-Up" alarms
            cursor.execute("""
                SELECT m.id, p.name, m.end_time 
                FROM maintenance_events m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.status = 'In-Progress' AND m.checkup_alarm_sent = 0
            """)
            checkup_events = cursor.fetchall()
            
            # 2. Check for "Delete BO8.2" alarms
            cursor.execute("""
                SELECT m.id, p.name, m.actual_completion_time
                FROM maintenance_events m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.status IN ('Completed (On Time)', 'Completed (Early)') 
                AND m.bo8_alarm_sent = 0
            """)
            bo8_events = cursor.fetchall()
            
            # 3. Update "In-Progress" status
            now_str = datetime.now().isoformat()
            cursor.execute("""
                UPDATE maintenance_events
                SET status = 'In-Progress'
                WHERE status = 'Upcoming' AND start_time <= ?
            """, (now_str,))
            conn.commit()
            
            return checkup_events, bo8_events

    def mark_alarm_sent(self, event_id, alarm_type):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if alarm_type == "checkup":
                cursor.execute("UPDATE maintenance_events SET checkup_alarm_sent = 1 WHERE id = ?", (event_id,))
            elif alarm_type == "bo8":
                cursor.execute("UPDATE maintenance_events SET bo8_alarm_sent = 1 WHERE id = ?", (event_id,))
            conn.commit()

# --- Notification Handler Thread ---

class NotificationHandler(QObject):
    """
    Runs in a separate thread to check for alarms without blocking the UI.
    """
    # Signal payloads: (event_id, provider_name, relevant_time_str)
    show_checkup_signal = Signal(int, str, str)
    show_bo8_signal = Signal(int, str, str)
    
    # Signal payload: (event_id, provider_name)
    show_carmen_signal = Signal(int, str)

    def __init__(self, db):
        super().__init__()
        self.db = db
        self._running = True

    def run(self):
        """Main loop for the thread."""
        while self._running:
            try:
                self._check_alarms()
            except Exception as e:
                print(f"Error in NotificationHandler: {e}")
            # Check every 30 seconds
            time.sleep(30)

    def _check_alarms(self):
        now = datetime.now()
        checkup_events, bo8_events = self.db.get_alarms_to_check()

        # 1. Check for "Check-Up" alarms (20 mins prior)
        for event_id, provider_name, end_time_str in checkup_events:
            end_time = datetime.fromisoformat(end_time_str)
            alarm_time = end_time - timedelta(minutes=20)
            if now >= alarm_time:
                end_time_display = end_time.strftime("%H:%M")
                self.show_checkup_signal.emit(event_id, provider_name, end_time_display)
                self.db.mark_alarm_sent(event_id, "checkup")

        # 2. Check for "Delete BO8.2" alarms (2 hours after)
        for event_id, provider_name, actual_time_str in bo8_events:
            actual_time = datetime.fromisoformat(actual_time_str)
            alarm_time = actual_time + timedelta(hours=2)
            if now >= alarm_time:
                self.show_bo8_signal.emit(event_id, provider_name, "")
                self.db.mark_alarm_sent(event_id, "bo8")

    def stop(self):
        self._running = False

# --- Dialog Windows ---

class ProviderManagerDialog(QDialog):
    """Dialog to add/remove providers."""
    
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Manage Providers")
        self.setMinimumSize(400, 500)

        self.layout = QVBoxLayout(self)
        
        self.list_widget = QTableWidget()
        self.list_widget.setColumnCount(3)
        self.list_widget.setHorizontalHeaderLabels(["ID", "Provider Name", "Action"])
        self.list_widget.setColumnHidden(0, True) # Hide ID column
        self.list_widget.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.list_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        
        self.layout.addWidget(self.list_widget)

        add_layout = QHBoxLayout()
        self.add_edit = QLineEdit()
        self.add_edit.setPlaceholderText("Enter new provider name...")
        self.add_btn = QPushButton("Add Provider")
        self.add_btn.clicked.connect(self.add_provider)
        
        add_layout.addWidget(self.add_edit)
        add_layout.addWidget(self.add_btn)
        self.layout.addLayout(add_layout)
        
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)
        self.layout.addWidget(self.close_btn)

        self.load_providers()

    def load_providers(self):
        self.list_widget.setRowCount(0)
        providers = self.db.get_providers()
        for provider_id, name in providers:
            row = self.list_widget.rowCount()
            self.list_widget.insertRow(row)
            self.list_widget.setItem(row, 0, QTableWidgetItem(str(provider_id)))
            self.list_widget.setItem(row, 1, QTableWidgetItem(name))
            
            delete_btn = QPushButton("Delete")
            delete_btn.setObjectName("negativeButton")
            delete_btn.clicked.connect(self.make_delete_provider(provider_id, name))
            self.list_widget.setCellWidget(row, 2, delete_btn)

    def add_provider(self):
        name = self.add_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Warning", "Provider name cannot be empty.")
            return
            
        if self.db.add_provider(name):
            self.add_edit.clear()
            self.load_providers()
        else:
            QMessageBox.critical(self, "Error", f"Provider '{name}' already exists.")

    def make_delete_provider(self, provider_id, name):
        """Factory function to create a closure for the delete button."""
        def delete_provider():
            reply = QMessageBox.question(
                self, "Confirm Delete",
                f"Are you sure you want to delete '{name}'?\nThis cannot be undone.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                if self.db.delete_provider(provider_id):
                    self.load_providers()
                else:
                    QMessageBox.critical(
                        self, "Error", 
                        f"Could not delete '{name}'. It is likely being used by a maintenance event."
                    )
        return delete_provider

class AddEventDialog(QDialog):
    """Dialog to add a new maintenance event."""
    
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Add New Maintenance Event")
        self.setMinimumWidth(450)

        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(15) # Add more spacing for a cleaner look

        # --- Provider ---
        self.layout.addWidget(QLabel("<b>Provider</b>"))
        self.provider_combo = QComboBox()
        self.provider_combo.setEditable(True)
        self.provider_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.provider_data = self.db.get_providers()
        provider_names = [name for _, name in self.provider_data]
        
        self.provider_combo.addItems(provider_names)
        
        completer = QCompleter(provider_names)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.FilterMode.FilterContains)
        self.provider_combo.setCompleter(completer)
        self.layout.addWidget(self.provider_combo)

        # --- Start Time ---
        self.layout.addWidget(QLabel("<b>Start Date & Time</b>"))
        start_layout = QHBoxLayout()
        self.start_date_edit = QDateEdit(QDate.currentDate())
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("yyyy-MM-dd")
        start_layout.addWidget(self.start_date_edit, 2) # Date gets more space

        self.start_time_edit = QTimeEdit(QTime.currentTime())
        self.start_time_edit.setDisplayFormat("HH:mm")
        start_layout.addWidget(self.start_time_edit, 1) # Time gets less space
        self.layout.addLayout(start_layout)
        
        # --- End Time ---
        self.layout.addWidget(QLabel("<b>End Date & Time</b>"))
        end_layout = QHBoxLayout()
        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("yyyy-MM-dd")
        
        # Default end time to 1 hour from now
        default_end_datetime = QDateTime.currentDateTime().addSecs(3600)
        self.end_date_edit.setDate(default_end_datetime.date())
        self.end_time_edit = QTimeEdit(default_end_datetime.time())
        self.end_time_edit.setDisplayFormat("HH:mm")

        end_layout.addWidget(self.end_date_edit, 2)
        end_layout.addWidget(self.end_time_edit, 1)
        self.layout.addLayout(end_layout)

        # --- Notes ---
        self.layout.addWidget(QLabel("<b>Notes</b> (Optional)"))
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Optional notes (e.g., ticket number)")
        self.layout.addWidget(self.notes_edit)

        # --- Buttons ---
        self.layout.addStretch(1) # Pushes buttons to the bottom
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.validate_and_accept)
        self.button_box.rejected.connect(self.reject)
        self.layout.addWidget(self.button_box)

    def validate_and_accept(self):
        # Find provider ID
        selected_name = self.provider_combo.currentText()
        provider_id = None
        for pid, name in self.provider_data:
            if name == selected_name:
                provider_id = pid
                break
        
        if provider_id is None:
            QMessageBox.warning(self, "Invalid Provider", "Please select a valid provider from the list.")
            return

        # Combine Date and Time
        start_date = self.start_date_edit.date()
        start_time = self.start_time_edit.time()
        self.start_time = QDateTime(start_date, start_time).toPython()

        end_date = self.end_date_edit.date()
        end_time = self.end_time_edit.time()
        self.end_time = QDateTime(end_date, end_time).toPython()
        
        self.notes = self.notes_edit.text()
        self.provider_id = provider_id

        if self.end_time <= self.start_time:
            QMessageBox.warning(self, "Invalid Time", "End time must be after start time.")
            return
            
        self.accept()

    def get_data(self):
        return {
            "provider_id": self.provider_id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "notes": self.notes
        }

class CompleteEventDialog(QDialog):
    """Dialog to mark an event as complete."""
    
    def __init__(self, provider_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Complete: {provider_name}")
        self.setMinimumWidth(400)

        self.layout = QVBoxLayout(self)
        self.layout.setSpacing(15)
        
        self.label = QLabel(f"Confirm completion details for <b>{provider_name}</b>.")
        self.layout.addWidget(self.label)

        # Actual Completion Time
        self.layout.addWidget(QLabel("<b>Actual Completion Date & Time</b>"))
        complete_layout = QHBoxLayout()
        self.completion_date_edit = QDateEdit(QDate.currentDate())
        self.completion_date_edit.setCalendarPopup(True)
        self.completion_date_edit.setDisplayFormat("yyyy-MM-dd")
        complete_layout.addWidget(self.completion_date_edit, 2)

        self.completion_time_edit = QTimeEdit(QTime.currentTime())
        self.completion_time_edit.setDisplayFormat("HH:mm")
        complete_layout.addWidget(self.completion_time_edit, 1)
        self.layout.addLayout(complete_layout)

        # Early Completion Checkbox
        self.early_checkbox = QCheckBox("Mark as Early Completion?")
        self.early_checkbox.setToolTip("Check this if maintenance finished before its scheduled end time.")
        self.layout.addWidget(self.early_checkbox)

        # Buttons
        self.layout.addStretch(1)
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.layout.addWidget(self.button_box)

    def get_data(self):
        # Combine Date and Time
        completion_date = self.completion_date_edit.date()
        completion_time = self.completion_time_edit.time()
        completion_datetime = QDateTime(completion_date, completion_time).toPython()

        return {
            "completion_time": completion_datetime.isoformat(),
            "is_early": self.early_checkbox.isChecked()
        }

class ClipboardDialog(QDialog):
    """Simple dialog to show a template and a copy button."""
    
    def __init__(self, title, text_to_copy, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(450, 200)

        self.layout = QVBoxLayout(self)
        
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setText(text_to_copy)
        self.layout.addWidget(self.text_edit)

        self.copy_btn = QPushButton("Copy to Clipboard")
        self.copy_btn.clicked.connect(self.copy_text)
        self.layout.addWidget(self.copy_btn)

    def copy_text(self):
        QApplication.clipboard().setText(self.text_edit.toPlainText())
        self.copy_btn.setText("Copied!")
        # Briefly show "Copied!" then revert
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy to Clipboard"))

# --- Main Application Window ---

class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(900, 600)
        
        # To store which notification was clicked
        self.active_notification = {}

        # --- Set up System Tray ---
        self.setup_system_tray()

        # --- Main Layout ---
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # --- Top Button Bar ---
        button_layout = QHBoxLayout()
        self.add_event_btn = QPushButton("Add New Maintenance")
        self.add_event_btn.setIconSize(QSize(18, 18)) # Placeholder for icon
        self.add_event_btn.clicked.connect(self.show_add_event_dialog)
        
        self.manage_providers_btn = QPushButton("Manage Providers")
        self.manage_providers_btn.setObjectName("negativeButton")
        self.manage_providers_btn.clicked.connect(self.show_provider_manager_dialog)
        
        button_layout.addWidget(self.add_event_btn)
        button_layout.addStretch()
        button_layout.addWidget(self.manage_providers_btn)
        layout.addLayout(button_layout)

        # --- Upcoming Events Table ---
        layout.addWidget(QLabel("<h3>Upcoming & In-Progress</h3>"))
        self.upcoming_table = QTableWidget()
        self.upcoming_table.setColumnCount(6)
        self.upcoming_table.setHorizontalHeaderLabels([
            "ID", "Provider", "Start Time", "End Time", "Status", "Actions"
        ])
        self.upcoming_table.setColumnHidden(0, True) # Hide ID
        self.upcoming_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.upcoming_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.upcoming_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.upcoming_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.upcoming_table)
        
        # --- Completed Events Table ---
        layout.addWidget(QLabel("<h3>Completed (Last 50)</h3>"))
        self.completed_table = QTableWidget()
        self.completed_table.setColumnCount(6)
        self.completed_table.setHorizontalHeaderLabels([
            "ID", "Provider", "Start Time", "End Time", "Completed At", "Status"
        ])
        self.completed_table.setColumnHidden(0, True) # Hide ID
        self.completed_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.completed_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.completed_table)

        # --- Start Notification Handler Thread ---
        self.setup_notification_thread()

        # --- Initial Data Load ---
        self.refresh_tables()

    def setup_system_tray(self):
        # We need an icon. A proper app would bundle this.
        # For now, we use a standard icon if available.
        icon = QIcon.fromTheme("applications-utilities")
        if icon.isNull():
             # Fallback for Windows if themes don't work
            icon = self.style().standardIcon(
                getattr(self.style(), "SP_ComputerIcon", self.style().StandardPixmap.SP_ComputerIcon)
            )

        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip(APP_NAME)
        
        # Create context menu for tray
        menu = QMenu(self) # QMenu(self)
        show_action = QAction("Show", self)
        show_action.triggered.connect(self.show)
        
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.quit_application)
        
        menu.addAction(show_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray_icon.setContextMenu(menu)
        
        self.tray_icon.messageClicked.connect(self.handle_notification_click)
        self.tray_icon.show()

    def setup_notification_thread(self):
        self.notif_thread = QThread()
        self.notif_handler = NotificationHandler(self.db)
        self.notif_handler.moveToThread(self.notif_thread)

        # Connect signals
        self.notif_handler.show_checkup_signal.connect(self.on_checkup_alarm)
        self.notif_handler.show_bo8_signal.connect(self.on_bo8_alarm)
        self.notif_handler.show_carmen_signal.connect(self.on_carmen_alarm)
        
        self.notif_thread.started.connect(self.notif_handler.run)
        self.notif_thread.start()

    def refresh_tables(self):
        # 1. Refresh Upcoming Table
        self.upcoming_table.setRowCount(0)
        upcoming_events = self.db.get_upcoming_events()
        for event in upcoming_events:
            event_id, provider, start_time, end_time, status = event
            row = self.upcoming_table.rowCount()
            self.upcoming_table.insertRow(row)
            
            self.upcoming_table.setItem(row, 0, QTableWidgetItem(str(event_id)))
            self.upcoming_table.setItem(row, 1, QTableWidgetItem(provider))
            self.upcoming_table.setItem(row, 2, QTableWidgetItem(self.format_dt_str(start_time)))
            self.upcoming_table.setItem(row, 3, QTableWidgetItem(self.format_dt_str(end_time)))
            
            status_item = QTableWidgetItem(status)
            if status == "In-Progress":
                status_item.setForeground(Qt.GlobalColor.yellow)
            self.upcoming_table.setItem(row, 4, status_item)

            complete_btn = QPushButton("Mark as Completed")
            complete_btn.setObjectName("completeButton")
            complete_btn.clicked.connect(self.make_complete_event(event_id, provider))
            self.upcoming_table.setCellWidget(row, 5, complete_btn)

        # 2. Refresh Completed Table
        self.completed_table.setRowCount(0)
        completed_events = self.db.get_completed_events()
        for event in completed_events:
            event_id, provider, start_time, end_time, completed_at, status = event
            row = self.completed_table.rowCount()
            self.completed_table.insertRow(row)
            
            self.completed_table.setItem(row, 0, QTableWidgetItem(str(event_id)))
            self.completed_table.setItem(row, 1, QTableWidgetItem(provider))
            self.completed_table.setItem(row, 2, QTableWidgetItem(self.format_dt_str(start_time)))
            self.completed_table.setItem(row, 3, QTableWidgetItem(self.format_dt_str(end_time)))
            self.completed_table.setItem(row, 4, QTableWidgetItem(self.format_dt_str(completed_at)))
            
            status_item = QTableWidgetItem(status)
            if status == "Completed (Early)":
                status_item.setForeground(Qt.GlobalColor.cyan)
            self.completed_table.setItem(row, 5, status_item)

    def format_dt_str(self, iso_str):
        """Formats ISO string to a user-friendly format."""
        if not iso_str:
            return "N/A"
        try:
            dt = datetime.fromisoformat(iso_str)
            return dt.strftime("%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            return "Invalid Date"

    # --- Dialog Handlers ---

    def show_add_event_dialog(self):
        dialog = AddEventDialog(self.db, self)
        if dialog.exec():
            data = dialog.get_data()
            self.db.add_maintenance_event(
                data["provider_id"], data["start_time"], 
                data["end_time"], data["notes"]
            )
            self.refresh_tables()

    def show_provider_manager_dialog(self):
        dialog = ProviderManagerDialog(self.db, self)
        dialog.exec()
        # No need to refresh main table, but good practice if provider names could change
        
    def make_complete_event(self, event_id, provider_name):
        """Factory function for the 'Mark as Completed' button."""
        def on_complete():
            dialog = CompleteEventDialog(provider_name, self)
            if dialog.exec():
                data = dialog.get_data()
                completion_time = data["completion_time"]
                is_early = data["is_early"]
                
                status = "Completed (Early)" if is_early else "Completed (On Time)"
                
                # 1. Update database
                self.db.complete_event(event_id, completion_time, status)
                
                # 2. Refresh tables
                self.refresh_tables()
                
                # 3. Trigger "Ask Carmen" notification if early
                if is_early:
                    # We pass 0 for event_id as it's not needed for the template
                    self.on_carmen_alarm(0, provider_name) 
                    
        return on_complete

    # --- Alarm/Notification Slots ---

    def on_checkup_alarm(self, event_id, provider_name, end_time):
        title = f"Check-Up: {provider_name}"
        message = f"Maintenance scheduled to end at {end_time}. Click to get message template."
        
        # Store data for the click handler
        self.active_notification = {
            "type": "checkup",
            "provider": provider_name,
            "end_time": end_time
        }
        
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 10000) # 10 sec

    def on_bo8_alarm(self, event_id, provider_name, _):
        title = f"Reminder: {provider_name}"
        message = f"Maintenance completed 2 hours ago. Remember to delete BO8.2 notice."
        
        # Store data for the click handler
        self.active_notification = {
            "type": "bo8",
            "provider": provider_name
        }
        
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Warning, 10000)

    def on_carmen_alarm(self, event_id, provider_name):
        """This one is triggered manually by the 'complete' dialog."""
        title = f"Early Completion: {provider_name}"
        message = f"Maintenance finished early. Click to ask Carmen to open."
        
        # Store data for the click handler
        self.active_notification = {
            "type": "carmen",
            "provider": provider_name
        }
        
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 10000)

    def handle_notification_click(self):
        """
        This is the main slot that opens the correct
        clipboard dialog when a notification is clicked.
        """
        if not self.active_notification:
            return

        notif_type = self.active_notification.get("type")
        provider = self.active_notification.get("provider", "N/A")
        
        dialog_title = ""
        dialog_text = ""

        if notif_type == "checkup":
            end_time = self.active_notification.get("end_time", "xx:xx")
            dialog_title = f"Check-Up Template: {provider}"
            dialog_text = TEMPLATE_CHECKUP.format(end_time=end_time)
            
        elif notif_type == "carmen":
            dialog_title = f"Early Completion Template: {provider}"
            dialog_text = TEMPLATE_CARMEN.format(provider_name=provider)
            
        elif notif_type == "bo8":
            dialog_title = f"BO8.2 Reminder: {provider}"
            dialog_text = TEMPLATE_DELETE_BO8.format(provider_name=provider)
            
        else:
            return # Unknown notification type

        # Show the clipboard dialog
        self.clipboard_dialog = ClipboardDialog(dialog_title, dialog_text, self)
        self.clipboard_dialog.show()
        self.clipboard_dialog.activateWindow()
        
        # Clear the active notification
        self.active_notification = {}

    # --- Application Close Handling ---
    
    def closeEvent(self, event):
        """
        Override the main window's close event.
        Instead of quitting, just hide the window.
        """
        event.ignore()
        self.hide()
        self.tray_icon.showMessage(
            APP_NAME,
            "The app is still running in the system tray.",
            QSystemTrayIcon.MessageIcon.Information,
            2000
        )

    def quit_application(self):
        """Stops the thread and quits the app."""
        self.notif_handler.stop()
        self.notif_thread.quit()
        self.notif_thread.wait() # Wait for thread to finish
        QApplication.instance().quit()


# --- Main execution ---
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(DARK_STYLESHEET)
    
    # Ensure database file exists
    db = Database(DATABASE_FILE)
    
    window = MainWindow(db)
    window.show()
    
    # We must disable quitting when the last window is closed
    # so the app can live in the system tray.
    app.setQuitOnLastWindowClosed(False)
    
    sys.exit(app.exec())