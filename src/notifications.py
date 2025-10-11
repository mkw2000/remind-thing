#!/usr/bin/env python3
import subprocess
import os
import json
import shutil
from pathlib import Path
from typing import Dict, Any


HYPR_ICON_NAME_MAP = {
    "WARNING": 0,
    "INFO": 1,
    "HINT": 2,
    "ERROR": 3,
    "CONFUSED": 4,
    "OK": 5,
}


class NotificationManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.waybar_status_file = Path.home() / ".local" / "state" / "remind-thing-waybar.json"
        self.waybar_status_file.parent.mkdir(parents=True, exist_ok=True)
        self.hyprctl_path = shutil.which("hyprctl")

    def send_notification(self, reminder: Dict[str, Any]):
        notifications = reminder.get("notifications", {})

        if notifications.get("popup", False):
            self._send_popup(reminder)

        if notifications.get("sound", False):
            self._play_sound(reminder)

        if notifications.get("waybar", False):
            self._update_waybar(reminder)

    def _send_popup(self, reminder: Dict[str, Any]):
        settings = self.config_manager.load_config().get("settings", {})
        default_duration = settings.get("popup_duration", 5000)

        notifications_config = reminder.get("notifications", {})
        is_persistent = notifications_config.get("persistent", False)

        duration_ms = self._resolve_popup_duration(notifications_config, default_duration, is_persistent)

        if self.hyprctl_path:
            if self._send_hypr_notification(reminder, duration_ms, is_persistent):
                return

        self._send_notify_send(reminder, duration_ms, is_persistent)

    def _resolve_popup_duration(self, notifications_config: Dict[str, Any], default_duration: int, is_persistent: bool) -> int:
        if is_persistent:
            return 0

        # Reminder-specific override
        custom_duration = notifications_config.get("popup_duration")
        if isinstance(custom_duration, int) and custom_duration >= 0:
            return custom_duration

        if isinstance(custom_duration, str) and custom_duration.isdigit():
            return int(custom_duration)

        if isinstance(custom_duration, (float,)) and custom_duration >= 0:
            return int(custom_duration)

        return max(default_duration, 0)

    def _send_hypr_notification(self, reminder: Dict[str, Any], duration_ms: int, is_persistent: bool) -> bool:
        icon_arg = self._resolve_hypr_icon(reminder)
        color_arg = self._resolve_hypr_color(reminder)
        text = self._build_notification_message(reminder)

        settings = self.config_manager.load_config().get("settings", {})
        hypr_default_duration = settings.get("hypr_default_duration", 5000)

        base_duration = duration_ms if duration_ms > 0 else hypr_default_duration
        display_duration = 0 if is_persistent else max(base_duration, 1000)

        cmd = [
            self.hyprctl_path,
            "notify",
            icon_arg,
            str(display_duration),
            color_arg,
            text,
        ]

        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            print(f"Hyprctl notification failed for {reminder.get('name', 'unknown')}: {exc}")
            return False

    def _send_notify_send(self, reminder: Dict[str, Any], duration_ms: int, is_persistent: bool) -> None:
        cmd = [
            "notify-send",
            "-t",
            str(duration_ms if duration_ms > 0 and not is_persistent else 0),
            "-i",
            "dialog-information",
        ]

        if is_persistent:
            cmd.extend(["-u", "critical"])

        cmd.extend([
            reminder.get("name", "Reminder"),
            reminder.get("message", ""),
        ])

        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            print(f"notify-send failed for {reminder.get('name', 'unknown')}: {exc}")

    def _build_notification_message(self, reminder: Dict[str, Any]) -> str:
        icon = reminder.get("icon")
        name = reminder.get("name", "Reminder")
        message = reminder.get("message", "")

        if icon:
            return f"{icon} {name}: {message}"

        return f"{name}: {message}"

    def _resolve_hypr_icon(self, reminder: Dict[str, Any]) -> str:
        notifications_config = reminder.get("notifications", {})
        icon_setting = notifications_config.get("hypr_icon")

        if icon_setting is None:
            return "-1"

        if isinstance(icon_setting, int):
            if icon_setting in HYPR_ICON_NAME_MAP.values() or icon_setting == -1:
                return str(icon_setting)
            return "-1"

        if isinstance(icon_setting, str):
            upper_value = icon_setting.strip().upper()
            if upper_value.isdigit():
                numeric = int(upper_value)
                if numeric in HYPR_ICON_NAME_MAP.values() or numeric == -1:
                    return str(numeric)
                return "-1"
            return str(HYPR_ICON_NAME_MAP.get(upper_value, -1))

        return "-1"

    def _resolve_hypr_color(self, reminder: Dict[str, Any]) -> str:
        notifications_config = reminder.get("notifications", {})
        color_setting = notifications_config.get("hypr_color")

        if not color_setting:
            return "0"

        color = str(color_setting).strip()

        if color.startswith("rgb") or color.startswith("rgba"):
            return color

        if color.startswith("#"):
            hex_value = color[1:]
            if len(hex_value) in {3, 6, 8}:
                return f"rgb({hex_value})"

        return color

    def _play_sound(self, reminder: Dict[str, Any]):
        sound_file = reminder.get("sound_file")
        if not sound_file:
            return

        sound_commands = [
            ["paplay", f"/usr/share/sounds/freedesktop/stereo/{sound_file}"],
            ["aplay", f"/usr/share/sounds/freedesktop/stereo/{sound_file}"],
            ["paplay", f"/usr/share/sounds/alsa/{sound_file}"],
        ]

        for cmd in sound_commands:
            try:
                subprocess.run(cmd, check=True, capture_output=True)
                break
            except (subprocess.CalledProcessError, FileNotFoundError):
                continue

    def _update_waybar(self, reminder: Dict[str, Any]):
        waybar_data = {
            "text": reminder.get("icon", "⏰"),
            "tooltip": f"Next: {reminder['name']} - {reminder['message']}",
            "class": "reminder",
        }

        try:
            with open(self.waybar_status_file, "w") as f:
                json.dump(waybar_data, f)
        except Exception as exc:
            print(f"Failed to update waybar status: {exc}")

    def clear_waybar(self):
        try:
            if self.waybar_status_file.exists():
                self.waybar_status_file.unlink()
        except Exception as exc:
            print(f"Failed to clear waybar status: {exc}")
