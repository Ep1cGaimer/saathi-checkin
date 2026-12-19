import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["SAATHI_MODE"] = "mock"
os.environ["SAATHI_LOCAL_BLOBS"] = "/tmp/saathi-test-blobs"
