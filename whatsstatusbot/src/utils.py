from pathlib import Path
import shutil

def resolve_path(base_dir, value):
    path = Path(value)
    return path if path.is_absolute() else Path(base_dir) / path

def move_to_published(source, destination_folder):
    source = Path(source)
    destination_folder = Path(destination_folder)
    destination_folder.mkdir(parents=True, exist_ok=True)

    destination = destination_folder / source.name
    counter = 1
    while destination.exists():
        destination = destination_folder / (
            f"{source.stem}_{counter}{source.suffix}"
        )
        counter += 1

    shutil.move(str(source), str(destination))
    return destination
