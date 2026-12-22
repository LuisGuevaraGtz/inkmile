import os
import shutil
import subprocess
from pathlib import Path

import pytest

D = Path(__file__).parent


@pytest.fixture
def launcher(tmp_path):
    if os.name != "posix":
        pytest.skip("AppRun is Linux only")
    for tool in "bash mkdir sha256sum cut dirname flock touch sleep chmod".split():
        (tmp_path / tool).symlink_to(shutil.which(tool))
    (tmp_path / "online.lock").touch()
    uv = tmp_path / "uv"
    uv.write_text("""#!/bin/bash
if [[ $1 == venv ]]; then
    echo setup >> calls
    sleep .3
    mkdir -p "${!#}/bin"
    printf '#!/bin/bash\\nexit 0\\n' > "${!#}/bin/python"
    chmod +x "${!#}/bin/python"
fi
""")
    uv.chmod(0o755)
    shutil.copy(D / "AppRun", tmp_path)
    return dict(
        args=["bash", str(tmp_path / "AppRun")],
        env={"PATH": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)},
        stdin=subprocess.DEVNULL,
    )


def test_no_silent_setup(launcher, tmp_path):
    result = subprocess.run(**launcher, timeout=5)
    assert not (tmp_path / "inkmile-runtime/calls").exists()
    assert result.returncode != 0


def test_single_setup(launcher, tmp_path):
    launcher["args"].append("--smoke")
    with subprocess.Popen(**launcher) as first, subprocess.Popen(**launcher) as second:
        assert first.wait(timeout=5) == second.wait(timeout=5) == 0
    assert (tmp_path / "inkmile-runtime/calls").read_text().splitlines() == ["setup"]
