#!/usr/bin/env python3
import time
import threading
import signal
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any


from config_manager import ConfigManager
from notifications import NotificationManager

class ReminderDaemon:
    def __init__(self):
        self.config_manager = ConfigManager()
        self.notification_manager = NotificationManager(self.config_manager)
        self.running = False
        self.reminder_threads = {}
        self.active_reminder_configs = {}
        self.next_triggers = {}
        self.lock_file = Path("/tmp/remind-thing.lock")
        
    def start(self):
        if self.lock_file.exists():
            try:
                existing_pid = int(self.lock_file.read_text().strip())
                if not os.path.exists(f"/proc/{existing_pid}"):
                    print("Stale lock file found, removing lock.")
                    self.lock_file.unlink()
                else:
                    print("Daemon is already running.")
                    sys.exit(1)
            except Exception:
                print("Invalid lock file detected, removing lock.")
                self.lock_file.unlink()

        try:
            with open(self.lock_file, 'w') as f:
                f.write(str(os.getpid()))

            self.running = True
            print("Starting reminder daemon...")

            # Set up signal handlers for graceful shutdown
            signal.signal(signal.SIGTERM, self._signal_handler)
            signal.signal(signal.SIGINT, self._signal_handler)
            # Ignore SIGHUP to prevent daemon from stopping when terminal closes
            signal.signal(signal.SIGHUP, signal.SIG_IGN)

            # Start reminder threads
            self._start_reminder_threads()

            
            # Main loop
            while self.running:
                time.sleep(1)
                self._check_reminder_changes()

        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def stop(self):
        print("Stopping reminder daemon...")
        self.running = False
        self._stop_all_threads()
        self.notification_manager.clear_waybar()
        if self.lock_file.exists():
            self.lock_file.unlink()

    def _signal_handler(self, signum, frame):
        print(f"Received signal {signum}, shutting down...")
        self.stop()
        sys.exit(0)

    def _start_reminder_threads(self):
        reminders = self.config_manager.get_reminders()

        self._stop_all_threads()

        # Start new threads for enabled reminders
        for reminder in reminders:
            if reminder.get("enabled", True):
                stop_event = threading.Event()
                thread = threading.Thread(
                    target=self._reminder_loop,
                    args=(reminder, stop_event),
                    daemon=True
                )
                thread.start()
                self.reminder_threads[reminder["id"]] = {
                    "thread": thread,
                    "stop_event": stop_event,
                }
                self.active_reminder_configs[reminder["id"]] = self._reminder_signature(reminder)

    def _stop_all_threads(self):
        for thread_info in self.reminder_threads.values():
            thread_info["stop_event"].set()

        for thread_info in self.reminder_threads.values():
            thread = thread_info["thread"]
            if thread.is_alive():
                thread.join(timeout=1)

        self.reminder_threads.clear()
        self.next_triggers.clear()
        self.active_reminder_configs.clear()

    def _reminder_loop(self, reminder: Dict[str, Any], stop_event: threading.Event):
        interval = reminder.get("interval_minutes", 30) * 60  # Convert to seconds
        last_trigger = datetime.now()

        try:
            while self.running and not stop_event.is_set():
                try:
                    # Calculate next trigger time
                    next_trigger = last_trigger + timedelta(seconds=interval)
                    self.next_triggers[reminder["id"]] = next_trigger

                    # Sleep until next trigger
                    while self.running and not stop_event.is_set():
                        sleep_time = (next_trigger - datetime.now()).total_seconds()
                        if sleep_time <= 0:
                            break

                        wait_time = min(sleep_time, 60)  # wake at least every minute
                        if stop_event.wait(wait_time):
                            return

                    if not self.running or stop_event.is_set():
                        break

                    print(f"Triggering reminder: {reminder['name']}")
                    self.notification_manager.send_notification(reminder)
                    last_trigger = datetime.now()

                except Exception as e:
                    print(f"Error in reminder loop for {reminder['name']}: {e}")
                    if stop_event.wait(60):
                        return
        finally:
            self.next_triggers.pop(reminder["id"], None)
            self.active_reminder_configs.pop(reminder["id"], None)

    def _reminder_signature(self, reminder: Dict[str, Any]):
        notifications = reminder.get("notifications", {})
        return (
            reminder.get("name"),
            reminder.get("message"),
            reminder.get("interval_minutes"),
            reminder.get("enabled", True),
            reminder.get("sound_file"),
            reminder.get("icon"),
            self._freeze_value(notifications),
        )

    def _freeze_value(self, value):
        if isinstance(value, dict):
            return tuple(sorted((key, self._freeze_value(val)) for key, val in value.items()))
        if isinstance(value, list):
            return tuple(self._freeze_value(item) for item in value)
        return value

    def _check_reminder_changes(self):
        # This is a simple way to detect config changes
        # In a more sophisticated implementation, we could use file watchers
        try:
            current_reminders = {r["id"]: r for r in self.config_manager.get_reminders()}
            enabled_reminder_ids = {r["id"] for r in current_reminders.values() if r.get("enabled", True)}

            # Check if we need to restart threads
            signatures = {
                reminder_id: self._reminder_signature(reminder)
                for reminder_id, reminder in current_reminders.items()
                if reminder.get("enabled", True)
            }

            needs_restart = (
                set(self.reminder_threads.keys()) != enabled_reminder_ids
                or any(
                    self.active_reminder_configs.get(reminder_id) != signature
                    for reminder_id, signature in signatures.items()
                )
            )

            if needs_restart:
                print("Reminder configuration changed, restarting threads...")
                self._start_reminder_threads()

        except Exception as e:
            print(f"Error checking reminder changes: {e}")

def main():
    daemon = ReminderDaemon()
    daemon.start()

if __name__ == "__main__":
    main()
