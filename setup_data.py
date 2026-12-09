import hashlib
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

URL = (
    "https://github.com/Flonino78/paris-metro-project/"
    "releases/download/data-v2.0/metro-datasets-v2.tar.gz"
)

SHA256 = "b7f3ada025714fd3685870954feead911a0fb6f1841dd22577cb89baa498dc44"

MARKER = ROOT / "data" / ".datasets-v2-installed"


def download_archive(destination):
    print("Downloading datasets (295 MB)...")

    with urllib.request.urlopen(URL) as response:
        with destination.open("wb") as output:
            shutil.copyfileobj(response, output)

    print("Download complete.")


def verify_archive(archive):
    print("Verifying archive integrity...")

    checksum = hashlib.sha256()

    with archive.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            checksum.update(chunk)

    if checksum.hexdigest() != SHA256:
        raise ValueError("SHA-256 verification failed.")

    print("Integrity verified.")


def extract_archive(archive):
    print("Extracting datasets...")

    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            target = (ROOT / member.name).resolve()

            if not target.is_relative_to(ROOT / "data"):
                raise ValueError("Unsafe archive path.")

            if not (member.isfile() or member.isdir()):
                raise ValueError("Unsupported archive entry.")

        tar.extractall(path=ROOT, filter="data")

    print("Extraction complete.")


def main():
    if MARKER.exists():
        print("Datasets already installed.")
        return

    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "metro-datasets-v2.tar.gz"

        download_archive(archive)
        verify_archive(archive)
        extract_archive(archive)

    MARKER.touch()

    print("All datasets are ready!")


if __name__ == "__main__":
    main()
