# ACI0000001 - Open arrow: "recent" menu error with Windows path in .4DLink
4D - 4D Server 20 R9 (100000) | Windows | Standard | UI/Usability | TAOW
PM: Queued | Dev: Queued | Test: Verified and reproducible
created 2026-01-02

CONTEXT:

  Happens on:
    - Windows 11
    - 4D 20 R9 build 100000: Windows path in a .4DLink (error at line 58)
  Doesn't happen on:
    - Any version when every .4DLink in Favorites uses a file:///C:/... URL

SUMMARY:

  Clicking the small arrow next to "Open" in the toolbar raises runtime errors
  when a .4DLink file has a structure_file written as a Windows path.

STEPS:

  1. Create a project, e.g. C:\Test\demo\Project\demo.4DProject.
  2. Create a .4DLink in the Favorites folder pointing to it with a Windows path.
  3. Click the small arrow next to "Open" in the toolbar.

ACTUAL RESULT:

  Runtime error "A valid posix path was expected".

EXPECTED RESULT:

  The menu opens.

Build: Version 20 R9 | build 100000 | status Verified and reproducible
URLs: https://example.com/cases/1
Themes: Project ; Favorites

## History
- Bob Durand: bug manager -> Bob Durand
- Bob Durand: Bug Manager Status: To qualify -> Queued
- Carol Petit
  I can reproduce, the error is:

  Error code: 3 (FiFo)
  A valid posix path was expected.
  Call chain: env_RECENT:71 < Toolbar.open:4 [development]

  Carol
- Dan Roux: crash log
  Crash attached:
  Thread 0 Crashed:
  [stack, 9 lines -> <OUT>/ACI0000001/01-stack.txt]
  Seems to be the file path conversion.
- Bob Durand: duplicate of ACI0000002
