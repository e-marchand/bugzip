#!/usr/bin/env python3
"""bugzip: compress a 4D bug-base markdown export, usually held in the clipboard.

  bugzip            read clipboard, compress, write back to clipboard (+ notification)
  bugzip FILE       compress FILE, print to stdout
  bugzip -          read stdin, print to stdout
  bugzip -o OUT PATH...   batch: compressed copies of PATH (files or folders, *.md) under OUT
  bugzip -i PATH...       batch: rewrite the files in place

In batch mode, stack traces and other big blocks go next to each file, in a folder named
after it: ACI0106307.md -> ACI0106307/bugzip-01-stack.txt (only bugzip-* files are touched
there, so attachments already in that folder are safe). Files that are not bug exports,
including already compressed ones, are skipped: running it twice is harmless.

See README.md for what is removed and how to get a menu-bar button.
"""
import argparse
import difflib
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

WINDOWS = sys.platform == "win32"

# ---------------------------------------------------------------- settings

OUT_DIR = os.environ.get("BUGZIP_OUT_DIR") or (
    os.path.join(tempfile.gettempdir(), "bugzip") if WINDOWS else "/tmp/bugzip")
STACK_MIN_LINES = 8        # consecutive stack-looking lines before externalizing
BODY_MAX_LINES = 80        # any body longer than this is externalized
BODY_KEEP_LINES = 12       # lines kept inline when a body is externalized
KEEP_EMAIL_DATES = False   # True: "12-08 name: ..." in history
KEEP_EMAIL_NAMES = True
DEDUPE_MIN_CHARS = 40      # a single already-seen line is removed only if at least this long
DEDUPE_MIN_RUN = 3         # ... or if part of a run of this many already-seen lines

EMPTY = {"", "_not available_", "0", "false", "none", "null"}

BOILERPLATE = re.compile("|".join([
    r"^thank you for (your|sending this bug) report",
    r"^your report has been registered",
    r"^any further information or communication",
    r"^this mail is sent by .* from bugbase",
    r"^this bug was not previously assigned",
    r"^caution: this email originated outside",
    r"^--follow--$",
    r"^you're receiving this email because",
    r"^—$",
    r"^this email to inform you that ",
    r"^bug number\s*:\s*aci\d+\s*$",
    r"^-{5,}$",
    r"^(reference|from|email|subsidiary|product|version|platform|level|priority|classification)\s*:",
]), re.I)

QUOTE_START = re.compile("|".join([
    r"^-{2,}\s*(original message|message d'origine|forwarded message|message transf)",
    r"^(on|le)\s.{5,200}(wrote|a écrit)\s*:\s*$",
    r"^_{10,}\s*$",
]), re.I)
QUOTE_FROM = re.compile(r"^\s*(from|de)\s*:", re.I)
QUOTE_FROM_NEXT = re.compile(r"^\s*(sent|envoyé|date|to|à)\s*:", re.I)

TEMPLATE_SHORTEN = [
    ("Systems or/and 4D versions or/and hardware where the bug happens:", "Happens on:"),
    ("Systems or/and 4D versions or/and hardware where the bug doesn't happen:", "Doesn't happen on:"),
    ("STEPS TO REPRODUCE THE BUG:", "STEPS:"),
]

STACK_LINE = re.compile(
    r"^\s*(\d+\s+\S+\s+0x[0-9a-fA-F]+"     # macOS crash frame
    r"|at\s+\S+[\(\[]"                      # java/js/.net frame
    r"|#\d+\s"                              # gdb/lldb frame
    r"|frame #\d+"                          # lldb
    r"|Thread \d+"                          # thread header
    r"|0x[0-9a-fA-F]{6,}"                   # raw address
    r"|\S+\.(cpp|h|mm|c|swift|4dm):\d+"     # file:line
    r"|\S+!\S+\+0x[0-9a-fA-F]+"             # windows module!func+0x
    r"|\d+\t\S+\t.*\+0x[0-9a-fA-F]+"         # windows dump: "0<TAB>libcef<TAB>func+0x159017f"
    r"|-?\s*Thread #\d+"                   # windows dump thread header
    r"|Module\s+Function\s+File"           # windows dump table header
    r"|[A-Za-z]:\\\S+"                     # windows source path in a dump
    r"|\S*\.(cc|cpp|cxx|h|hpp|mm|m|c)\s+\d+\s*$"   # "file.cc<TAB>106" (wrapped path tail)
    r")"
)


