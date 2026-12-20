"""
Writes Build/Wasm/Template/index.html: the engine's page template (Engine/Platforms/Wasm/Build/Template/index.html)
with one rule added, so the page opens on the loading film's paper and shows nothing of the engine's own cover (its
dark gradient, the big title, the bar, the list of start-up steps) in the moment before shell/intro.js has loaded and taken the cover over.

  python3 Tools/make_page_template.py [engine folder, ~/UnrealEngine-5.9 unless given]

Run it again after the engine's template changes: a project's Build/Wasm/Template replaces the engine's file by file.
"""
import os
import sys

ENGINE = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/UnrealEngine-5.9")
SRC = os.path.join(ENGINE, "Engine", "Platforms", "Wasm", "Build", "Template", "index.html")
DST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Build", "Wasm", "Template", "index.html")
MARK = "/* project: the cover is the loading film's paper from the first paint */"
RULE = (MARK + "\n"
        ":root{--bg:#f4f2ec;--cover-top:#f4f2ec;--cover-bottom:#f4f2ec}\n"
        "#art:not(.shell) h1,#art:not(.shell) #loader,#art:not(.shell)~#steps{visibility:hidden}\n")

page = open(SRC, encoding="utf-8").read()
anchor = "#art.shell{background:none;pointer-events:none}"
if anchor not in page:
    sys.exit("the engine's template no longer has the rule this goes after: " + anchor)
at = page.index("\n", page.index(anchor)) + 1
page = page[:at] + RULE + page[at:]
open(DST, "w", encoding="utf-8").write(page)
print("wrote", os.path.normpath(DST), len(page), "bytes")
