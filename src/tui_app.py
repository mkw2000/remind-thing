#!/usr/bin/env python3
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Button, Switch, Input, ListView, ListItem
from textual.binding import Binding
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.widgets import Label
from typing import Dict, Any, List
import uuid

from config_manager import ConfigManager
from reminder_daemon import ReminderDaemon
import subprocess
import os
from pathlib import Path
import time

class AddReminderScreen(ModalScreen):
    BINDINGS = [("escape", "app.pop_screen", "Close")]

    def compose(self) -> ComposeResult:
        yield Container(
            Label("Add New Reminder", classes="dialog-title"),
            Vertical(
                Label("Name:"),
                Input(placeholder="e.g., Stand Up", id="name_input"),
                Label("Message:"),
                Input(placeholder="e.g., Time to stand up and stretch!", id="message_input"),
                Label("Interval (minutes):"),
                Input(placeholder="30", id="interval_input"),
                Label("Icon (emoji):"),
                Input(placeholder="🚶", id="icon_input"),
                Label("Notifications:"),
                Vertical(
                    Horizontal(
                        Switch(value=True, id="popup_switch"),
                        Label("Popup notification", id="popup_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=False, id="sound_switch"),
                        Label("Play sound", id="sound_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=True, id="waybar_switch"),
                        Label("Show in Waybar", id="waybar_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=False, id="persistent_switch"),
                        Label("Persistent (stay until dismissed)", id="persistent_label"),
                        classes="notification-row"
                    ),
                    classes="notification-options"
                ),
                Horizontal(
                    Button("Add", variant="success", id="add_btn"),
                    Button("Cancel", variant="default", id="cancel_btn"),
                    classes="button-row"
                ),
                classes="dialog-content"
            ),
            classes="dialog"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add_btn":
            try:
                name = self.query_one("#name_input", Input).value.strip()
                message = self.query_one("#message_input", Input).value.strip()
                interval_str = self.query_one("#interval_input", Input).value.strip()
                icon = self.query_one("#icon_input", Input).value.strip() or "⏰"

                if not name or not message or not interval_str:
                    self.app.notify("Please fill in all fields", severity="error")
                    return

                interval = int(interval_str)
                if interval <= 0:
                    self.app.notify("Interval must be positive", severity="error")
                    return

                # Read notification switch values
                popup_enabled = self.query_one("#popup_switch", Switch).value
                sound_enabled = self.query_one("#sound_switch", Switch).value
                waybar_enabled = self.query_one("#waybar_switch", Switch).value
                persistent_enabled = self.query_one("#persistent_switch", Switch).value

                new_reminder = {
                    "id": str(uuid.uuid4())[:8],
                    "name": name,
                    "message": message,
                    "interval_minutes": interval,
                    "enabled": True,
                    "notifications": {
                        "popup": popup_enabled,
                        "sound": sound_enabled,
                        "waybar": waybar_enabled,
                        "persistent": persistent_enabled
                    },
                    "sound_file": "",
                    "icon": icon
                }
                self.dismiss(new_reminder)

            except ValueError:
                self.app.notify("Interval must be a number", severity="error")
            except Exception as e:
                self.app.notify(f"Error: {str(e)}", severity="error")

        elif event.button.id == "cancel_btn":
            self.dismiss()

class EditReminderScreen(ModalScreen):
    BINDINGS = [("escape", "app.pop_screen", "Close")]

    def __init__(self, reminder: Dict[str, Any]):
        super().__init__()
        self.reminder = reminder

    def compose(self) -> ComposeResult:
        # Get current notification settings
        notifications = self.reminder.get('notifications', {})
        popup_enabled = notifications.get('popup', True)
        sound_enabled = notifications.get('sound', False)
        waybar_enabled = notifications.get('waybar', True)
        persistent_enabled = notifications.get('persistent', False)

        yield Container(
            Label(f"Edit: {self.reminder['name']}", classes="dialog-title"),
            Vertical(
                Label("Name:"),
                Input(value=self.reminder['name'], id="name_input"),
                Label("Message:"),
                Input(value=self.reminder['message'], id="message_input"),
                Label("Interval (minutes):"),
                Input(value=str(self.reminder['interval_minutes']), id="interval_input"),
                Label("Icon (emoji):"),
                Input(value=self.reminder.get('icon', '⏰'), id="icon_input"),
                Label("Notifications:"),
                Vertical(
                    Horizontal(
                        Switch(value=popup_enabled, id="popup_switch"),
                        Label("Popup notification", id="popup_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=sound_enabled, id="sound_switch"),
                        Label("Play sound", id="sound_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=waybar_enabled, id="waybar_switch"),
                        Label("Show in Waybar", id="waybar_label"),
                        classes="notification-row"
                    ),
                    Horizontal(
                        Switch(value=persistent_enabled, id="persistent_switch"),
                        Label("Persistent (stay until dismissed)", id="persistent_label"),
                        classes="notification-row"
                    ),
                    classes="notification-options"
                ),
                Horizontal(
                    Button("Save", variant="success", id="save_btn"),
                    Button("Cancel", variant="default", id="cancel_btn"),
                    classes="button-row"
                ),
                classes="dialog-content"
            ),
            classes="dialog"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save_btn":
            try:
                name = self.query_one("#name_input", Input).value.strip()
                message = self.query_one("#message_input", Input).value.strip()
                interval_str = self.query_one("#interval_input", Input).value.strip()
                icon = self.query_one("#icon_input", Input).value.strip() or "⏰"

                if not name or not message or not interval_str:
                    self.app.notify("Please fill in all fields", severity="error")
                    return

                interval = int(interval_str)
                if interval <= 0:
                    self.app.notify("Interval must be positive", severity="error")
                    return

                # Read notification switch values
                popup_enabled = self.query_one("#popup_switch", Switch).value
                sound_enabled = self.query_one("#sound_switch", Switch).value
                waybar_enabled = self.query_one("#waybar_switch", Switch).value
                persistent_enabled = self.query_one("#persistent_switch", Switch).value

                updated_data = {
                    "name": name,
                    "message": message,
                    "interval_minutes": interval,
                    "icon": icon,
                    "notifications": {
                        "popup": popup_enabled,
                        "sound": sound_enabled,
                        "waybar": waybar_enabled,
                        "persistent": persistent_enabled
                    }
                }
                self.dismiss(updated_data)

            except ValueError:
                self.app.notify("Interval must be a number", severity="error")
            except Exception as e:
                self.app.notify(f"Error: {str(e)}", severity="error")

        elif event.button.id == "cancel_btn":
            self.dismiss()

class ReminderListItem(ListItem):
    def __init__(self, reminder: Dict[str, Any]):
        self.reminder = reminder
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Static(self.reminder["icon"], classes="icon"),
            Vertical(
                Static(self.reminder["name"], classes="name"),
                Static(f"Every {self.reminder['interval_minutes']} min", classes="interval"),
                Static(self.reminder["message"], classes="message"),
                classes="reminder-info"
            ),
            Switch(value=self.reminder.get("enabled", True), classes="enable-switch", id=f"switch-{self.reminder['id']}"),
            classes="reminder-item"
        )

class ReminderTUI(App):
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("s", "start_daemon", "Start Daemon"),
        Binding("t", "stop_daemon", "Stop Daemon"),
        Binding("a", "add_reminder", "Add Reminder"),
        Binding("d", "delete_reminder", "Delete Reminder"),
        Binding("e", "edit_reminder", "Edit Reminder"),
    ]

    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.daemon_process = None

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static("🔔 Personal Reminder System", classes="title"),
            Horizontal(
                Vertical(
                    Static("Active Reminders", classes="section-title"),
                    ListView(id="reminder_list", classes="reminder-list"),
                    classes="reminders-panel"
                ),
                Vertical(
                    Static("Daemon Control", classes="section-title"),
                    Button("Start Daemon", id="start_btn", variant="success"),
                    Button("Stop Daemon", id="stop_btn", variant="error"),
                    Static("", id="daemon_status", classes="status"),
                    classes="control-panel"
                ),
                classes="main-content"
            ),
            Footer()
        )

    def on_mount(self) -> None:
        self.title = "Personal Reminder System"
        self.sub_title = "Manage your health reminders"
        self.load_reminders()
        self.check_daemon_status()

    def load_reminders(self):
        reminder_list = self.query_one("#reminder_list", ListView)
        reminder_list.clear()

        reminders = self.config_manager.get_reminders()
        for reminder in reminders:
            reminder_list.append(ReminderListItem(reminder))

    def check_daemon_status(self):
        try:
            # Check if daemon process is running
            result = subprocess.run(
                ["pgrep", "-f", "reminder_daemon.py"],
                capture_output=True,
                text=True
            )
            is_running = bool(result.stdout.strip())

            status_text = "Running" if is_running else "Stopped"
            status_class = "running" if is_running else "stopped"

            status_widget = self.query_one("#daemon_status", Static)
            status_widget.update(f"Status: {status_text}")

            # Remove old classes and add new one
            status_widget.remove_class("running")
            status_widget.remove_class("stopped")
            status_widget.add_class(status_class)

        except Exception:
            status_widget = self.query_one("#daemon_status", Static)
            status_widget.update("Status: Unknown")
            status_widget.remove_class("running")
            status_widget.remove_class("stopped")

    def action_refresh(self):
        self.load_reminders()
        self.check_daemon_status()

    def action_start_daemon(self):
        if not self._is_daemon_running():
            try:
                # Use systemctl to start the daemon service with timeout
                result = subprocess.run(
                    ["systemctl", "--user", "start", "remind-thing.service"],
                    capture_output=True,
                    text=True,
                    timeout=10  # 10 second timeout to prevent freezing
                )

                if result.returncode == 0:
                    time.sleep(0.5)  # Give it a moment to start
                    self.check_daemon_status()
                    self.notify("Daemon started successfully")
                else:
                    error_msg = result.stderr.strip() or result.stdout.strip() or "Failed to start daemon"
                    self.notify(f"Daemon failed to start: {error_msg[:150]}", severity="error")

            except subprocess.TimeoutExpired:
                self.notify("Daemon start timed out - it may still be starting", severity="warning")
                self.check_daemon_status()  # Check status anyway in case it started
            except Exception as e:
                self.notify(f"Failed to start daemon: {e}", severity="error")
        else:
            self.notify("Daemon is already running", severity="warning")

    def action_stop_daemon(self):
        try:
            # Use systemctl to stop the daemon service with timeout
            result = subprocess.run(
                ["systemctl", "--user", "stop", "remind-thing.service"],
                capture_output=True,
                text=True,
                timeout=10  # 10 second timeout to prevent freezing
            )

            if result.returncode == 0:
                time.sleep(0.2)  # Give it a moment to stop
                self.check_daemon_status()
                if not self._is_daemon_running():
                    self.notify("Daemon stopped")
                else:
                    self.notify("Daemon may still be running", severity="warning")
            else:
                error_msg = result.stderr.strip() or result.stdout.strip() or "Failed to stop daemon"
                self.notify(f"Failed to stop daemon: {error_msg[:150]}", severity="error")

        except subprocess.TimeoutExpired:
            self.notify("Daemon stop timed out - it may still be stopping", severity="warning")
            self.check_daemon_status()  # Check status anyway in case it stopped
        except Exception as e:
            self.notify(f"Failed to stop daemon: {e}", severity="error")

    def action_add_reminder(self):
        def _add_reminder_callback(reminder: Dict[str, Any]):
            if reminder:
                self.config_manager.add_reminder(reminder)
                self.load_reminders()
                self.notify("Reminder added successfully", severity="information")

        self.push_screen(AddReminderScreen(), _add_reminder_callback)

    def action_delete_reminder(self):
        reminder_list = self.query_one("#reminder_list", ListView)
        if reminder_list.highlighted_child:
            reminder_item = reminder_list.highlighted_child
            if hasattr(reminder_item, 'reminder'):
                reminder_id = reminder_item.reminder['id']
                self._delete_reminder(reminder_id)
            else:
                self.notify("No reminder selected", severity="warning")
        else:
            self.notify("No reminder selected", severity="warning")

    def action_edit_reminder(self):
        reminder_list = self.query_one("#reminder_list", ListView)
        if reminder_list.highlighted_child:
            reminder_item = reminder_list.highlighted_child
            if hasattr(reminder_item, 'reminder'):
                original_reminder = reminder_item.reminder

                def _edit_reminder_callback(updated_data: Dict[str, Any]):
                    if updated_data:
                        self.config_manager.update_reminder(original_reminder['id'], updated_data)
                        self.load_reminders()
                        self.notify("Reminder updated successfully", severity="information")

                self.push_screen(EditReminderScreen(original_reminder), _edit_reminder_callback)
            else:
                self.notify("No reminder selected", severity="warning")
        else:
            self.notify("No reminder selected", severity="warning")

    def _is_daemon_running(self) -> bool:
        """Check if daemon is running using systemctl status"""
        try:
            # Use systemctl to check service status with timeout
            result = subprocess.run(
                ["systemctl", "--user", "is-active", "remind-thing.service"],
                capture_output=True,
                text=True,
                timeout=5  # 5 second timeout for status check
            )

            # systemctl is-active returns "active" if service is running
            return result.returncode == 0 and result.stdout.strip() == "active"

        except subprocess.TimeoutExpired:
            # If systemctl times out, fall back to process check
            try:
                result = subprocess.run(
                    ["pgrep", "-f", "reminder_daemon.py"],
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                return bool(result.stdout.strip())
            except:
                return False
        except Exception:
            # If systemctl fails, fall back to checking for the process directly
            try:
                result = subprocess.run(
                    ["pgrep", "-f", "reminder_daemon.py"],
                    capture_output=True,
                    text=True,
                    timeout=3
                )
                return bool(result.stdout.strip())
            except:
                return False

    def _delete_reminder(self, reminder_id: str):
        config = self.config_manager.load_config()
        reminders = config.get("reminders", [])

        # Remove the reminder
        config["reminders"] = [r for r in reminders if r["id"] != reminder_id]
        self.config_manager.save_config(config)

        self.load_reminders()
        self.notify("Reminder deleted", severity="information")

    def on_switch_changed(self, event):
        # Handle enable/disable toggle
        switch_id = event.switch.id
        if switch_id and switch_id.startswith("switch-"):
            reminder_id = switch_id.replace("switch-", "")
            is_enabled = event.switch.value

            self.config_manager.update_reminder(reminder_id, {"enabled": is_enabled})
            self.notify(f"Reminder {'enabled' if is_enabled else 'disabled'}", severity="information")



    CSS = """
    .title {
        text-align: center;
        text-style: bold;
        color: $primary;
        margin: 1;
    }

    .section-title {
        text-style: bold;
        margin: 1 0;
        color: $secondary;
    }

    .main-content {
        height: 100%;
        padding: 1;
    }

    .reminders-panel {
        width: 2fr;
        border-right: solid $primary;
        padding-right: 1;
    }

    .control-panel {
        width: 1fr;
        padding-left: 1;
    }

    .reminder-list {
        height: auto;
        max-height: 1fr;
    }

    .reminder-item {
        padding: 0 1;
        margin: 0;
        height: 4;
        border: solid $surface;
        background: $surface;
    }

    .reminder-item > Horizontal {
        padding: 0 1;
    }

    .reminder-item:hover {
        background: $surface-lighten-1;
    }

    .icon {
        width: 2;
        text-align: center;
        text-style: bold;
        margin: 0;
    }

    .reminder-info {
        width: 1fr;
        margin: 0;
        padding: 0 1;
    }

    .name {
        text-style: bold;
        color: $text;
        margin: 0;
    }

    .interval {
        color: $text-muted;
        text-style: italic;
        margin: 0;
    }

    .message {
        color: $text-secondary;
        margin: 0;
    }

    .enable-switch {
        align: right middle;
        margin: 0 1;
    }

    .status {
        margin: 1 0;
        padding: 1;
        text-align: center;
        border: solid $primary;
    }

    .running {
        background: $success;
        color: $text;
    }

    .stopped {
        background: $error;
        color: $text;
    }

    Button {
        margin: 0 0 1 0;
        width: 100%;
    }

    .dialog {
        width: 60;
        height: auto;
        min-height: 20;
        max-height: 40;
        border: solid $primary;
        background: $surface;
        padding: 1;
    }

    .dialog-title {
        text-align: center;
        text-style: bold;
        color: $primary;
        margin: 0 0 1 0;
    }

    .dialog-content {
        height: auto;
        width: 100%;
    }

    .button-row {
        margin-top: 1;
        align: center middle;
    }

    .button-row Button {
        width: auto;
        margin: 0;
    }

    ReminderListItem {
        height: 4;
        padding: 0;
        margin: 0;
    }

    .notification-options {
        margin: 1 0;
        padding: 1;
        border: solid $surface-lighten-1;
        background: $surface;
    }

    .notification-row {
        margin: 0 0 1 0;
        align: left middle;
        height: 3;
    }

    .notification-row Switch {
        margin-right: 1;
    }

    .notification-row Label {
        margin: 0;
        text-align: left;
    }
    """

def main():
    app = ReminderTUI()
    app.run()

if __name__ == "__main__":
    main()