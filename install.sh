#!/bin/zsh
# Install bugzip:
#   1. symlink ~/.local/bin/bugzip -> this repo's bugzip.py
#   2. build a signed "Bugzip" Shortcut that runs it, and open it so Shortcuts imports it
#
#   ./install.sh               install (or update) both
#   ./install.sh --no-shortcut only the command
#   ./install.sh --uninstall   remove the symlink (delete the Shortcut by hand in Shortcuts.app)
set -e
REPO="${0:A:h}"
BIN="$HOME/.local/bin"
NAME="Bugzip"

if [[ "$1" == "--uninstall" ]]; then
  rm -f "$BIN/bugzip"
  echo "Removed $BIN/bugzip. Delete the \"$NAME\" shortcut in Shortcuts.app yourself."
  exit 0
fi

# 1. command
mkdir -p "$BIN"
chmod +x "$REPO/bugzip.py"
ln -sfn "$REPO/bugzip.py" "$BIN/bugzip"
echo "OK  $BIN/bugzip -> $REPO/bugzip.py"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "NOTE $BIN is not in your PATH (the Shortcut does not need it; the terminal does)." ;;
esac

[[ "$1" == "--no-shortcut" ]] && exit 0

# 2. Shortcut
if shortcuts list 2>/dev/null | grep -qx "$NAME"; then
  echo "OK  Shortcut \"$NAME\" already exists (it calls $BIN/bugzip, so nothing to update)."
  exit 0
fi
TMP="$(mktemp -d)"
/usr/bin/python3 - "$TMP/unsigned.shortcut" <<'EOF'
import plistlib, sys
wf = {
    "WFWorkflowClientVersion": "2607.0.2",
    "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900",
    "WFWorkflowIcon": {"WFWorkflowIconStartColor": 463140863, "WFWorkflowIconGlyphNumber": 59511},
    "WFWorkflowTypes": ["MenuBar"],
    "WFWorkflowInputContentItemClasses": [],
    "WFWorkflowImportQuestions": [],
    "WFWorkflowActions": [{
        "WFWorkflowActionIdentifier": "is.workflow.actions.runshellscript",
        "WFWorkflowActionParameters": {
            "Script": "$HOME/.local/bin/bugzip",
            "Shell": "/bin/zsh",
            "InputMode": "to stdin",
        },
    }],
}
with open(sys.argv[1], "wb") as f:
    plistlib.dump(wf, f, fmt=plistlib.FMT_BINARY)
EOF
shortcuts sign --mode anyone --input "$TMP/unsigned.shortcut" --output "$TMP/$NAME.shortcut"
open "$TMP/$NAME.shortcut"
cat <<MSG

Shortcuts.app opened an import window: click "Add Shortcut".
Then, in Shortcuts.app, select "$NAME" > (i) details panel:
  - check   "Pin in Menu Bar"        -> the button in the menu bar
  - click   "Add Keyboard Shortcut"  -> e.g. ctrl-option-B
First run: allow scripts in Shortcuts > Settings > Advanced > "Allow Running Scripts".
MSG
