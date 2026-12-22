"""Build small first-run installers; never bundle models or the user's environment."""

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "distribution"


def stage(dest):
    for name in ["main.py", "core.py", "LICENSE", "THIRD_PARTY_NOTICES.md"]:
        shutil.copy(ROOT / name, dest)
    for name in ["online.lock", "start.py", "media.py", "UV-LICENSE"]:
        shutil.copy(D / name, dest)
    shutil.copy(D / "RELINK.md", dest)
    shutil.copytree(D / "notices", dest / "notices")
    for package in ["extractors", "mux", "voices", "ui"]:
        (dest / package).mkdir()
        for file in (ROOT / package).glob("*.py"):
            if not file.name.startswith("test_"):
                shutil.copy(file, dest / package)
    shutil.copy(ROOT / "voices/LICENSES.md", dest / "voices")


def build():
    from build import VERSION, checksum

    out = ROOT / "dist/online"
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        stage(folder)
        windows = os.name == "nt"
        shutil.copy(os.environ["INKMILE_UV"], folder / ("uv.exe" if windows else "uv"))
        if windows:
            artifact = out / f"InkMile-{VERSION}-Setup.exe"
            from build import digest

            (folder / "InkMile.cmd").write_text(
                (D / "InkMile.cmd")
                .read_text()
                .replace("ENVKEY", digest(D / "online.lock")),
                encoding="ascii",
            )
            # Generate an exact uninstall list; never recursively delete user files.
            lines = []
            for path in sorted(folder.rglob("*"), reverse=True):
                action = "RMDir" if path.is_dir() else "Delete"
                lines.append(f'{action} "$INSTDIR\\{path.relative_to(folder)}"')
            cleanup = out / "cleanup.nsh"
            cleanup.write_text("\n".join(lines), encoding="utf8")
            subprocess.run(
                [
                    "makensis",
                    f"/DSource={folder}",
                    f"/DCleanup={cleanup}",
                    f"/DOutput={artifact}",
                    D / "online.nsi",
                ],
                check=True,
            )
        else:
            artifact = out / f"InkMile-{VERSION}-x86_64.AppImage"
            shutil.copy(D / "AppRun", folder)
            (folder / "AppRun").chmod(0o755)
            folder.chmod(0o755)
            for ext in ("desktop", "png"):
                shutil.copy(D / f"inkmile.{ext}", folder)
            (folder / ".DirIcon").symlink_to("inkmile.png")
            subprocess.run(
                [
                    "appimagetool",
                    "--runtime-file",
                    os.environ["APPIMAGE_RUNTIME"],
                    folder,
                    artifact,
                ],
                check=True,
                env=dict(os.environ, ARCH="x86_64"),
            )
    checksum(artifact)


if __name__ == "__main__":
    build()
