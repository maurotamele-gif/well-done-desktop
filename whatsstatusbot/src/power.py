"""Gestão de energia do Windows para o WhatsStatusBot.

- WakeTimer: temporizador do Windows que ACORDA o PC da suspensão/hibernação
  numa hora marcada (SetWaitableTimer com resume=True).
- set_keep_awake: impede o PC de suspender perto dos horários e durante a publicação.
- session_locked: detecta se o ecrã está bloqueado (a automação não funciona assim).
- idle_seconds / suspend: para voltar a suspender depois de publicar.
- configure_windows: activa temporizadores de acordar e desliga a palavra-passe ao acordar.

NOTA: um PC totalmente DESLIGADO não pode ser acordado por software.
"""
import ctypes
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

IS_WINDOWS = sys.platform == "win32"

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

ERROR_NOT_SUPPORTED = 50
WAIT_OBJECT_0 = 0
EPOCH_1601 = datetime(1601, 1, 1, tzinfo=timezone.utc)
CREATE_NO_WINDOW = 0x08000000

# GUIDs das definições de energia (iguais em todas as línguas do Windows)
SUB_SLEEP = "238c9fa8-0aad-41ed-83f4-97be242c8f20"
ALLOW_WAKE_TIMERS = "bd3b718a-0680-4d9d-8ab2-e1d2b4ac806d"
SUB_NONE = "fea3413e-7e05-4911-9a71-700331f1c294"
STANDBY_IDLE = "29f6c1db-86da-48c5-9fdb-f2b67b1f44da"
HIBERNATE_IDLE = "9d7815a6-7ee4-497e-8888-515a05f02364"
SUB_BUTTONS = "4f971e89-eebd-4455-a8de-9e59040e7347"
LID_ACTION = "5ca83367-6e45-459f-a27b-476b1d01c936"
SUB_VIDEO = "7516b95f-f776-4464-8c53-06167f40cc99"
VIDEO_IDLE = "3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e"
CONSOLE_LOCK = "0e796bdb-100d-47d6-a2d5-f7d2daa51f51"

if IS_WINDOWS:
    from ctypes import wintypes as wt

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    powrprof = ctypes.WinDLL("powrprof", use_last_error=True)

    kernel32.CreateWaitableTimerW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    kernel32.CreateWaitableTimerW.restype = wt.HANDLE
    kernel32.SetWaitableTimer.argtypes = [
        wt.HANDLE, ctypes.POINTER(ctypes.c_longlong), wt.LONG,
        ctypes.c_void_p, ctypes.c_void_p, wt.BOOL,
    ]
    kernel32.SetWaitableTimer.restype = wt.BOOL
    kernel32.CancelWaitableTimer.argtypes = [wt.HANDLE]
    kernel32.CancelWaitableTimer.restype = wt.BOOL
    kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
    kernel32.WaitForSingleObject.restype = wt.DWORD
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.SetThreadExecutionState.argtypes = [ctypes.c_uint32]
    kernel32.SetThreadExecutionState.restype = ctypes.c_uint32
    kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    kernel32.GetTickCount.restype = wt.DWORD
    kernel32.QueryUnbiasedInterruptTime.argtypes = [ctypes.POINTER(ctypes.c_ulonglong)]
    kernel32.QueryUnbiasedInterruptTime.restype = wt.BOOL

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]

    user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
    user32.GetLastInputInfo.restype = wt.BOOL
    user32.OpenInputDesktop.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    user32.OpenInputDesktop.restype = wt.HANDLE
    user32.SwitchDesktop.argtypes = [wt.HANDLE]
    user32.SwitchDesktop.restype = wt.BOOL
    user32.CloseDesktop.argtypes = [wt.HANDLE]
    user32.mouse_event.argtypes = [wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_void_p]

    class SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                    ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                    ("BatteryLifeTime", wt.DWORD), ("BatteryFullLifeTime", wt.DWORD)]

    kernel32.GetSystemPowerStatus.argtypes = [ctypes.POINTER(SYSTEM_POWER_STATUS)]
    kernel32.GetSystemPowerStatus.restype = wt.BOOL

    powrprof.SetSuspendState.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte]
    powrprof.SetSuspendState.restype = ctypes.c_ubyte


