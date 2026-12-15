#!/usr/bin/env bash
# start_kale.sh - starts Kale in its own window, with everything on.
# The desktop icon, the Menu entry and start-up all run this.
cd "$(dirname "$0")"
ICON="$PWD/assets/kale-icon-256.png"
mkdir -p ~/.kale

say() {  # a pop-up notification (or a printed line if that's not available)
    notify-send -i "$ICON" "$1" "$2" 2>/dev/null || echo "$1: $2"
}

if pgrep -f "kale.py --(window|listen)" > /dev/null; then
    say "Kale" "Kale's already running."
    exit 0
fi

source .venv/bin/activate
if ! python -c "import tkinter" 2>/dev/null; then
    say "Kale needs one more thing" "Open a terminal and run: sudo apt install python3-tk"
    exit 1
fi

# Everything Kale prints goes to ~/.kale/kale.log (handy if something breaks)
if ! python kale.py --window --gestures >> ~/.kale/kale.log 2>&1; then
    say "Kale stopped" "Something went wrong. Details are in ~/.kale/kale.log"
fi
