"""Janelas de escolha de ficheiro/pasta do Windows.

Porquê este módulo?
O pywinauto põe a thread principal em modo COM "MTA". Nesse modo as janelas
de escolha do Tkinter (filedialog) bloqueiam ou ficam escondidas.
Aqui as janelas abrem numa thread própria em modo "STA", como o Windows exige.
O resultado chega por callback (chamado nessa thread secundária).
"""
import threading


def _owner_hwnd(tk_window):
    try:
        return int(tk_window.wm_frame(), 16)
    except Exception:
        return 0


def _ask_file(owner, title):
    import win32con
    import win32gui
    file_filter = (
        "Imagens e vídeos\0*.jpg;*.jpeg;*.png;*.bmp;*.gif;*.webp;*.mp4;*.mov;*.avi;*.mkv\0"
        "Todos os ficheiros\0*.*\0"
    )
    try:
        filename, _custom, _flags = win32gui.GetOpenFileNameW(
            hwndOwner=owner,
            Title=title,
            Filter=file_filter,
            Flags=win32con.OFN_EXPLORER | win32con.OFN_FILEMUSTEXIST | win32con.OFN_PATHMUSTEXIST,
        )
        return filename
    except Exception:
        return ""  # cancelado


def _ask_folder(owner, title):
    from win32com.shell import shell, shellcon
    flags = shellcon.BIF_RETURNONLYFSDIRS | shellcon.BIF_NEWDIALOGSTYLE
    pidl, _display, _image = shell.SHBrowseForFolder(owner, None, title, flags, None, None)
    if not pidl:
        return ""
    getter = getattr(shell, "SHGetPathFromIDListW", None) or shell.SHGetPathFromIDList
    path = getter(pidl)
    if isinstance(path, bytes):
        path = path.decode("mbcs", errors="replace")
    return path


def _run(kind, tk_window, title, callback):
    owner = _owner_hwnd(tk_window)

    def worker():
        result, error = "", None
        try:
            import pythoncom
            pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
        except Exception:
            pythoncom = None
        try:
            result = _ask_file(owner, title) if kind == "file" else _ask_folder(owner, title)
        except Exception as exc:
            error = exc
        finally:
            if pythoncom is not None:
                try: pythoncom.CoUninitialize()
                except Exception: pass
        callback(result, error)

    threading.Thread(target=worker, daemon=True, name="WhatsStatusDialog").start()


def ask_file(tk_window, title, callback):
    _run("file", tk_window, title, callback)


def ask_folder(tk_window, title, callback):
    _run("folder", tk_window, title, callback)
