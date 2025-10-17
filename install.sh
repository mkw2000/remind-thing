#!/bin/bash

# Personal Reminder Tool Installation Script
set -e

INSTALL_DIR="$HOME/.local/share/remind-thing"
CONFIG_DIR="$HOME/.config/remind-thing"
BIN_DIR="$HOME/.local/bin"
SERVICE_DIR="$HOME/.config/systemd/user"

echo "🔔 Installing Personal Reminder Tool..."

# Create directories
mkdir -p "$INSTALL_DIR"
mkdir -p "$CONFIG_DIR"
mkdir -p "$BIN_DIR"
mkdir -p "$SERVICE_DIR"
mkdir -p "$HOME/.local/state"

# Install files
echo "📁 Installing application files..."
cp -r src "$INSTALL_DIR/"
cp -r config "$INSTALL_DIR/"
cp requirements.txt "$INSTALL_DIR/"

# Create config if it doesn't exist
if [ ! -f "$CONFIG_DIR/config.json" ]; then
    cp "$INSTALL_DIR/config/default_config.json" "$CONFIG_DIR/config.json"
    echo "✅ Created default configuration at $CONFIG_DIR/config.json"
fi

# Install systemd user service
echo "⚙️  Installing systemd service..."
sed "s|%h|$HOME|g" remind-thing.service > "$SERVICE_DIR/remind-thing.service"

# Create command-line scripts (will be updated by UV if available)
echo "📜 Creating command scripts..."

# Main TUI app
cat > "$BIN_DIR/remind-thing" <<'EOF'
#!/bin/bash
set -euo pipefail
APP_DIR="$HOME/.local/share/remind-thing"
VENV_PY="$APP_DIR/.venv/bin/python"
PYTHON_BIN="/usr/bin/python3"
if [ -x "$VENV_PY" ]; then
    PYTHON_BIN="$VENV_PY"
fi
exec "$PYTHON_BIN" "$APP_DIR/src/remind_cli.py" "$@"
EOF

# Daemon control script
cat > "$BIN_DIR/remind-daemon" << 'EOF'
#!/bin/bash
set -euo pipefail

SERVICE_NAME="remind-thing.service"
USER_SYSTEMCTL=(systemctl --user)

usage() {
    cat <<USAGE
Usage: $0 {start|stop|restart|status|enable|disable}

Commands:
  start    - Start the reminder daemon
  stop     - Stop the reminder daemon
  restart  - Restart the daemon
  status   - Show daemon status summary
  enable   - Enable autostart on login
  disable  - Disable autostart on login
USAGE
}

ensure_systemd() {
    if ! systemctl --user show-environment >/dev/null 2>&1; then
        echo "⚠️  systemd user instance not detected. Try running 'systemctl --user import-environment' or log back in." >&2
        exit 1
    fi
}

start_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} is-active --quiet "$SERVICE_NAME"; then
        echo "ℹ️  Reminder daemon already running"
        return
    fi
    if ${USER_SYSTEMCTL[@]} start "$SERVICE_NAME"; then
        echo "✅ Reminder daemon started"
    else
        echo "❌ Failed to start reminder daemon" >&2
        exit 1
    fi
}

stop_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} stop "$SERVICE_NAME"; then
        echo "⏹️  Reminder daemon stopped"
    else
        echo "❌ Failed to stop reminder daemon" >&2
        exit 1
    fi
}

restart_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} restart "$SERVICE_NAME"; then
        echo "🔄 Reminder daemon restarted"
    else
        echo "❌ Failed to restart reminder daemon" >&2
        exit 1
    fi
}

status_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} is-active --quiet "$SERVICE_NAME"; then
        echo "✅ Reminder daemon is active"
    else
        echo "⏹️  Reminder daemon is inactive"
    fi
    ${USER_SYSTEMCTL[@]} status "$SERVICE_NAME"
}

enable_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} enable "$SERVICE_NAME"; then
        echo "✅ Reminder daemon enabled for autostart"
    else
        echo "❌ Failed to enable reminder daemon" >&2
        exit 1
    fi
}

disable_service() {
    ensure_systemd
    if ${USER_SYSTEMCTL[@]} disable "$SERVICE_NAME"; then
        echo "❌ Reminder daemon disabled from autostart"
    else
        echo "❌ Failed to disable reminder daemon" >&2
        exit 1
    fi
}

case "${1:-}" in
    start)
        start_service
        ;;
    stop)
        stop_service
        ;;
    restart)
        restart_service
        ;;
    status)
        status_service
        ;;
    enable)
        enable_service
        ;;
    disable)
        disable_service
        ;;
    *)
        usage >&2
        exit 1
        ;;
esac
EOF

# Make scripts executable
chmod +x "$BIN_DIR/remind-thing"
chmod +x "$BIN_DIR/remind-daemon"

# Install Python dependencies using UV
echo "📦 Installing Python dependencies..."
if command -v uv &> /dev/null; then
    cd "$INSTALL_DIR"
    uv venv
    uv pip install -r requirements.txt

    # Update service file to use the venv python
    sed -i "s|^ExecStart=.*|ExecStart=$INSTALL_DIR/.venv/bin/python $INSTALL_DIR/src/reminder_daemon.py|" "$SERVICE_DIR/remind-thing.service"
    sed -i "s|WorkingDirectory=.*|WorkingDirectory=$INSTALL_DIR|" "$SERVICE_DIR/remind-thing.service"

    {
        echo "#!/bin/bash"
        echo "\"$INSTALL_DIR/.venv/bin/python\" \"$INSTALL_DIR/src/remind_cli.py\" \"\$@\""
    } > "$BIN_DIR/remind-thing"

    chmod +x "$BIN_DIR/remind-thing"
    echo "✅ Dependencies installed with UV to isolated environment"
elif command -v pip3 &> /dev/null; then
    echo "⚠️  UV not found, falling back to pip3 (system-wide)"
    pip3 install --user -r requirements.txt
else
    echo "❌ Neither UV nor pip3 found. Please install UV first:"
    echo "   curl -LsSf https://astral.sh/uv/install.sh | sh"
    echo "   Or install pip3: sudo pacman -S python-pip"
    exit 1
fi

# Reload systemd user services
systemctl --user daemon-reload

echo ""
echo "✅ Installation complete!"
echo ""
echo "🚀 Quick Start:"
echo "   1. Run 'remind-thing' to open the TUI interface"
echo "   2. Run 'remind-daemon start' to start the background service"
echo "   3. Run 'remind-daemon enable' to enable autostart on login"
echo ""
echo "📁 Important Locations:"
echo "   Config:  ~/.config/remind-thing/config.json"
echo "   Logs:    journalctl --user -u remind-thing.service"
echo ""
echo "🔧 Waybar Integration:"
echo "   Add this to your waybar config:"
echo "   \"custom/reminders\": {"
echo "     \"format\": \"{}\","
echo "     \"exec\": \"cat ~/.local/state/remind-thing-waybar.json\","
echo "     \"return-type\": \"json\","
echo "     \"interval\": 1"
echo "   }"
