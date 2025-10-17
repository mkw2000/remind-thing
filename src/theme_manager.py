#!/usr/bin/env python3
"""
Theme manager for remind-thing
Handles system theme detection and automatic theme switching
"""

import subprocess
import json
import os
import re
from typing import Optional, Dict, Any
from pathlib import Path
import threading
import time

class ThemeManager:
    """Manages theme detection and switching for the TUI app"""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or os.path.expanduser("~/.config/remind-thing/themes.json")
        self.config_dir = os.path.dirname(self.config_path)
        self.current_theme = "auto"
        self.system_theme = "dark"  # Default fallback
        self.monitoring = False
        self.monitor_thread = None

        # Ensure config directory exists
        Path(self.config_dir).mkdir(parents=True, exist_ok=True)

        # Initialize themes
        self._init_default_themes()

    def _init_default_themes(self):
        """Initialize default theme configurations"""
        default_themes = {
            "light": {
                "primary": "#005a9e",
                "secondary": "#666666",
                "surface": "#ffffff",
                "surface-lighten-1": "#f5f5f5",
                "text": "#000000",
                "text-secondary": "#333333",
                "text-muted": "#666666",
                "success": "#28a745",
                "warning": "#ffc107",
                "error": "#dc3545",
                "background": "#ffffff",
                "panel": "#f8f9fa"
            },
            "dark": {
                "primary": "#58a6ff",
                "secondary": "#8b949e",
                "surface": "#0d1117",
                "surface-lighten-1": "#161b22",
                "text": "#c9d1d9",
                "text-secondary": "#8b949e",
                "text-muted": "#6e7681",
                "success": "#3fb950",
                "warning": "#d29922",
                "error": "#f85149",
                "background": "#0d1117",
                "panel": "#161b22"
            }
        }

        # Load custom themes if they exist
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    custom_themes = json.load(f)
                default_themes.update(custom_themes)
            except Exception as e:
                print(f"Warning: Could not load custom themes: {e}")
        else:
            # Save default themes
            self._save_themes(default_themes)

        self.themes = default_themes

    def _save_themes(self, themes: Dict[str, Any]):
        """Save themes to config file"""
        try:
            with open(self.config_path, 'w') as f:
                json.dump(themes, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save themes: {e}")

    def get_system_theme(self) -> str:
        """Detect current Omarchy theme using symlink monitoring"""
        try:
            # Check for Omarchy theme system
            omarchy_current = os.path.expanduser("~/.config/omarchy/current/theme")

            if os.path.islink(omarchy_current):
                # Read the target of the symlink to get current theme
                theme_path = os.readlink(omarchy_current)
                theme_name = os.path.basename(theme_path)

                # Check if theme is dark or light based on common indicators
                dark_themes = [
                    "dark", "night", "nord", "tokyo-night", "gruvbox",
                    "dracula", "catppuccin", "rose-pine", "kanagawa",
                    "everforest", "frost", "felix", "nagai", "tema"
                ]

                light_themes = [
                    "light", "latte", "day", "solarized-light", "gruvbox-light",
                    "catppuccin-latte", "rose-pine-dawn", "osaka-jade"
                ]

                theme_lower = theme_name.lower()

                # Check dark indicators first
                for indicator in dark_themes:
                    if indicator in theme_lower:
                        # Try to extract colors from the hyprland.conf for more accuracy
                        return self._analyze_omarchy_theme_colors(theme_path)

                # Check light indicators
                for indicator in light_themes:
                    if indicator in theme_lower:
                        return "light"

                # If no clear indicators, try to analyze from Hyprland config
                return self._analyze_omarchy_theme_colors(theme_path)

        except (OSError, subprocess.TimeoutExpired):
            pass

        # Fallback to gsettings for any GTK apps that might be running
        return self._fallback_gsettings_detection()

    def _analyze_omarchy_theme_colors(self, theme_path: str) -> str:
        """Analyze Hyprland config to determine if theme is dark or light"""
        theme_name = os.path.basename(theme_path).lower()

        # Prioritize theme name heuristics first - they're more reliable
        # Strong dark indicators
        strong_dark = ["dark", "night", "nord", "tokyo-night", "dracula", "gruvbox",
                      "catppuccin-mocha", "catppuccin-frappe", "catppuccin-macchiato",
                      "rose-pine", "kanagawa", "everforest", "felix"]

        # Strong light indicators
        strong_light = ["light", "latte", "day", "solarized-light", "gruvbox-light",
                       "catppuccin-latte", "rose-pine-dawn", "osaka-jade"]

        # Handle ambiguous catppuccin variants
        if "catppuccin" in theme_name:
            if "latte" in theme_name:
                return "light"
            else:  # mocha, frappe, macchiato, or just catppuccin
                return "dark"

        # Ambiguous themes that could be either
        ambiguous = ["frost", "futurism", "nagai", "tema", "ristretto", "matte-black"]

        # Check strong indicators first
        for indicator in strong_dark:
            if indicator in theme_name:
                return "dark"

        for indicator in strong_light:
            if indicator in theme_name:
                return "light"

        # For ambiguous themes, try to make educated guess
        if any(amb in theme_name for amb in ambiguous):
            # "frost" and "matte-black" are likely dark
            if "frost" in theme_name or "matte-black" in theme_name:
                return "dark"
            # others default to light
            return "light"

        # If no clear name indicators, try color analysis as fallback
        try:
            hyprland_config = os.path.join(theme_path, "hyprland.conf")
            if os.path.exists(hyprland_config):
                with open(hyprland_config, 'r') as f:
                    content = f.read()

                # Various color patterns used in Hyprland configs
                color_patterns = [
                    r'rgba\(([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})',  # rgba(112233FF)
                    r'rgb\(([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})',   # rgb(112233)
                    r'rgba\((0x[0-9a-fA-F]+)\)',                                   # rgba(0x112233)
                ]

                brightness_values = []

                for pattern in color_patterns:
                    matches = re.findall(pattern, content)
                    for match in matches:
                        if len(match) >= 3:
                            # Convert hex to RGB and calculate brightness
                            try:
                                r = int(match[0], 16)
                                g = int(match[1], 16)
                                b = int(match[2], 16)
                                brightness = (r * 299 + g * 587 + b * 114) / 1000
                                brightness_values.append(brightness)
                            except ValueError:
                                continue

                # If we found colors, determine based on average brightness
                if brightness_values:
                    avg_brightness = sum(brightness_values) / len(brightness_values)
                    # Use a more conservative threshold for terminal apps
                    if avg_brightness < 100:  # Lower threshold since terminal apps favor dark
                        return "dark"
                    elif avg_brightness > 180:  # Higher threshold for light themes
                        return "light"

        except Exception:
            pass

        # Default to dark for terminal apps
        return "dark"

    def _fallback_gsettings_detection(self) -> str:
        """Fallback to gsettings for GTK apps if Omarchy detection fails"""
        try:
            result = subprocess.run(
                ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True,
                text=True,
                timeout=5
            )

            if result.returncode == 0:
                scheme = result.stdout.strip().strip("'")
                if scheme == "prefer-dark":
                    return "dark"
                elif scheme == "prefer-light":
                    return "light"
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, FileNotFoundError):
            pass

        # Final fallback: assume dark (more common for terminal apps)
        return "dark"

    def get_current_theme_colors(self) -> Dict[str, str]:
        """Get the current theme colors based on system preference"""
        if self.current_theme == "auto":
            detected_theme = self.get_system_theme()
            return self.themes.get(detected_theme, self.themes["dark"])
        else:
            return self.themes.get(self.current_theme, self.themes["dark"])

    def set_theme(self, theme: str):
        """Manually set a theme ('light', 'dark', or 'auto')"""
        if theme in ["light", "dark", "auto"]:
            self.current_theme = theme
            return True
        return False

    def generate_textual_css(self) -> str:
        """Generate CSS for Textual framework based on current theme"""
        colors = self.get_current_theme_colors()

        # Generate Textual variable definitions
        css_variables = f"""
/* Auto-generated theme colors for {self.current_theme} theme */
$primary: {colors['primary']};
$secondary: {colors['secondary']};
$surface: {colors['surface']};
$surface-lighten-1: {colors['surface-lighten-1']};
$text: {colors['text']};
$text-secondary: {colors['text-secondary']};
$text-muted: {colors['text-muted']};
$success: {colors['success']};
$warning: {colors['warning']};
$error: {colors['error']};
$background: {colors['background']};
$panel: {colors['panel']};
"""
        return css_variables

    def start_monitoring(self, callback=None):
        """Start monitoring system theme changes in background"""
        if self.monitoring:
            return

        self.monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_theme_changes,
            args=(callback,),
            daemon=True
        )
        self.monitor_thread.start()

    def stop_monitoring(self):
        """Stop monitoring system theme changes"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1)

    def _monitor_theme_changes(self, callback):
        """Monitor Omarchy theme symlink for changes"""
        last_theme = self.get_system_theme()
        last_symlink_target = None

        try:
            omarchy_current = os.path.expanduser("~/.config/omarchy/current/theme")
            if os.path.islink(omarchy_current):
                last_symlink_target = os.readlink(omarchy_current)
        except OSError:
            pass

        while self.monitoring:
            try:
                # Check if symlink target has changed
                current_symlink_target = None
                omarchy_current = os.path.expanduser("~/.config/omarchy/current/theme")

                if os.path.islink(omarchy_current):
                    current_symlink_target = os.readlink(omarchy_current)

                # Check if theme changed (either by symlink or theme content)
                current_theme = self.get_system_theme()
                if (current_theme != last_theme or
                    current_symlink_target != last_symlink_target):
                    last_theme = current_theme
                    last_symlink_target = current_symlink_target
                    if callback:
                        callback(current_theme)

                time.sleep(3)  # Check every 3 seconds
            except Exception as e:
                print(f"Theme monitoring error: {e}")
                time.sleep(5)

    def create_theme_css_file(self, file_path: str) -> str:
        """Create a CSS file with the current theme"""
        css_content = self.generate_textual_css()

        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w') as f:
                f.write(css_content)
            return file_path
        except Exception as e:
            print(f"Error creating theme CSS file: {e}")
            return ""
