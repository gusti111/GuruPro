"""Temukan blok QSS yang mengandung 'cursor:' beserta selektornya."""
import re

for f in ["ui/ui_login.ui", "ui/ui_main.ui", "ui/ui_signup.ui"]:
    src = open(f, encoding="utf-8").read()
    print("===", f, "===")
    for m in re.finditer(r"([^{}]+)\{([^{}]*cursor[^{}]*)\}", src):
        selector = m.group(1).strip().splitlines()[-1].strip()
        body = " ".join(m.group(2).split())
        print("SELECTOR:", selector)
        print("BODY:", body[:200])
        print("---")