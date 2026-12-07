"""00 — Verify that the raw inputs match the archived versions (SHA-256)."""
import _bootstrap  # noqa: F401
import hashlib, re, sys
from bogota_pm25.common import ROOT

text = (ROOT / "data/raw/SOURCES.md").read_text(encoding="utf-8")
bad = 0
for sha, rel in re.findall(r"`([0-9a-f]{64})`\s*\|\s*`([^`]+)`", text):
    f = ROOT / "data/raw" / rel
    got = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else "missing"
    ok = got == sha
    bad += not ok
    print(("OK  " if ok else "FAIL"), rel)
sys.exit(1 if bad else 0)
