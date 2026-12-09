import ctypes
import sys

MUTEX_NAME = "Local\\WhatsStatusBot_WellDone_SingleInstance"
ERROR_ALREADY_EXISTS = 183


def already_running():
    """Impede duas cópias abertas ao mesmo tempo (evita status duplicados)."""
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        return True, handle
    return False, handle


if __name__ == '__main__':
    running, _mutex = already_running()  # manter a referência enquanto o programa corre
    if running:
        if "--minimized" not in sys.argv:
            ctypes.windll.user32.MessageBoxW(
                None,
                "O WhatsStatusBot já está aberto.\n\n"
                "Procure o ícone na bandeja do sistema (junto ao relógio).",
                "WhatsStatusBot",
                0x40,
            )
        sys.exit(0)

    # Identidade própria na barra de tarefas (ícone Well Done, separado de outros programas Python)
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("WellDone.WhatsStatusBot")
    except Exception:
        pass

    # Erros inesperados (também nas tarefas em segundo plano) ficam em Logs\erros.txt
    import threading
    import traceback
    from src.logger import register_error
    sys.excepthook = lambda t, v, tb: register_error("".join(traceback.format_exception(t, v, tb)))
    threading.excepthook = lambda a: register_error("".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))

    from src.migrate import migrate_old_install
    note = migrate_old_install()

    from src.interface import App

    app = App(startup_note=note)
    app.mainloop()