# bug-base notification subjects -> short form (first match wins)
SUBJECT_RULES = [
    (r"^.+? has chosen (.+?) as (?:the |a )?(.+?) related to the bug.*$", r"\2 -> \1"),
    (r'^The (.+?) of this bug goes from\s+"(.*?)"\s+to\s+"(.*?)".*$', r"\1: \2 -> \3"),
    (r'^The (.+?) of this bug goes directly to\s+"(.*?)".*$', r"\1: -> \2"),
    (r'^(.*?)\s*statut de ce bug passe de\s+"(.*?)"\s+à\s+"(.*?)".*$', r"\1 status: \2 -> \3"),
    (r'^Priority:\s*"(.*?)"\s*-+>\s*"(.*?)".*$', r"Priority: \1 -> \2"),
    (r"^A comment added by .*$", r""),
    (r"^.+? has added the following enclosure\(s\).*$", r"enclosures:"),
    (r"^.+? has set a business priority.*$", r"business priority set"),
    (r"^.+? has set a warning.*$", r"warning set"),
    (r"^.+? has set the forecasts? (.+?) (?:pour|for) (?:le|the) bug.*$", r"forecast \1"),
    (r"^The bug ACI\d+ has been defined by .+? as a duplicate of the bug (ACI\d+).*$", r"duplicate of \1"),
    (r"^.+? has chosen not to publish the bug.*$", r"not published"),
    (r"^.+? has chosen to publish the bug.*$", r"published"),
    (r"^.+? has assigned this bug to (?:himself|herself|themselves).*$", r"self-assigned"),
]

STACK_GLUE = re.compile(r"^\s*\d*\s*$")   # blank or lone number between two stack lines

# ---------------------------------------------------------------- helpers

def norm(line):
    return re.sub(r"\s+", " ", line).strip().lower()


def key(s):
    """punctuation/space-insensitive comparison key"""
    return re.sub(r"[^0-9a-z]", "", s.lower())


def clean_name(s):
    s = re.sub(r"\\?<[^>]*>", "", s).replace("\\", "").strip()
    s = re.sub(r"\s+from BugBase$", "", s, flags=re.I)
    return "" if "@" in s else s


def unescape_md(s):
    return re.sub(r"\\([_*<>\[\]#`|])", r"\1", s)


def strip_fence(body):
    m = re.search(r"```[^\n]*\n(.*?)\n?```", body, re.S)
    return m.group(1) if m else body


def tidy(text):
    out, blank = [], False
    for l in (l.rstrip() for l in text.splitlines()):
        if not l.strip():
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(l)
            blank = False
    while out and not out[-1]:
        out.pop()
    ind = [len(l) - len(l.lstrip()) for l in out if l.strip()]
    d = min(ind) if ind else 0
    return "\n".join(l[d:] for l in out)


def compact_call_chains(text):
    """'Call chain:' + pretty JSON array -> one line 'a:11 [db] < b:12 < ...'"""
    out, pos = [], 0
    for m in re.finditer(r"Call chain:\s*\[", text):
        if m.start() < pos:
            continue
        start = m.end() - 1
        depth, i = 0, start
        while i < len(text):
            c = text[i]
            if c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        try:
            frames = json.loads(text[start:i + 1])
            parts = []
            for f in frames:
                s = "%s:%s" % (f.get("name", "?"), f.get("line", "?"))
                if f.get("database") and f.get("database") != "runtime":
                    s += " [%s]" % f["database"]
                parts.append(s)
            out.append(text[pos:m.start()] + "Call chain: " + " < ".join(parts))
            pos = i + 1
        except (ValueError, AttributeError):
            continue
    out.append(text[pos:])
    return "".join(out)


