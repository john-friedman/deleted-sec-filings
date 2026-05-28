import math
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
SOURCE_DIR = BASE_DIR / "deleted"
OUTPUT_DIR = BASE_DIR / "deleted_archives"

MAX_ARCHIVE_BYTES = 25_000_000
TARGET_TAR_BYTES = 24_000_000
COMPRESSION_LEVEL = 19


def tar_size_estimate(path: Path) -> int:
    if path.is_dir():
        return 512

    size = path.stat().st_size
    return 512 + (math.ceil(size / 512) * 512)


def collect_items() -> list[Path]:
    items: list[Path] = []

    for path in sorted(SOURCE_DIR.rglob("*")):
        if path.is_file():
            items.append(path)
        elif path.is_dir() and not any(path.iterdir()):
            items.append(path)

    return items


def make_groups(items: list[Path]) -> list[list[Path]]:
    groups: list[list[Path]] = []
    current_group: list[Path] = []
    current_size = 1024

    for item in items:
        item_size = tar_size_estimate(item)

        if current_group and current_size + item_size > TARGET_TAR_BYTES:
            groups.append(current_group)
            current_group = []
            current_size = 1024

        current_group.append(item)
        current_size += item_size

    if current_group:
        groups.append(current_group)

    return groups


def compress_tar(tar_path: Path, output_path: Path) -> None:
    zstd = shutil.which("zstd")

    if zstd:
        subprocess.run(
            [
                zstd,
                f"-{COMPRESSION_LEVEL}",
                "-q",
                "-f",
                "-o",
                str(output_path),
                str(tar_path),
            ],
            check=True,
        )
        return

    try:
        import zstandard
    except ImportError as error:
        raise RuntimeError("Install zstd or the Python package: pip install zstandard") from error

    compressor = zstandard.ZstdCompressor(level=COMPRESSION_LEVEL)
    with tar_path.open("rb") as source, output_path.open("wb") as destination:
        compressor.copy_stream(source, destination)


def create_archive(items: list[Path], output_path: Path, temp_dir: Path) -> int:
    tar_path = temp_dir / f"{output_path.stem}.tar"

    with tarfile.open(tar_path, "w") as tar:
        for item in items:
            rel_path = item.relative_to(SOURCE_DIR)
            archive_path = SOURCE_DIR.name / rel_path
            tar.add(item, arcname=str(archive_path), recursive=False)

    compress_tar(tar_path, output_path)
    tar_path.unlink()

    return output_path.stat().st_size


def write_checked_archive(items: list[Path], archive_number: int, temp_dir: Path) -> int:
    output_path = OUTPUT_DIR / f"deleted_{archive_number:04d}.tar.zst"
    compressed_size = create_archive(items, output_path, temp_dir)

    if compressed_size <= MAX_ARCHIVE_BYTES:
        print(f"wrote {output_path.name}: {compressed_size:,} bytes")
        return archive_number + 1

    output_path.unlink()

    if len(items) == 1:
        rel_path = items[0].relative_to(SOURCE_DIR)
        raise RuntimeError(
            f"{rel_path} is larger than {MAX_ARCHIVE_BYTES:,} bytes after compression"
        )

    middle = len(items) // 2
    archive_number = write_checked_archive(items[:middle], archive_number, temp_dir)
    return write_checked_archive(items[middle:], archive_number, temp_dir)


def main() -> None:
    if not SOURCE_DIR.exists():
        raise FileNotFoundError(f"missing source directory: {SOURCE_DIR}")

    OUTPUT_DIR.mkdir(exist_ok=True)
    items = collect_items()
    groups = make_groups(items)

    with tempfile.TemporaryDirectory(dir=OUTPUT_DIR) as temp:
        temp_dir = Path(temp)
        archive_number = 1

        for group in groups:
            archive_number = write_checked_archive(group, archive_number, temp_dir)

    print(f"finished {archive_number - 1} archives in {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
