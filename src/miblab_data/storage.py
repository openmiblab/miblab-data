import os
import shutil
import sys
import zipfile
from pathlib import Path

ARCHIVE = {
    "win32": r"\\uosfstore.shefuniad.shef.ac.uk\shared\abdominal_imaging\Archive",
    "linux": "/mnt/shared/abdominal_imaging/Archive",
    "darwin": "/Volumes/shared/abdominal_imaging/Archive",
}

# To add a dataset, add one entry here. The docstring of fetch() is built
# from this table, so no other changes are needed.
DATASETS = {
    "kellner_cortex_medulla_model": {
        "path": Path("external") / "Kellner" / "kidneymodel.zip",
        "description": (
            "Kidney model with separate cortex and medulla compartments."
        ),
        "reference": (
            "Kellner et al. Dtsch Arztebl Int. 2024 May 3;121(9):284-290. "
            "doi: `10.3238/arztebl.m2024.0040 "
            "<https://doi.org/10.3238/arztebl.m2024.0040>`__"
        ),
    },
}

def _dataset_docs() -> str:
    """Format the DATASETS table as an RST bullet list."""
    lines = []
    for name, info in DATASETS.items():
        line = f"- ``{name}``: {info['description']}"
        if "reference" in info:
            line += f" Reference: {info['reference']}"
        lines.append(line)
    return "\n".join(lines)


def fetch(dataset: str, dir: str, force: bool = False) -> str:
    if dataset not in DATASETS:
        raise ValueError(
            f"Unknown dataset '{dataset}'. Available datasets: {sorted(DATASETS)}"
        )

    dir = Path(dir)
    zip_name = DATASETS[dataset]["path"].name
    extract_dir = dir / Path(zip_name).stem

    # Skip the download if the dataset is already there (unless forced)
    if not force and extract_dir.is_dir() and any(extract_dir.iterdir()):
        return str(extract_dir)

    if sys.platform not in ARCHIVE:
        raise OSError(f"Unsupported platform '{sys.platform}'.")
    archive = Path(ARCHIVE[sys.platform])

    # Check that the archive is reachable and readable
    try:
        if not archive.exists():
            raise FileNotFoundError(
                f"Archive not found at {archive}. Check that you are on the "
                f"university network or VPN, and that the share is mounted."
            )
        if not os.access(archive, os.R_OK):
            raise PermissionError("no read access")
    except PermissionError as err:
        raise PermissionError(
            f"You do not have permission to read the archive at {archive}. "
            f"Please ask for access to the abdominal_imaging share."
        ) from err

    source = archive / DATASETS[dataset]["path"]
    if not source.is_file():
        raise FileNotFoundError(f"File {source} does not exist in the archive.")

    dir.mkdir(parents=True, exist_ok=True)
    zip_path = dir / source.name
    tmp_dir = dir / (extract_dir.name + ".partial")

    try:
        # Download and extract into a temporary folder first, so an existing
        # copy is only replaced once the new one is complete
        shutil.rmtree(tmp_dir, ignore_errors=True)
        shutil.copy2(source, zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tmp_dir)

        # Success: replace any existing folder
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        tmp_dir.rename(extract_dir)

    except PermissionError as err:
        raise PermissionError(
            f"Permission denied while accessing {err.filename}. If this is in the "
            f"archive, you may not have read access; if it is in {dir}, check "
            f"that you can write there."
        ) from err
    except zipfile.BadZipFile as err:
        raise RuntimeError(
            f"{source.name} is not a valid zip file. The download may have been "
            f"interrupted, so try again."
        ) from err
    finally:
        zip_path.unlink(missing_ok=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return str(extract_dir)


fetch.__doc__ = f"""Download a dataset from the archive and extract it.

The dataset is copied from the shared archive to a local folder, extracted,
and the downloaded zip file is removed. If the extracted folder already
exists in ``dir``, the download is skipped and the existing folder is
returned, unless ``force=True``.

Args:
    dataset (str): Name of the dataset to fetch. See below for the
        available datasets.
    dir (str): Folder to download and extract into. Created if it
        does not exist.
    force (bool): If True, any existing extracted folder is deleted and
        a fresh copy is always fetched from the archive. Default is False.

Returns:
    str: Path of the extracted folder.

Raises:
    ValueError: If the dataset name is not recognised.
    FileNotFoundError: If the archive is not reachable (for example when
        not on the university network or VPN) or the file is missing.
    PermissionError: If you do not have read access to the archive, or
        write access to ``dir``.

Available datasets:

{_dataset_docs()}

Example:
    >>> path = fetch("kellner_cortex_medulla_model", "my_data")
    >>> path = fetch("kellner_cortex_medulla_model", "my_data", force=True)
"""