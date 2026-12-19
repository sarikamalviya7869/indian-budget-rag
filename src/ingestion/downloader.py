"""Download and verify official Union Budget 2026-2027 PDFs."""

from pathlib import Path
import httpx

from src.config.settings import Settings, get_settings
from src.config.sources import BUDGET_SOURCES, BudgetDocument


def download_document(
    doc: BudgetDocument,
    raw_dir: Path,
    force: bool = False,
    timeout: float = 60.0,
) -> Path:
    """Download a single BudgetDocument into raw_dir unless already present."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / doc.filename
    if target.exists() and target.stat().st_size > 0 and not force:
        return target

    with httpx.stream("GET", doc.url, follow_redirects=True, timeout=timeout) as resp:
        resp.raise_for_status()
        tmp_path = target.with_suffix(".pdf.part")
        with tmp_path.open("wb") as handle:
            for chunk in resp.iter_bytes(chunk_size=65536):
                handle.write(chunk)
        tmp_path.replace(target)
    return target


def download_all(settings: Settings | None = None, force: bool = False) -> list[Path]:
    """Download all configured Union Budget PDFs."""
    cfg = settings or get_settings()
    paths: list[Path] = []
    for doc in BUDGET_SOURCES:
        path = download_document(doc, cfg.raw_dir, force=force)
        paths.append(path)
    return paths


if __name__ == "__main__":
    for saved in download_all():
        size_kb = saved.stat().st_size / 1024
        print(f"Ready: {saved.name} ({size_kb:.1f} KB)")
