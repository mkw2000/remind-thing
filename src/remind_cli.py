#!/usr/bin/env python3
import argparse
import sys
from typing import List

from config_manager import ConfigManager


def _confirm(prompt: str, assume_yes: bool) -> bool:
    if assume_yes:
        return True

    try:
        response = input(f"{prompt} [y/N]: ").strip().lower()
    except EOFError:
        return False

    return response in {"y", "yes"}


def _list_reminders(manager: ConfigManager) -> None:
    reminders = manager.get_reminders()
    if not reminders:
        print("No reminders configured.")
        return

    print("Configured reminders:")
    for reminder in reminders:
        ident = reminder.get("id", "<unknown>")
        name = reminder.get("name", "<unnamed>")
        interval = reminder.get("interval_minutes", "?")
        enabled = "enabled" if reminder.get("enabled", True) else "disabled"
        message = reminder.get("message", "")
        print(f"- {ident}: {name} ({interval} min, {enabled}) -> {message}")


def _disable_all(manager: ConfigManager) -> int:
    config = manager.load_config()
    reminders = config.get("reminders", [])
    changed = 0

    for reminder in reminders:
        if reminder.get("enabled", True):
            reminder["enabled"] = False
            changed += 1

    if changed:
        manager.save_config(config)

    return changed


def _enable_all(manager: ConfigManager) -> int:
    config = manager.load_config()
    reminders = config.get("reminders", [])
    changed = 0

    for reminder in reminders:
        if not reminder.get("enabled", True):
            reminder["enabled"] = True
            changed += 1

    if changed:
        manager.save_config(config)

    return changed


def _launch_tui(remaining_args: List[str]) -> None:
    from tui_app import ReminderTUI

    original_argv = sys.argv[:]
    try:
        sys.argv = [original_argv[0], *remaining_args]
        ReminderTUI().run()
    finally:
        sys.argv = original_argv


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Command line utility for remind-thing."
    )
    parser.add_argument("--list", action="store_true", help="List configured reminders and exit.")
    parser.add_argument("--clear-all", action="store_true", help="Delete all reminders and exit.")
    parser.add_argument("--disable-all", action="store_true", help="Disable every reminder and exit.")
    parser.add_argument("--enable-all", action="store_true", help="Enable every reminder and exit.")
    parser.add_argument("--config-path", action="store_true", help="Print the config file path and exit.")
    parser.add_argument("-y", "--yes", action="store_true", help="Automatically answer yes to any prompts.")
    parser.add_argument("--tui", action="store_true", help="Force-launch the TUI after running commands.")

    args, unknown = parser.parse_known_args(argv)

    manager = ConfigManager()
    operations_run = False

    if args.config_path:
        print(manager.config_file)
        operations_run = True

    if args.list:
        _list_reminders(manager)
        operations_run = True

    if args.disable_all:
        count = _disable_all(manager)
        status = "Disabled" if count else "No reminders were enabled."
        if count:
            print(f"Disabled {count} reminder(s).")
        else:
            print(status)
        operations_run = True

    if args.enable_all:
        count = _enable_all(manager)
        if count:
            print(f"Enabled {count} reminder(s).")
        else:
            print("All reminders were already enabled.")
        operations_run = True

    if args.clear_all:
        reminders = manager.get_reminders()
        if not reminders:
            print("No reminders to clear.")
        elif _confirm("Delete all reminders?", args.yes):
            removed = manager.clear_reminders()
            print(f"Deleted {removed} reminder(s).")
        else:
            print("Aborted without deleting reminders.")
            return 1
        operations_run = True

    if not operations_run or args.tui:
        _launch_tui(unknown)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
