#!/usr/bin/env bash
# install_shortcuts.sh - puts Kale (with its logo) in the Menu and on the desktop,
# and makes it start by itself when you log in. Run once:  bash install_shortcuts.sh
set -e
KALE_DIR="$(cd "$(dirname "$0")" && pwd)"
chmod +x "$KALE_DIR/start_kale.sh"

ENTRY="[Desktop Entry]
Type=Application
Name=Kale
Comment=Kale Mk1, your AI assistant
Exec=bash $KALE_DIR/start_kale.sh
Icon=$KALE_DIR/assets/kale-icon-256.png
Terminal=false
StartupWMClass=kale
Categories=Utility;
X-GNOME-Autostart-Delay=20"

mkdir -p ~/.local/share/applications ~/.config/autostart
echo "$ENTRY" > ~/.local/share/applications/kale.desktop   # the Menu
echo "$ENTRY" > ~/.config/autostart/kale.desktop           # start when you log in

if [ -d ~/Desktop ]; then                                   # the desktop icon
    echo "$ENTRY" > ~/Desktop/kale.desktop
    chmod +x ~/Desktop/kale.desktop
    gio set ~/Desktop/kale.desktop metadata::trusted true 2>/dev/null || true
fi

echo "Done. Kale is in the Menu and on your desktop, and starts 20 seconds after you log in."
echo "To stop it starting by itself: Menu -> Startup Applications -> switch Kale off."