def cut_quoted(lines):
    """drop the quoted previous message of a reply, and '>' lines"""
    for i, l in enumerate(lines):
        s = l.strip()
        if QUOTE_START.match(s) or (QUOTE_FROM.match(s) and any(
                QUOTE_FROM_NEXT.match(x) for x in lines[i + 1:i + 4])):
            lines = lines[:i]
            break
    return [l for l in lines if not l.lstrip().startswith((">", "||"))]


def similar(a, b):
    a, b = key(a), key(b)
    if not a or not b:
        return not a and not b
    if a in b or b in a:
        return True
    if max(len(a), len(b)) > 20000:
        return False
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.9


class Externalizer:
    """Collects big blocks to write as <dir>/<prefix>NN-kind.txt; process() returns the text
    with pointer lines. Nothing touches the disk before flush().

    own_dir=True: dir belongs to bugzip (e.g. /tmp/bugzip/ACI...) and is emptied on flush.
    own_dir=False: dir may hold other files (attachments): only <prefix>* files are replaced.
    link_base: pointers are written relative to this folder (default: absolute paths)."""

    def __init__(self, dir, prefix="", own_dir=True, link_base=None):
        self.dir, self.prefix, self.own_dir, self.link_base = dir, prefix, own_dir, link_base
        self.n = 0
        self.pending = []

    def write(self, kind, text):
        self.n += 1
        name = "%s%02d-%s.txt" % (self.prefix, self.n, kind)
        self.pending.append((name, text))
        path = os.path.join(self.dir, name)
        return os.path.relpath(path, self.link_base).replace(os.sep, "/") if self.link_base else path

    def flush(self):
        if self.own_dir:
            shutil.rmtree(self.dir, ignore_errors=True)
        else:
            for old in glob.glob(os.path.join(glob.escape(self.dir), self.prefix + "*.txt")):
                os.remove(old)
        if self.pending:
            os.makedirs(self.dir, exist_ok=True)
            for name, text in self.pending:
                with open(os.path.join(self.dir, name), "w", encoding="utf-8") as f:
                    f.write(text + "\n")
        elif not self.own_dir and os.path.isdir(self.dir) and not os.listdir(self.dir):
            os.rmdir(self.dir)

    def process(self, text, label):
        lines = text.splitlines()
        out, i = [], 0
        while i < len(lines):
            j = i
            while j < len(lines) and (STACK_LINE.match(lines[j]) or
                                      (j > i and STACK_GLUE.match(lines[j]) and
                                       j + 1 < len(lines) and STACK_LINE.match(lines[j + 1]))):
                j += 1
            if j - i >= STACK_MIN_LINES:
                p = self.write("stack", "\n".join(lines[i:j]))
                out.append(lines[i].strip())
                out.append("[stack, %d lines -> %s]" % (j - i, p))
                i = j
            else:
                out.append(lines[i])
                i += 1
        if len(out) > BODY_MAX_LINES:
            p = self.write(label, text)
            out = out[:BODY_KEEP_LINES] + ["[... %d lines total -> %s]" % (len(lines), p)]
        return "\n".join(out)


# ---------------------------------------------------------------- parsing

def parse_front_matter(text):
    m = re.match(r"\s*---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] == '"':
            v = re.sub(r'\\(.)', r'\1', v[1:-1])
        fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def split_sections(text):
    """ordered list of ('## Name' without counts, content)"""
    return [(re.sub(r"\s*\(\d+\)\s*$", "", m.group(1)).strip(), m.group(2))
            for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.S | re.M)]


def parse_emails(section):
    emails = []
    for m in re.finditer(r"^### Email \d+\n(.*?)(?=^### Email \d+|\Z)", section, re.S | re.M):
        block = m.group(1)
        hdr = {}
        for k in ("Date", "From", "To", "Subject"):
            mm = re.search(r"^\*\*%s:\*\*\s*(.*)$" % k, block, re.M)
            hdr[k] = mm.group(1).strip() if mm else ""
        body = strip_fence(block) if "```" in block else ""
        emails.append((hdr, body))
    return emails


def titlelike(s, title):
    k, t = key(s), key(title)
    if not k:
        return True
    if k == t or (len(k) >= 15 and (k in t or t in k)):
        return True
    return difflib.SequenceMatcher(None, k, t, autojunk=False).ratio() > 0.75


