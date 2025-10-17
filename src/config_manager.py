#!/usr/bin/env python3
import json
import os
from pathlib import Path
from typing import Dict, List, Any

class ConfigManager:
    def __init__(self):
        self.config_dir = Path.home() / ".config" / "remind-thing"
        self.config_file = self.config_dir / "config.json"
        self.ensure_config_exists()

    def ensure_config_exists(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)

        if not self.config_file.exists():
            default_config_path = Path(__file__).parent.parent / "config" / "default_config.json"
            if default_config_path.exists():
                import shutil
                shutil.copy(default_config_path, self.config_file)
            else:
                self.create_default_config()

    def create_default_config(self):
        default_config = {
            "reminders": [
                {
                    "id": "stand-up",
                    "name": "Stand Up",
                    "message": "Time to stand up and stretch!",
                    "interval_minutes": 30,
                    "enabled": True,
                    "notifications": {"popup": True, "sound": True, "waybar": True, "persistent": False},
                    "sound_file": "gentle-bell.wav",
                    "icon": "🚶"
                }
            ],
            "settings": {"sound_volume": 0.5, "popup_duration": 5000}
        }
        self.save_config(default_config)

    def load_config(self) -> Dict[str, Any]:
        try:
            with open(self.config_file, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            self.create_default_config()
            return self.load_config()

    def save_config(self, config: Dict[str, Any]):
        with open(self.config_file, 'w') as f:
            json.dump(config, f, indent=2)

    def get_reminders(self) -> List[Dict[str, Any]]:
        return self.load_config().get("reminders", [])

    def update_reminder(self, reminder_id: str, updated_data: Dict[str, Any]):
        config = self.load_config()
        for i, reminder in enumerate(config["reminders"]):
            if reminder["id"] == reminder_id:
                config["reminders"][i].update(updated_data)
                break
        self.save_config(config)

    def add_reminder(self, reminder: Dict[str, Any]):
        config = self.load_config()
        config["reminders"].append(reminder)
        self.save_config(config)

    def delete_reminder(self, reminder_id: str) -> bool:
        config = self.load_config()
        reminders = config.get("reminders", [])
        new_reminders = [rem for rem in reminders if rem.get("id") != reminder_id]

        if len(new_reminders) == len(reminders):
            return False

        config["reminders"] = new_reminders
        self.save_config(config)
        return True

    def clear_reminders(self) -> int:
        config = self.load_config()
        reminders = config.get("reminders", [])
        if not reminders:
            return 0

        config["reminders"] = []
        self.save_config(config)
        return len(reminders)
