#!/usr/bin/env python3
import time
import threading
import signal
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List


from config_manager import ConfigManager
from notifications import NotificationManager

class ReminderDaemon:
    def __init__(self):
        self.config_manager = ConfigManager()
        self.notification_manager = NotificationManager(self.config_manager)
        self.running = False
        self.threads = []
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
        for thread in self.threads:
            if thread.is_alive():
                thread.join(timeout=1)
        self.notification_manager.clear_waybar()
        if self.lock_file.exists():
            self.lock_file.unlink()

    def _signal_handler(self, signum, frame):
        print(f"Received signal {signum}, shutting down...")
        self.stop()
        sys.exit(0)

    def _start_reminder_threads(self):
        reminders = self.config_manager.get_reminders()

        # Stop existing threads
        for thread in self.threads:
            if thread.is_alive():
                thread.stop()

        self.threads.clear()
        self.next_triggers.clear()

        # Start new threads for enabled reminders
        for reminder in reminders:
            if reminder.get("enabled", True):
                thread = threading.Thread(
                    target=self._reminder_loop,
                    args=(reminder,),
                    daemon=True
                )
                thread.start()
                self.threads.append(thread)

    def _reminder_loop(self, reminder: Dict[str, Any]):
        interval = reminder.get("interval_minutes", 30) * 60  # Convert to seconds
        last_trigger = datetime.now()

        while self.running:
            try:
                # Calculate next trigger time
                next_trigger = last_trigger + timedelta(seconds=interval)
                self.next_triggers[reminder["id"]] = next_trigger

                # Sleep until next trigger
                sleep_time = (next_trigger - datetime.now()).total_seconds()
                if sleep_time > 0:
                    time.sleep(min(sleep_time, 60))  # Don't sleep too long to allow for shutdown

                # Check if it's time to trigger
                if datetime.now() >= next_trigger and self.running:
                    print(f"Triggering reminder: {reminder['name']}")
                    self.notification_manager.send_notification(reminder)
                    last_trigger = datetime.now()

            except Exception as e:
                print(f"Error in reminder loop for {reminder['name']}: {e}")
                time.sleep(60)  # Wait a minute before retrying

    def _check_reminder_changes(self):
        # This is a simple way to detect config changes
        # In a more sophisticated implementation, we could use file watchers
        try:
            current_reminders = {r["id"]: r for r in self.config_manager.get_reminders()}
            enabled_reminder_ids = {r["id"] for r in current_reminders.values() if r.get("enabled", True)}

            # Check if we need to restart threads
            if set(self.next_triggers.keys()) != enabled_reminder_ids:
                print("Reminder configuration changed, restarting threads...")
                self._start_reminder_threads()

        except Exception as e:
            print(f"Error checking reminder changes: {e}")

def main():
    daemon = ReminderDaemon()
    daemon.start()

if __name__ == "__main__":
    main()