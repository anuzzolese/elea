"""Shared pytest configuration for the ELEA modular architecture."""

from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "web" / "src"

# The application currently uses top-level imports such as ``from api.api``.
# Add web/src to sys.path so tests exercise the code in the same import layout.
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))


# WorkflowManagerImpl declares its TripleStoreManager dependency at import time.
# Register the modular store-manager provider before workflow-manager test modules
# are imported so tests do not depend on pytest's module collection order.
import store_manager.core  # noqa: E402,F401
