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


MAX_GROUP = 10  # máximo de ficheiros numa publicação em grupo


def group_files(folder):
    """Ficheiros de uma subpasta (grupo), pela ordem do nome. Máximo MAX_GROUP."""
    return list_media(folder)[:MAX_GROUP]


def list_items(folder):
    """Itens para publicar: ficheiros soltos e subpastas (grupos de fotos que saem juntas).

    Uma subpasta conta como UM item se tiver pelo menos um ficheiro de imagem/vídeo.
    """
    folder = Path(folder)
    if not folder.exists():
        return []
    items = list_media(folder)
    for sub in sorted((p for p in folder.iterdir() if p.is_dir()), key=lambda p: p.name.lower()):
        if group_files(sub):
            items.append(sub)
    return items


def item_files(item):
    """Lista de ficheiros a publicar para um item (ficheiro solto ou subpasta)."""
    item = Path(item)
    return group_files(item) if item.is_dir() else [item]


def item_label(item):
    """Nome para o histórico: «foto.jpg» ou «Canecas Natal (2 fotos)»."""
    item = Path(item)
    if item.is_dir():
        n = len(group_files(item))
        return f"{item.name} ({n} {'ficheiro' if n == 1 else 'ficheiros'})"
    return item.name
