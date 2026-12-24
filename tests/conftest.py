import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Each service runs from its own folder in Docker, so its modules import each other by plain name.
for service in ("api", "simulator"):
    sys.path.insert(0, str(ROOT / service))