def to_filetime(local_dt):
    """datetime local (sem fuso) -> FILETIME UTC (unidades de 100 ns desde 1601)."""
    utc = local_dt.astimezone(timezone.utc)
    return int((utc - EPOCH_1601).total_seconds() * 10_000_000)


# ---------------- Manter acordado ----------------
_awake_state = None


def set_keep_awake(enabled, display=False):
    """Chamar SEMPRE a partir da mesma thread (a thread principal)."""
    global _awake_state
    state = (bool(enabled), bool(display and enabled))
    if state == _awake_state or not IS_WINDOWS:
        _awake_state = state
        return
    flags = ES_CONTINUOUS
    if enabled:
        flags |= ES_SYSTEM_REQUIRED
        if display:
            flags |= ES_DISPLAY_REQUIRED
    kernel32.SetThreadExecutionState(flags)
    _awake_state = state


# ---------------- Utilizador / sessão ----------------
def idle_seconds():
    """Segundos desde a última tecla/rato."""
    if not IS_WINDOWS:
        return 0.0
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0.0
    return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0


def session_locked():
    """True se o ecrã do Windows estiver bloqueado (pede palavra-passe)."""
    if not IS_WINDOWS:
        return False
    try:
        desk = user32.OpenInputDesktop(0, False, 0x0100)  # DESKTOP_SWITCHDESKTOP
        if not desk:
            return True
        try:
            return not user32.SwitchDesktop(desk)
        finally:
            user32.CloseDesktop(desk)
    except Exception:
        return False


def nudge_display():
    """Pequeno movimento do rato (ida e volta): acende o ecrã apagado."""
    if IS_WINDOWS:
        try:
            user32.mouse_event(0x0001, 1, 0, 0, None)            # MOUSEEVENTF_MOVE +1
            user32.mouse_event(0x0001, 0xFFFFFFFF, 0, 0, None)   # -1
        except Exception:
            pass


def on_ac_power():
    """True se estiver ligado à corrente (ou se não for possível saber)."""
    if not IS_WINDOWS:
        return True
    status = SYSTEM_POWER_STATUS()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return True
    return status.ACLineStatus != 0  # 0 = bateria, 1 = corrente, 255 = desconhecido


def detect_standby():
    """Tipo de suspensão do PC: 'modern' (S0), 's3', ou 'unknown'.

    Lê 'powercfg /a'. Só a primeira secção (estados DISPONÍVEIS) interessa;
    funciona em qualquer língua porque procura os códigos S0/S3.
    """
    ok, out = _run(["powercfg", "/a"])
    if not out:
        return "unknown"
    available, started = [], False
    for line in out.splitlines():
        if not line.strip():
            continue
        if not line.startswith(" "):
            if started:
                break           # começou a secção "não disponíveis"
            started = True
            continue
        if line.startswith("    ") and not line.startswith("        "):
            available.append(line)
    text = " ".join(available)
    if "S3" in text:
        return "s3"
    if "S0" in text:
        return "modern"
    return "unknown"


def suspend():
    """Suspender (não hibernar), mantendo os temporizadores de acordar activos."""
    if IS_WINDOWS:
        set_keep_awake(False)
        powrprof.SetSuspendState(0, 0, 0)


def _sleep_total_ms():
    """Total de ms passados em suspensão desde o arranque do Windows."""
    if not IS_WINDOWS:
        return 0
    unbiased = ctypes.c_ulonglong(0)
    kernel32.QueryUnbiasedInterruptTime(ctypes.byref(unbiased))
    return int(kernel32.GetTickCount64()) - unbiased.value // 10_000


