"""Inline dashboard/data.json into the dashboard template -> dashboard/index.html.

The dashboard has to open straight from the repo (file://), where fetch() is
blocked, so the data is embedded in the page. Plotly is vendored next to it.
Run: python scripts/build_dashboard.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(ROOT, "dashboard")


def main():
    with open(os.path.join(DASH, "template.html")) as f:
        html = f.read()
    with open(os.path.join(DASH, "data.json")) as f:
        data = f.read()
    out = html.replace("/*__DATA__*/", data)
    path = os.path.join(DASH, "index.html")
    with open(path, "w") as f:
        f.write(out)
    print("wrote %s (%.1f MB)" % (path, os.path.getsize(path) / 1e6))


if __name__ == "__main__":
    main()
