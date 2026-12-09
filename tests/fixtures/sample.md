---
bug_number: "ACI0000001"
title: "Open arrow: \"recent\" menu error with Windows path in .4DLink"
product: "4D - 4D Server"
version: "4D 20 R9"
build_version: "100000"
platform: "Windows"
priority: "Standard"
classification: "UI/Usability"
origin: "TAOW"
pm_status: "Queued"
developer_status: "Queued"
tester_status: "Verified and reproducible"
feature_id: 0
master_number: _not available_
business_priority: false
creation_date: 2026-01-02
dev_sending_date: _not available_
dev_fix_date: _not available_
checking_date: 2026-01-02
regress_date: _not available_
fix_date: _not available_
fix_version: _not available_
fix_release: _not available_
---

# Bug ACI0000001 — Open arrow: "recent" menu error with Windows path in .4DLink

## Summary
```
Open arrow: "recent" menu error with Windows path in .4DLink
```

## Description
```
CONTEXT:

  Systems or/and 4D versions or/and hardware where the bug happens:
    - Windows 11
    - 4D 20 R9 build 100000: Windows path in a .4DLink (error at line 58)
  Systems or/and 4D versions or/and hardware where the bug doesn't happen:
    - Any version when every .4DLink in Favorites uses a file:///C:/... URL

SUMMARY:

  Clicking the small arrow next to "Open" in the toolbar raises runtime errors
  when a .4DLink file has a structure_file written as a Windows path.

STEPS TO REPRODUCE THE BUG:

  1. Create a project, e.g. C:\Test\demo\Project\demo.4DProject.
  2. Create a .4DLink in the Favorites folder pointing to it with a Windows path.
  3. Click the small arrow next to "Open" in the toolbar.

ACTUAL RESULT:

  Runtime error "A valid posix path was expected".

EXPECTED RESULT:

  The menu opens.
```

## Original report (as submitted)
**Summary:**
```
Open arrow: "recent" menu error with Windows path in .4DLink
```

**Description:**
```
CONTEXT:  Systems or/and 4D versions or/and hardware where the bug happens:    - Windows 11    - 4D 20 R9 build 100000: Windows path in a .4DLink (error at line 58)  Systems or/and 4D versions or/and hardware where the bug doesn't happen:    - Any version when every .4DLink in Favorites uses a file:///C:/... URLSUMMARY:  Clicking the small arrow next to "Open" in the toolbar raises runtime errors  when a .4DLink file has a structure_file written as a Windows path.STEPS TO REPRODUCE THE BUG:  1. Create a project, e.g. C:\Test\demo\Project\demo.4DProject.  2. Create a .4DLink in the Favorites folder pointing to it with a Windows path.  3. Click the small arrow next to "Open" in the toolbar.ACTUAL RESULT:  Runtime error "A valid posix path was expected".EXPECTED RESULT:  The menu opens.
```

## Builds / fix status

- Version 20 R9 — build 100000 — status Verified and reproducible — effective: false

## Related URLs
- <https://example.com/cases/1>

## Themes
```
Project ; Favorites
```

## Emails (7)

### Email 1
**Date:** 2026-01-02 12:00:00
**From:** qa@example.com
**To:** Alice Martin \<alice@example.com\>
**Subject:** ACI0000001: Open arrow: "recent" menu error with Windows path in .4DLink

```
Thank you for your report.
Your report has been registered under ACI0000001. Please keep this number for reference.
Any further information or communication about this bug will be processed more rapidly if the mail is sent to qa@example.com and if it contains the bug number ACI0000001 in the subject.
------------------------------------------------------------------------
Product:    4D - 4D Server
Version:    20 R9
------------------------------------------------------------------------
CONTEXT:

  Systems or/and 4D versions or/and hardware where the bug happens:
    - Windows 11
    - 4D 20 R9 build 100000: Windows path in a .4DLink (error at line 58)

SUMMARY:

  Clicking the small arrow next to "Open" in the toolbar raises runtime errors
  when a .4DLink file has a structure_file written as a Windows path.
```

### Email 2
**Date:** 2026-01-02 16:00:00
**From:** Bob Durand \<bob@example.com\>
**To:** qa@example.com
**Subject:** Bob Durand has chosen Bob Durand as the bug manager related to the bug ACI0000001.

```
 This bug was not previously assigned to any bug manager.
```

### Email 3
**Date:** 2026-01-02 16:00:01
**From:** Bob Durand \<bob@example.com\>
**To:** qa@example.com
**Subject:** The Bug Manager Status of this bug goes from "To qualify" to "Queued"

### Email 4
**Date:** 2026-01-02 16:00:02
**From:** qa@example.com
**To:** dev@example.com
**Subject:** ACI0000001: Open arrow: "recent" menu error

```
The Bug Manager Status of this bug goes from "To qualify" to "Queued"
||  ------
||  Queued for the next sprint
--Follow--
```

### Email 5
**Date:** 2026-01-03 09:00:00
**From:** Carol Petit from BugBase \<carol@example.com\>
**To:** qa@example.com
**Subject:** UID12 - ACI0000001 : Open arrow: "recent" menu error with Windows path in .4DLink

```
This mail is sent by Carol Petit from BugBase

I can reproduce, the error is:

Error code: 3 (FiFo)
A valid posix path was expected.
Call chain:
[
	{
		"type": "projectMethod",
		"name": "env_RECENT",
		"line": 71,
		"database": "runtime"
	},
	{
		"type": "formObjectMethod",
		"name": "Toolbar.open",
		"line": 4,
		"database": "development"
	}
]

Carol

-----Original Message-----
From: Alice Martin
Sent: 2 Jan 2026 12:00
To: qa@example.com
Subject: ACI0000001: Open arrow
Some quoted text that must be cut.
```

### Email 6
**Date:** 2026-01-03 10:00:00
**From:** Dan Roux \<dan@example.com\>
**To:** qa@example.com
**Subject:** RE: ACI0000001: crash log

```
CAUTION: This email originated outside the company. Do not click links or open attachments unless you are expecting them from the sender.

Crash attached:
Thread 0 Crashed:
0   4D   0x0000000100a1b2c3 VFile::Open + 12
1   4D   0x0000000100a1b2c4 VFile::Open + 13
2   4D   0x0000000100a1b2c5 VFile::Open + 14
3   4D   0x0000000100a1b2c6 VFile::Open + 15
4   4D   0x0000000100a1b2c7 VFile::Open + 16
5   4D   0x0000000100a1b2c8 VFile::Open + 17
6   4D   0x0000000100a1b2c9 VFile::Open + 18
7   4D   0x0000000100a1b2ca VFile::Open + 19
Seems to be the file path conversion.
```

### Email 7
**Date:** 2026-01-04 10:00:00
**From:** Bob Durand \<bob@example.com\>
**To:** qa@example.com
**Subject:** The bug ACI0000001 has been defined by Bob Durand as a duplicate of the bug ACI0000002
