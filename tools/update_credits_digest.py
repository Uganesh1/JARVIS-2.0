"""Re-seal utils/credits.py after you edit the credit values (REPO_URL, INSTAGRAM_URL ...)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from utils import credits  # noqa: E402

path = ROOT / "utils" / "credits.py"
text = path.read_text(encoding="utf-8")
digest = credits.current_digest()
new, n = re.subn(r'^_DIGEST = ".*"$', f'_DIGEST = "{digest}"', text, flags=re.M)
if n != 1:
    sys.exit("Could not find the _DIGEST line in utils/credits.py")
path.write_text(new, encoding="utf-8")
print("Credits sealed:", digest[:16], "...")
