from pathlib import Path

MEDIA_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp",
    ".mp4", ".mov", ".avi", ".mkv"
}

def list_media(folder):
    folder = Path(folder)
    if not folder.exists():
        return []
    return sorted(
        [
            p for p in folder.iterdir()
            if p.is_file() and p.suffix.lower() in MEDIA_EXTENSIONS
        ],
        key=lambda p: p.name.lower()
    )
