from pathlib import Path

CMD = Path(__file__).with_name("InkMile.cmd").read_text().lower()


def test_setup_serialized_before_readiness_and_until_marker():
    assert "[io.fileshare]::none" in CMD
    before, locked = CMD.split("[io.fileshare]::none", 1)
    assert ".ready" not in before
    setup, launch = locked.split("finally { $lock.dispose() }")
    check, install = setup.split("venv --allow-existing")
    assert all(name in check for name in (".ready", "python.exe", "pythonw.exe"))
    assert "remove-item" in check
    venv, sync = install.split("pip sync")
    assert "$lastexitcode" in venv
    assert sync.index("$lastexitcode") < sync.index("[io.file]::writealltext")
    assert launch.index("if errorlevel 1 goto failed") < launch.index('start ""')


def test_launch_failure_and_smoke_exit_status():
    gui, smoke = CMD.split("\n:smoke\n")
    assert 'start ""' in gui and "|| goto failed" in gui.split('start ""')[1]
    assert 'python.exe" -ib "%~dp0start.py" --smoke\nexit /b %errorlevel%' in smoke
    assert 'if not "%~1"=="--smoke" pause' in smoke
