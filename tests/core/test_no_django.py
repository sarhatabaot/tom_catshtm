import subprocess
import sys


def test_core_does_not_import_django() -> None:
    """``tom_catshtm.core`` must stay usable without Django (ADR 0001)."""
    code = (
        "import sys, tom_catshtm.core; "
        "bad = sorted(m for m in sys.modules if m == 'django' or m.startswith('django.')); "
        "assert not bad, bad"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
