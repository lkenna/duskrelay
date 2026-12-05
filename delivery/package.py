"""Package the reviewed project inputs. Runtime state never enters the archive."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import os

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "duskrelay"
MODULES = ("tactics", "tests", "netframe", "delivery")
DOCUMENTS = ("README.md", ".gitignore", "netframe/README.md")


@dataclass(frozen=True)
class Counts:
    files: int
    raw_lines: int
    code_lines: int

    def describe(self):
        return f"{self.files} Python files • {self.raw_lines} lines • {self.code_lines} nonblank/non-comment"


def sources(root):
    paths = []
    for group in MODULES:
        module = root / group
        if not module.is_dir():
            raise ValueError(f"Missing directory {group}")
        for p in sorted(module.rglob("*.py")):
            if p.is_symlink() or any(
                parent.is_symlink() for parent in p.parents if parent != root
            ):
                raise ValueError(f"Unexpected symbolic link {p}")
            paths.append(p.relative_to(root).as_posix())
    return sorted(paths)


def count_files(entries):
    raw = code = count = 0
    for name, data in entries:
        if not name.endswith(".py"):
            continue
        lines = data.decode("utf-8").splitlines()
        raw += len(lines)
        code += sum(
            bool(line.strip()) and not line.lstrip().startswith("#") for line in lines
        )
        count += 1
    return Counts(count, raw, code)


def inputs(root):
    names = [*sources(root), *DOCUMENTS]
    for name in sorted(names):
        path = root / name
        if path.is_symlink():
            raise ValueError(f"Unexpected symbolic link {name}")
        yield name, path.read_bytes()


def check_archive(path):
    with ZipFile(path) as archive:
        entries = archive.infolist()
        names = [f.filename for f in entries]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive paths")
        files = []
        for f in entries:
            parts = PurePosixPath(f.filename).parts
            if len(parts) < 2 or parts[0] != PROJECT or ".." in parts:
                raise ValueError(f"Unexpected archive path: {f.filename}")
            relative = "/".join(parts[1:])
            permitted = relative in DOCUMENTS or (
                len(parts) >= 3 and parts[1] in MODULES and relative.endswith(".py")
            )
            if not permitted or any(
                part.startswith(".") and part != ".gitignore" for part in parts
            ):
                raise ValueError(f"Unexpected archive member: {relative}")
            files.append((relative, archive.read(f)))
        if set(DOCUMENTS) - {name for name, _ in files}:
            raise ValueError("Required project documentation missing")
        if archive.testzip() is not None:
            raise ValueError("ZIP integrity check failed")
        counts = count_files(files)
        if counts.raw_lines < 5000:
            raise ValueError(
                f"Below workspace source-size threshold: {counts.describe()}"
            )
        return counts


def package(root, destination):
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        draft = Path(temp) / "upload.zip"
        with ZipFile(draft, "w", compression=ZIP_DEFLATED) as archive:
            for relative, data in inputs(root):
                info = ZipInfo(f"{PROJECT}/{relative}", date_time=(2026, 1, 1, 0, 0, 0))
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=ZIP_DEFLATED)
        counts = check_archive(draft)
        os.replace(draft, destination)
    return counts


def main():
    parser = argparse.ArgumentParser(
        description="Build or inspect the clean Taiga upload"
    )
    parser.add_argument("destination", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        counts = check_archive(args.destination)
    else:
        counts = package(ROOT, args.destination)
    print(counts.describe())
    print("SHA-256", sha256(args.destination.read_bytes()).hexdigest())
    print(args.destination.resolve())


if __name__ == "__main__":
    main()
