import threading
import win32api
import win32con
import win32gui

WM_TRAY = win32con.WM_USER + 20


class TrayIcon:
    def __init__(self, title, on_show, on_toggle, on_publish_fixed, on_publish_random, on_exit, icon_path=None):
        self.title = title
        self.icon_path = icon_path
        self.on_show = on_show
        self.on_toggle = on_toggle
        self.on_publish_fixed = on_publish_fixed
        self.on_publish_random = on_publish_random
        self.on_exit = on_exit
        self.hwnd = None
        self.thread = None
        self.running = False
        self.scheduler_active = False
        self.class_name = "WhatsStatusBotTrayWindow"

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name="WhatsStatusTray")
        self.thread.start()

    def _run(self):
        wc = win32gui.WNDCLASS()
        wc.hInstance = win32api.GetModuleHandle(None)
        wc.lpszClassName = self.class_name
        wc.lpfnWndProc = self._wnd_proc
        try:
            win32gui.RegisterClass(wc)
        except win32gui.error:
            pass

        self.hwnd = win32gui.CreateWindow(
            self.class_name, self.title, 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None
        )
        hicon = None
        if self.icon_path:
            try:
                hicon = win32gui.LoadImage(
                    0, str(self.icon_path), win32con.IMAGE_ICON, 0, 0,
                    win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE,
                )
            except Exception:
                hicon = None
        if not hicon:
            hicon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)
        self.hicon = hicon
        flags = win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP
        self.nid = (self.hwnd, 0, flags, WM_TRAY, hicon, self.title)
        win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, self.nid)
        self.running = True
        win32gui.PumpMessages()

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_TRAY:
            if lparam == win32con.WM_LBUTTONDBLCLK:
                self.on_show()
            elif lparam == win32con.WM_RBUTTONUP:
                self._show_menu()
            elif lparam == win32con.WM_LBUTTONUP:
                self.on_show()
            return 0
        if msg == win32con.WM_DESTROY:
            try: win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, self.nid)
            except Exception: pass
            win32gui.PostQuitMessage(0)
            return 0
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

    def _show_menu(self):
        menu = win32gui.CreatePopupMenu()
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1001, "Abrir WhatsStatusBot — Well Done")
        label = "Parar Agendamento" if self.scheduler_active else "Iniciar Agendamento"
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1002, label)
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1003, "Publicar Fixo Agora")
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1004, "Publicar Aleatório Agora")
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, 1005, "Sair")
        pos = win32gui.GetCursorPos()
        win32gui.SetForegroundWindow(self.hwnd)
        cmd = win32gui.TrackPopupMenu(menu, win32con.TPM_RETURNCMD | win32con.TPM_RIGHTBUTTON, pos[0], pos[1], 0, self.hwnd, None)
        win32gui.PostMessage(self.hwnd, win32con.WM_NULL, 0, 0)
        win32gui.DestroyMenu(menu)
        actions = {1001: self.on_show, 1002: self.on_toggle, 1003: self.on_publish_fixed, 1004: self.on_publish_random, 1005: self.on_exit}
        action = actions.get(cmd)
        if action: action()

    def notify(self, title, message):
        """Notificação do Windows (balão junto ao relógio). Pode ser chamada de qualquer thread."""
        if not self.running or not self.hwnd:
            return
        try:
            NIF_INFO = 0x10
            NIIF_USER = 0x4
            nid = (self.hwnd, 0, NIF_INFO, WM_TRAY, self.hicon, self.title,
                   str(message)[:255], 10000, str(title)[:63], NIIF_USER)
            win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, nid)
        except Exception:
            try:
                nid = (self.hwnd, 0, 0x10, WM_TRAY, self.hicon, self.title, str(message)[:255], 10000, str(title)[:63])
                win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, nid)
            except Exception:
                pass

    def set_scheduler_state(self, active):
        self.scheduler_active = bool(active)

    def stop(self):
        if self.hwnd:
            try: win32gui.PostMessage(self.hwnd, win32con.WM_CLOSE, 0, 0)
            except Exception: pass
