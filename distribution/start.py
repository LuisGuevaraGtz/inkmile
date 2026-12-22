import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from media import binaries

os.environ["PATH"] = str(binaries()) + os.pathsep + os.environ.get("PATH", "")
from main import main

sys.exit(main())