# ---------------- Temporizador de acordar ----------------
class WakeTimer:
    """Um único temporizador que acorda o PC na hora indicada.

    on_fire(target_datetime, resumed) é chamado numa thread secundária.
    'resumed' = True se o PC esteve suspenso imediatamente antes.
    """

    def __init__(self, on_fire, on_resume=None):
        self.on_fire = on_fire
        self.on_resume = on_resume
        self.target = None
        self.supported = True
        self.last_resume = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.handle = None
        if IS_WINDOWS:
            self.handle = kernel32.CreateWaitableTimerW(None, False, None)
            threading.Thread(target=self._run, daemon=True, name="WhatsStatusWake").start()

    def set(self, when):
        """Marca (ou remarca) o acordar. Devolve (ok, mensagem)."""
        if not self.handle:
            return False, "Temporizador indisponível."
        with self._lock:
            if when == self.target:
                return True, ""
            due = ctypes.c_longlong(to_filetime(when))
            ok = kernel32.SetWaitableTimer(self.handle, ctypes.byref(due), 0, None, None, True)
            err = ctypes.get_last_error()
            if not ok:
                self.target = None
                return False, f"Não foi possível marcar o acordar (erro {err})."
            self.target = when
            if err == ERROR_NOT_SUPPORTED:
                self.supported = False
                return True, "AVISO: este PC não permite que programas o acordem da suspensão."
            self.supported = True
            return True, ""

    def cancel(self):
        if not self.handle:
            return
        with self._lock:
            if self.target is not None:
                kernel32.CancelWaitableTimer(self.handle)
            self.target = None

    def stop(self):
        self._stop.set()
        self.cancel()

    def _run(self):
        last_sleep = _sleep_total_ms()
        while not self._stop.is_set():
            result = kernel32.WaitForSingleObject(self.handle, 1000)
            current = _sleep_total_ms()
            if current - last_sleep > 5000:
                self.last_resume = datetime.now()
                if self.on_resume:
                    try: self.on_resume((current - last_sleep) / 1000.0)
                    except Exception: pass
            last_sleep = current
            if result == WAIT_OBJECT_0:
                with self._lock:
                    fired, self.target = self.target, None
                resumed = (
                    self.last_resume is not None
                    and (datetime.now() - self.last_resume).total_seconds() < 180
                )
                try:
                    self.on_fire(fired, resumed)
                except Exception:
                    pass


# ---------------- Configurar o Windows ----------------
def _run(args):
    try:
        proc = subprocess.run(
            args, capture_output=True, timeout=20,
            creationflags=CREATE_NO_WINDOW if IS_WINDOWS else 0,
        )
        out = (proc.stdout + proc.stderr).decode("cp850", errors="replace").strip()
        return proc.returncode == 0, out
    except Exception as exc:
        return False, str(exc)


def configure_windows(mode="always_on"):
    """Configura o Windows para o modo escolhido.

    always_on : ligado à corrente nunca suspende/hiberna, fechar a tampa não faz nada,
                ecrã apaga após 5 min. Na bateria nada muda.
    sleep_wake: temporizadores de acordar activos.
    Em ambos: tenta desligar a palavra-passe ao acordar (pode precisar de administrador).
    Devolve lista de (descrição, ok, detalhe, obrigatório).
    """
    always_on = [
        ("Ligado à corrente: nunca suspender",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_SLEEP, STANDBY_IDLE, "0"], True),
        ("Ligado à corrente: nunca hibernar",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_SLEEP, HIBERNATE_IDLE, "0"], True),
        ("Ligado à corrente: fechar a tampa não faz nada",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_BUTTONS, LID_ACTION, "0"], True),
        ("Ligado à corrente: apagar o ecrã após 5 minutos",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_VIDEO, VIDEO_IDLE, "300"], True),
    ]
    steps = (always_on if mode == "always_on" else []) + [
        ("Permitir temporizadores de acordar (ligado à corrente)",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_SLEEP, ALLOW_WAKE_TIMERS, "1"], mode != "always_on"),
        ("Permitir temporizadores de acordar (bateria)",
         ["powercfg", "/SETDCVALUEINDEX", "SCHEME_CURRENT", SUB_SLEEP, ALLOW_WAKE_TIMERS, "1"], False),
        ("Não pedir palavra-passe ao acordar (ligado à corrente)",
         ["powercfg", "/SETACVALUEINDEX", "SCHEME_CURRENT", SUB_NONE, CONSOLE_LOCK, "0"], False),
        ("Não pedir palavra-passe ao acordar (bateria)",
         ["powercfg", "/SETDCVALUEINDEX", "SCHEME_CURRENT", SUB_NONE, CONSOLE_LOCK, "0"], False),
        ("Protector de ecrã sem bloqueio",
         ["reg", "add", r"HKCU\Control Panel\Desktop", "/v", "ScreenSaverIsSecure",
          "/t", "REG_SZ", "/d", "0", "/f"], True),
        ("Aplicar o plano de energia",
         ["powercfg", "/SETACTIVE", "SCHEME_CURRENT"], True),
    ]
    results = []
    for description, args, required in steps:
        ok, out = _run(args)
        results.append((description, ok, out, required))
    return results
