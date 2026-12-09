"""Build or test the native converter using the host's package publisher."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
EXE = ".exe" if os.name == "nt" else ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--avocet", type=Path, help="path to the Avocet executable")
    parser.add_argument("-o", "--output", type=Path, help="native executable destination")
    parser.add_argument("--test", action="store_true", help="run workspace tests instead of building")
    parser.add_argument("--package", help="select a workspace package for --test")
    args = parser.parse_args()
    if args.test and args.output is not None:
        parser.error("--test does not take an output path")
    if args.package is not None and not args.test:
        parser.error("--package requires --test")

    avocet = args.avocet
    if avocet is None:
        bundled = ROOT / "avocet" / f"avocet{EXE}"
        found = shutil.which(f"avocet{EXE}")
        if bundled.is_file():
            avocet = bundled
        elif found is not None:
            avocet = Path(found)
        else:
            parser.error("Avocet was not found in avocet/ or on PATH.")
    avocet = avocet.absolute()
    output = (args.output or (ROOT / "target" / "debug" / f"avotrans{EXE}")).absolute()
    command = [avocet, "test"] if args.test else [avocet, "build", "-o", output]
    if args.package is not None:
        command.extend(["--package", args.package])
    if os.name != "nt":
        return subprocess.run(command, cwd=ROOT).returncode

    # Avocet beta.3 selects package sources through the manifest. Build the Windows
    # adapter in a temporary copy so an existing checkout can also be used on Linux.
    with TemporaryDirectory(prefix="avotrans-build-") as directory:
        project = Path(directory)
        shutil.copyfile(ROOT / "Avocet.toml", project / "Avocet.toml")
        ignore = shutil.ignore_patterns("target", "Avocet.lock")
        for name in ("src", "packages"):
            shutil.copytree(ROOT / name, project / name, ignore=ignore)
        platform = project / "packages" / "platform"
        shutil.copyfile(platform / "windows.avo", platform / "src" / "lib.avo")
        return subprocess.run(command, cwd=project).returncode


if __name__ == "__main__":
    raise SystemExit(main())
