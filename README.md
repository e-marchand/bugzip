# bugzip

Shrinks a 4D bug-base export (the markdown export of an `ACIxxxxxxx` bug) before you paste it into
an AI assistant (Copilot, Claude, ChatGPT…), a chat or a ticket. Copy the bug, click **Bugzip** in the menu bar, then paste.

Measured on 845 real bug exports, the median bug is **76% shorter** (half of them between 70% and
80%). Big bugs shrink the most, so **89%** of all characters are removed across the 845. The
description and every human comment are kept.

> [!NOTE]
> **Not everything is deleted: big blocks are moved to files.** Stack traces and very long texts
> (merge-request or build logs, crash dumps, emails over 80 lines) are written to side files and
> replaced by their path, e.g. `[stack, 53 lines -> /tmp/bugzip/ACI0106307/01-stack.txt]`.
> A **local** assistant (Claude Code, Copilot in VS Code…) can open that file when it needs it.
> A web chat can't, so paste the file too if it matters.
> In the measures below, moved text counts as removed. It is 78 of the 845 bugs and about 1M of the
> 26.8M characters removed, plus a single bug with a 12.5M-character dump.

![bugzip on 845 real bug exports: median 76% shorter, 89% of all characters removed](docs/stats.png)

## Installation on macOS (first time)

```sh
git clone https://github.com/e-marchand/bugzip.git ~/bugzip     # any folder works
cd ~/bugzip
./install.sh
```

`install.sh` does two things:

1. **Command**: links `~/.local/bin/bugzip` to `bugzip.py` in this folder, so a `git pull` updates it.
2. **Shortcut**: builds a signed "Bugzip" shortcut and opens it in **Shortcuts.app**. Click **Add Shortcut**.

Then make the button. This step can't be scripted:

1. In Shortcuts.app, select **Bugzip** and open the **ⓘ** (details) panel.
2. Turn on **Pin in Menu Bar**. The Shortcuts icon appears in the menu bar; Bugzip is in its menu.
3. Optional: click **Add Keyboard Shortcut** (e.g. `⌃⌥B`). This is faster than the menu bar.
4. First run only: turn on **Shortcuts › Settings › Advanced › Allow Running Scripts** and accept
   the permission prompt.

If the import fails, create the shortcut by hand: new shortcut, add the **Run Shell Script** action
with the script `~/.local/bin/bugzip`, name it Bugzip, then follow the steps above.

Requirements: macOS 12 or later and `/usr/bin/python3` (Xcode Command Line Tools). No pip packages.

Update: `git pull`, nothing else to do. Uninstall: `./install.sh --uninstall`, then delete the
shortcut in Shortcuts.app.

## Installation on Windows (first time)

In PowerShell:

```powershell
winget install Python.Python.3.12      # if Python 3 is not installed yet (no pip packages needed)
git clone https://github.com/e-marchand/bugzip.git $HOME\bugzip
cd $HOME\bugzip
powershell -ExecutionPolicy Bypass -File install.ps1
```

`install.ps1` creates a **Bugzip** shortcut in the Start menu that runs `bugzip.py` from this folder
with `pythonw.exe`, so no console window opens. The shortcut has the hotkey **`Ctrl+Alt+B`**; choose
another with `-Hotkey "Ctrl+Alt+Z"`.

- **Button**: Start › right-click **Bugzip** › **Pin to taskbar**.
- If the hotkey does nothing, sign out and back in once. Windows loads hotkeys at login.
- The clipboard is read and written with PowerShell's `Get-Clipboard` / `Set-Clipboard`. The result
  appears as a notification in the corner of the screen.

Update: `git pull`, nothing else to do. Uninstall:
`powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall`.

## Usage

| | |
|---|---|
| menu bar **Bugzip** / keyboard shortcut | clipboard → compressed clipboard, with a notification like `11200 -> 2400 chars (21%)` |
| `bugzip` | same, from a terminal (Windows: `py bugzip.py`) |
| `bugzip FILE.md` / `bugzip -` | print the result for a file / stdin, clipboard untouched |
| `bugzip -o DIR PATH…` / `bugzip -i PATH…` | a whole folder: copies under DIR / in place (below) |

If the clipboard doesn't contain a bug export, it is left unchanged.

### A whole folder of exports

```sh
bugzip -o ~/bugs-small ~/bugs      # compressed copies under ~/bugs-small, same sub-folders
bugzip -i ~/bugs                   # rewrite the files in place (no undo: keep a copy or use git)
```

Paths can be files or folders; folders are searched recursively for `*.md`. Big blocks such as stack
traces go next to each file, in a folder named after it, and the pointer in the .md is relative:

```
ACI0106307.md                    [stack, 53 lines -> ACI0106307/bugzip-01-stack.txt]
ACI0106307/bugzip-01-stack.txt
ACI0106307/attachment.zip        already there: untouched, bugzip only replaces its bugzip-* files
```

Files that aren't bug exports, including ones already compressed, are skipped, so running
it twice is harmless.

## What it removes

- **Header fields**: fields that are `_not available_`, `0` or `false` are dropped. The rest fit on 3–4
  lines (product/version/build, PM/Dev/Test status, dates).
- **Title**: shown once (the export repeats it in the header, the main heading, the Summary and
  every email subject).
- **Description**: kept. Template headings are shortened ("Systems or/and 4D versions…" → "Happens on:").
- **Original report (as submitted)**: dropped when it is the description with line breaks removed.
- **Emails**:
  - Lines already seen are removed: the description pasted back in the registration and assignment
    emails, and the notification copies.
  - Bug-base boilerplate is removed: "Thank you for your report", Product/Version tables,
    `--Follow--`, `||` blocks, "CAUTION: this email originated outside…".
  - Quoted replies are cut (`-----Original Message-----`, `On … wrote:`, `>` lines).
  - Senders are shown by name only, without email addresses or dates.
  - Status notifications become one line: `bug manager -> X`, `Developer Status: Queued -> Fixed`,
    `duplicate of ACI…`, `published`…
- **4D error call chains** (pretty-printed JSON) become one line: `a:11 < b:12 [development]`.
- **Big blocks**: stack traces (8+ lines that look like a stack) and any text over 80 lines are written
  to `/tmp/bugzip/<ACI>/NN-kind.txt` and replaced by `[stack, 42 lines -> /tmp/bugzip/…]`.
  `/tmp` is emptied when the Mac restarts. On Windows the folder is `%TEMP%\bugzip`. Set
  `BUGZIP_OUT_DIR` to use another folder.

Settings (thresholds, keeping dates or names) are at the top of `bugzip.py`.

## Development

```sh
python3 -m unittest discover tests                       # synthetic fixture only
BUGZIP_UPDATE=1 python3 -m unittest discover tests       # accept a changed output
python3 tests/run_corpus.py /path/to/real/exports        # crashes, ratio, slowest files
python3 tests/run_corpus.py /path/to/exports --out /tmp/bz-out   # also write each result
python3 tests/corpus_stats.py /path/to/exports           # out/stats.json (per ACI) + out/stats.png
cp out/stats.png docs/stats.png                          # update the README graph (never commit stats.json)
```

### Confidentiality

This repo is public: it must hold **no real bug data**.

- `tests/fixtures/sample.md` is made up (fake names, fake bug number, `example.com` addresses).
  Keep it that way when you add cases: rewrite real cases with fake data.
- Keep real exports outside the repo and pass their folder to `tests/run_corpus.py`.
  `.gitignore` also blocks `ACI*.md`, `corpus/`, `samples/` and `local/` in case one is dropped here.
- Check `git status` before committing.