STATUS_LINE = re.compile(r'^The .+? of this bug goes (from|directly to) "', re.I)


def short_subject(subj, bug, title):
    s = unescape_md(subj)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"^\s*(QASUP|RE|FW|FWD|TR|AW|UID\d+\s*-)\s*:?\s*", "", s, flags=re.I)
        s = re.sub(r"^\s*\*+[^*]*\*+\s*:?\s*", "", s)
        if bug:
            s = re.sub(r"^\s*%s\s*:?\s*" % re.escape(bug), "", s)
    if titlelike(s, title):
        return ""
    if bug and bug in s:   # "20 *** 20 R8 *** : ACI0105460: <title>"
        pre, _, post = s.partition(bug)
        if titlelike(post, title):
            s = re.sub(r"[*:]+", " ", pre)
    for rx, rp in SUBJECT_RULES:
        new = re.sub(rx, rp, s, flags=re.I)
        if new != s:
            s = new
            break
    s = re.sub(r"\s*\b(for|on|to|of|pour) (the|le) bug ACI\d+\s*[.:]?\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip()


def dedupe(lines, seen, drop_keys, blob=""):
    """remove lines already seen: long ones always, short ones only inside a run.
    blob: key() of the description, to catch copies wrapped differently"""
    n = [norm(l) for l in lines]
    is_seen = [bool(x) and (x in seen or key(x) in drop_keys or
                            (len(key(x)) >= 12 and key(x) in blob)) for x in n]
    remove = [False] * len(lines)
    i = 0
    while i < len(lines):
        if not is_seen[i]:
            i += 1
            continue
        j, run = i, []
        while j < len(lines) and (is_seen[j] or not n[j]):
            if n[j]:
                run.append(j)
            j += 1
        for k in run:
            if (len(run) >= DEDUPE_MIN_RUN or len(n[k]) >= DEDUPE_MIN_CHARS or
                    key(n[k]) in drop_keys or len(key(n[k])) >= DEDUPE_MIN_CHARS):
                remove[k] = True
        i = j
    kept = []
    for l, x, r in zip(lines, n, remove):
        if r or (x and BOILERPLATE.search(l.strip())):
            continue
        kept.append(l)
    for x in n:
        if x:
            seen.add(x)
    return kept


# ---------------------------------------------------------------- main

def compress(text, ext=None):
    """Compressed text, or None if text is not a bug export. Big blocks: with ext=None they are
    written at once under OUT_DIR/<bug>/; with an Externalizer, the caller calls ext.flush()."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")   # Windows clipboard
    fm, rest = parse_front_matter(text)
    bug = fm.get("bug_number", "")
    if not bug:
        m = re.search(r"^# Bug (ACI\d+)", text, re.M)
        bug = m.group(1) if m else ""
    if not bug:
        return None
    secs = split_sections(rest)
    sec = dict(secs)
    title = fm.get("title") or unescape_md(strip_fence(sec.get("Summary", "")).strip())
    own_ext = ext is None
    if own_ext:
        ext = Externalizer(os.path.join(OUT_DIR, bug))

    def g(k):
        v = fm.get(k, "")
        return "" if v.lower() in EMPTY else v

    out = ["# %s - %s" % (bug, title)]
    build = g("build_version")
    head = " ".join(x for x in [g("product"), re.sub(r"^4D ", "", g("version")) +
                                (" (%s)" % build if build else "")] if x)
    out.append(" | ".join(x for x in [head, g("platform"), g("priority"),
                                      g("classification"), g("origin")] if x))
    st = " | ".join("%s: %s" % (k, g(f)) for k, f in
                    [("PM", "pm_status"), ("Dev", "developer_status"), ("Test", "tester_status")] if g(f))
    if g("business_priority"):
        st += " | BUSINESS PRIORITY"
    if st:
        out.append(st)
    d = " | ".join("%s %s" % (lbl, g(k)) for lbl, k in
                   [("created", "creation_date"), ("fixed", "fix_date"), ("fix in", "fix_version"),
                    ("release", "fix_release"), ("master", "master_number"), ("feature", "feature_id")]
                   if g(k))
    if d:
        out.append(d)

    seen, meta = set(), []
    drop_keys = {key(title), key(bug + title)}
    raw_desc = tidy(compact_call_chains(strip_fence(sec.get("Description", ""))))
    if raw_desc:
        desc = raw_desc
        for a, b in TEMPLATE_SHORTEN:
            desc = desc.replace(a, b)
        for l in raw_desc.splitlines() + desc.splitlines():
            if norm(l):
                seen.add(norm(l))
        out += ["", ext.process(desc, "description")]
    blob = key(raw_desc)

    hist, seen_subj = [], set()
    for name, body in secs:
        if name in ("Summary", "Description"):
            continue
        if name == "Related URLs":
            urls = re.findall(r"<(https?://[^>]+)>", body)
            if urls:
                meta.append("URLs: " + " ".join(urls))
        elif name == "Themes":
            t = " ".join(strip_fence(body).split())
            if t:
                meta.append("Themes: " + t)
        elif name.startswith("Builds"):
            for l in tidy(body).splitlines():
                l = re.sub(r"\s*—\s*effective: false", "", l.lstrip("- ").strip())
                if l:
                    meta.append("Build: " + l.replace(" — ", " | "))
        elif name.startswith("Original report"):
            m = re.search(r"\*\*Summary:\*\*\s*```[^\n]*\n(.*?)```", body, re.S)
            if m and key(m.group(1)) != key(title):
                meta.append("Original summary: " + " ".join(m.group(1).split()))
            m = re.search(r"\*\*Description:\*\*\s*```[^\n]*\n(.*?)```", body, re.S)
            if m:
                blob += key(m.group(1))
            if m and not similar(m.group(1), raw_desc):
                out += ["", "## Original description", ext.process(tidy(m.group(1)), "original")]
        elif name == "Emails":
            for hdr, ebody in parse_emails(body):
                subj = short_subject(hdr["Subject"], bug, title)
                if key(subj) in seen_subj:
                    subj = ""
                elif subj and not subj.endswith(":") and "->" not in subj:
                    seen_subj.add(key(subj))
                lines = cut_quoted(tidy(compact_call_chains(ebody)).splitlines())
                text = tidy("\n".join(dedupe(lines, seen, drop_keys, blob)))
                who = clean_name(hdr["From"])
                if not who and all(STATUS_LINE.match(l) or not l.strip() for l in text.splitlines()):
                    continue   # unsigned copy of a status notification sent separately
                if not subj and not text:
                    continue
                if not KEEP_EMAIL_NAMES:
                    who = ""
                when = hdr["Date"][5:10] if KEEP_EMAIL_DATES and hdr["Date"] else ""
                lead = " ".join(x for x in [when, who] if x)
                lead = lead + ": " + subj if lead and subj else lead or subj
                if not text:
                    hist.append("- " + lead)
                    continue
                text = ext.process(text, "email")
                if "\n" in text or subj:
                    hist.append("- " + (lead or "(no subject)") + "\n" +
                                "\n".join("  " + l if l else "" for l in text.splitlines()))
                else:
                    hist.append("- " + (lead + ": " if lead else "") + text)
        elif body.strip():
            out += ["", "## " + name, ext.process(tidy(strip_fence(body)), key(name)[:20] or "section")]
    if meta:
        out += [""] + meta
    if hist:
        out += ["", "## History"] + hist
    if own_ext:
        ext.flush()
    return "\n".join(out).strip() + "\n"


# ---------------------------------------------------------------- platform: clipboard, notification

NO_WINDOW = 0x08000000   # CREATE_NO_WINDOW: no console flash when run by pythonw.exe


def powershell(script, **kw):
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                          creationflags=NO_WINDOW, **kw)


def get_clipboard():
    if WINDOWS:
        out = powershell("[Console]::OutputEncoding = [Text.Encoding]::UTF8; Get-Clipboard -Raw",
                         capture_output=True).stdout
        return out.decode("utf-8", "replace")
    env = dict(os.environ, LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    return subprocess.run(["pbpaste"], capture_output=True, env=env).stdout.decode("utf-8", "replace")


def set_clipboard(text):
    if WINDOWS:
        # via a UTF-8 file: piping to PowerShell 5.1 would go through the ANSI code page
        fd, path = tempfile.mkstemp(suffix=".txt", prefix="bugzip-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        try:
            powershell("Set-Clipboard -Value (Get-Content -Raw -Encoding UTF8 -LiteralPath '%s')"
                       % path.replace("'", "''"), check=True)
        finally:
            os.remove(path)
        return
    env = dict(os.environ, LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    subprocess.run(["pbcopy"], input=text.encode("utf-8"), env=env, check=True)


def notify(msg):
    if WINDOWS:
        script = ("Add-Type -AssemblyName System.Windows.Forms, System.Drawing; "
                  "$n = New-Object System.Windows.Forms.NotifyIcon; "
                  "$n.Icon = [System.Drawing.SystemIcons]::Information; $n.Visible = $true; "
                  "$n.ShowBalloonTip(4000, 'bugzip', '%s', 'Info'); "
                  "Start-Sleep -Seconds 5; $n.Dispose()" % msg.replace("'", "''"))
        subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                         creationflags=NO_WINDOW)   # not waited for: the script returns at once
        return
    subprocess.run(["osascript", "-e", 'display notification "%s" with title "bugzip"'
                    % msg.replace('"', "'")], check=False)


# ---------------------------------------------------------------- batch

def collect_md(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += [(f, os.path.relpath(f, p)) for f in
                      sorted(glob.glob(os.path.join(glob.escape(p), "**", "*.md"), recursive=True))]
        elif os.path.isfile(p):
            files.append((p, os.path.basename(p)))
        else:
            sys.exit("bugzip: no such file or folder: %s" % p)
    return files


def batch(paths, out_dir=None):
    """Compress every *.md in paths, into out_dir (mirroring folders) or in place."""
    done = skipped = tin = tout = 0
    for src_path, rel in collect_md(paths):
        dst = os.path.join(out_dir, rel) if out_dir else src_path
        with open(src_path, encoding="utf-8", errors="replace") as f:
            src = f.read()
        base = os.path.dirname(os.path.abspath(dst))
        stem = os.path.splitext(os.path.basename(dst))[0]
        ext = Externalizer(os.path.join(base, stem), prefix="bugzip-", own_dir=False, link_base=base)
        res = compress(src, ext)
        if res is None:
            skipped += 1
            continue
        os.makedirs(base, exist_ok=True)
        ext.flush()
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(res)
        done += 1
        tin += len(src)
        tout += len(res)
    print("%d compressed, %d skipped (not a bug export or already compressed)" % (done, skipped))
    if done:
        print("%d -> %d chars (%d%% removed)%s" % (tin, tout, round(100 * (1 - tout / tin)),
                                                  "" if out_dir is None else ", written to " + out_dir))


def main():
    ap = argparse.ArgumentParser(prog="bugzip", description=__doc__.strip(),
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="FILE or '-' (print result), or files/folders with -o/-i")
    ap.add_argument("-o", "--out", metavar="DIR", help="batch: write compressed copies under DIR")
    ap.add_argument("-i", "--in-place", action="store_true", help="batch: rewrite the files in place")
    a = ap.parse_args()

    if a.out or a.in_place:
        if a.out and a.in_place:
            ap.error("choose -o DIR or -i, not both")
        if not a.paths:
            ap.error("give the files or folders to compress")
        batch(a.paths, a.out)
        return
    if a.paths:
        if len(a.paths) > 1 or os.path.isdir(a.paths[0]):
            ap.error("several files or a folder: use -o DIR (copies) or -i (in place)")
        for stream in (sys.stdin, sys.stdout):   # Windows consoles default to an ANSI code page
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
        src = sys.stdin.read() if a.paths[0] == "-" else open(a.paths[0], encoding="utf-8").read()
        res = compress(src)
        sys.stdout.write(res if res is not None else src)
        return
    src = get_clipboard()
    res = compress(src)
    if res is None:
        notify("Clipboard is not a bug export: left unchanged")
        return
    set_clipboard(res)
    notify("%d -> %d chars (%d%%)" % (len(src), len(res), 100 * len(res) // max(len(src), 1)))


if __name__ == "__main__":
    main()
