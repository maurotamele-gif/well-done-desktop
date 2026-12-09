import os
import re
import time
from pathlib import Path
from pywinauto import Desktop

# Títulos aceites para a janela do WhatsApp Desktop (por ordem de preferência)
WINDOW_TITLES = ("WhatsApp Beta", "WhatsApp")

# Nomes dos botões em inglês e português (o primeiro que existir é usado)
STATUS_NAMES = ("Status", "Estado")
PHOTO_NAMES = ("Photo and video", "Photos and videos", "Photos & videos",
               "Fotos e vídeos", "Foto e vídeo", "Fotografias e vídeos", "Fotografia e vídeo")
MY_STATUS_NAMES = ("my status", "o meu status", "meu status", "o meu estado", "meu estado", "a minha atualização")
REMOVE_NAMES = ("remove attachment", "remover anexo")
# «Send 1 selected» / «Enviar 1 selecionado(s)»
SEND_RE = re.compile(r"^(send|enviar)\s+(\d+)\s+(selected|selec?cionad[oa]s?)$", re.IGNORECASE)

# Tempo máximo à espera do botão de enviar (vídeos grandes demoram a preparar)
SEND_WAIT_SECONDS = 60


class WhatsApp:
    def __init__(self, log_callback=None):
        self.log_callback = log_callback
        # True quando o botão 'Send' já foi clicado na última tentativa.
        # Serve para nunca repetir uma publicação que pode já ter sido enviada.
        self.send_clicked = False

    def _log(self, message):
        if self.log_callback:
            self.log_callback(message)

    def _find_window(self):
        found = {}
        try:
            for window in Desktop(backend="uia").windows():
                try:
                    title = window.window_text().strip()
                    if title in WINDOW_TITLES and title not in found:
                        found[title] = window
                except Exception:
                    pass
        except Exception:
            pass
        for title in WINDOW_TITLES:
            if title in found:
                return found[title]
        return None

    def activate(self):
        window = self._find_window()
        if window is None:
            return False, "WhatsApp não foi encontrado (abra o WhatsApp Desktop/Beta)."
        try:
            if window.is_minimized():
                window.restore()
            window.set_focus()
            time.sleep(1)
        except Exception as exc:
            return False, f"Não foi possível activar o WhatsApp: {exc}"
        return True, f"WhatsApp encontrado e activado: {window.window_text()}"

    def _find_button(self, window, names):
        if isinstance(names, str):
            names = (names,)
        wanted = {n.lower() for n in names}
        try:
            for button in window.descendants(control_type="Button"):
                try:
                    if (
                        button.is_visible()
                        and button.is_enabled()
                        and button.window_text().strip().lower() in wanted
                    ):
                        return button
                except Exception:
                    pass
        except Exception:
            pass
        return None

    def _click_button(self, window, names):
        if isinstance(names, str):
            names = (names,)
        button = self._find_button(window, names)
        if button is None:
            return False, f"Botão {names[0]!r} não foi encontrado (WhatsApp em inglês ou português?)."
        try:
            label = button.window_text().strip()
            button.click_input()
            time.sleep(1)
            return True, f"Botão {label!r} clicado."
        except Exception as exc:
            return False, f"Erro ao clicar {names[0]!r}: {exc}"

    def _send_buttons(self, window):
        """[(quantidade, botão)] dos botões «Send N selected» visíveis."""
        found = []
        try:
            for button in window.descendants(control_type="Button"):
                try:
                    if not button.is_visible():
                        continue
                    match = SEND_RE.match(button.window_text().strip())
                    if match:
                        found.append((int(match.group(2)), button))
                except Exception:
                    pass
        except Exception:
            pass
        return found

    def _reset_composer(self, window):
        """Fecha um rascunho de status preso (de uma tentativa anterior) antes de começar."""
        closed = False
        for _ in range(3):
            if not self._send_buttons(window) and self._find_button(window, REMOVE_NAMES) is None:
                break
            try:
                window.type_keys("{ESC}")
                closed = True
            except Exception:
                pass
            time.sleep(0.8)
        if closed:
            self._log("Rascunho anterior do WhatsApp fechado antes de publicar.")
        return closed

    def is_open(self):
        return self._find_window() is not None

    def ensure_open(self, wait_seconds=25):
        """Abre o WhatsApp se estiver fechado. Devolve (ok, mensagem)."""
        if self._find_window() is not None:
            return True, "WhatsApp aberto."
        try:
            os.startfile("whatsapp:")
        except Exception as exc:
            return False, f"WhatsApp fechado e não foi possível abri-lo: {exc}"
        end = time.time() + wait_seconds
        while time.time() < end:
            time.sleep(1.5)
            if self._find_window() is not None:
                time.sleep(4)  # dar tempo a carregar as conversas
                return True, "WhatsApp estava fechado: foi aberto automaticamente."
        return False, "WhatsApp fechado: tentei abri-lo, mas a janela não apareceu."

    def _find_open_dialog(self):
        for _ in range(20):
            try:
                desktop = Desktop(backend="win32")
                try:
                    dialog = desktop.window(title="Open", class_name="#32770")
                    if dialog.exists(timeout=0.2):
                        return dialog
                except Exception:
                    pass

                for dialog in desktop.windows():
                    try:
                        if (
                            getattr(dialog.element_info, "class_name", "") == "#32770"
                            and dialog.window_text().strip().lower() in ("open", "abrir")
                        ):
                            return dialog
                    except Exception:
                        pass
            except Exception:
                pass
            time.sleep(0.5)
        return None

    def _select_file(self, dialog, path):
        edits = []
        try:
            for child in dialog.children():
                try:
                    if getattr(child.element_info, "class_name", "") == "Edit":
                        edits.append((child.rectangle().top, child))
                except Exception:
                    pass
        except Exception:
            pass

        if not edits:
            return False, "Campo File name não encontrado."

        edits.sort(key=lambda item: item[0])
        edit = edits[-1][1]

        try:
            edit.set_focus()
            edit.set_edit_text(str(path))
            time.sleep(0.4)

            for child in dialog.children():
                try:
                    if getattr(child.element_info, "class_name", "") == "Button":
                        name = child.window_text().strip().lower()
                        if name in ("open", "abrir"):
                            child.click()
                            return True, "Ficheiro seleccionado no diálogo Open."
                except Exception:
                    pass

            edit.type_keys("{ENTER}")
            return True, "Ficheiro seleccionado através do Enter."
        except Exception as exc:
            return False, f"Erro ao seleccionar ficheiro: {exc}"

    def _wait_send(self, window, seconds=SEND_WAIT_SECONDS, expected=1):
        """Espera pelo botão «Send N selected» com N = número de ficheiros escolhidos."""
        end = time.time() + seconds
        while time.time() < end:
            buttons = self._send_buttons(window)
            for count, button in buttons:
                if count == expected:
                    return button
            if any(count > expected for count, _b in buttons):
                return "SEND2"  # há ficheiros a mais (rascunho antigo)
            time.sleep(0.5)  # menos do que o esperado: ainda a carregar
        return None

    def _select_files(self, dialog, paths):
        """Selecciona vários ficheiros da mesma pasta: abre a pasta e escreve "a.jpg" "b.jpg"."""
        if len(paths) == 1:
            return self._select_file(dialog, paths[0])
        folder = paths[0].parent
        edit = self._file_name_edit(dialog)
        if edit is None:
            return False, "Campo File name não encontrado."
        try:
            edit.set_focus()
            edit.set_edit_text(str(folder))
            edit.type_keys("{ENTER}")
            time.sleep(1.5)
            edit = self._file_name_edit(dialog) or edit
            names = " ".join(f'"{p.name}"' for p in paths)
            edit.set_focus()
            edit.set_edit_text(names)
            time.sleep(0.4)
            edit.type_keys("{ENTER}")
            return True, f"{len(paths)} ficheiros seleccionados no diálogo Open."
        except Exception as exc:
            return False, f"Erro ao seleccionar os ficheiros: {exc}"

    def _file_name_edit(self, dialog):
        edits = []
        try:
            for child in dialog.children():
                try:
                    if getattr(child.element_info, "class_name", "") == "Edit":
                        edits.append((child.rectangle().top, child))
                except Exception:
                    pass
        except Exception:
            pass
        if not edits:
            return None
        edits.sort(key=lambda item: item[0])
        return edits[-1][1]

    def _confirm_return_to_status(self, window, seconds=30):
        end = time.time() + seconds
        while time.time() < end:
            my_status = False
            composer = False

            try:
                for element in window.descendants():
                    try:
                        if not element.is_visible():
                            continue
                        name = element.window_text().strip().lower()
                        if not name:
                            continue
                        if any(n in name for n in MY_STATUS_NAMES):
                            my_status = True
                        if SEND_RE.match(name) or any(n in name for n in REMOVE_NAMES):
                            composer = True
                    except Exception:
                        pass
            except Exception:
                pass

            if my_status and not composer:
                return True
            time.sleep(0.5)

        return False

    def publicar_status(self, ficheiro):
        """Publica um ficheiro, uma lista de ficheiros ou uma subpasta (todas as fotos juntas)."""
        from src.detector import item_files
        self.send_clicked = False
        if isinstance(ficheiro, (list, tuple)):
            files = [Path(f) for f in ficheiro]
        else:
            files = item_files(ficheiro)
        if not files or not all(f.exists() for f in files):
            return False, "O ficheiro seleccionado não existe."
        if len({f.parent for f in files}) > 1:
            return False, "Os ficheiros de um grupo têm de estar na mesma pasta."
        ficheiro = files[0]
        label = ficheiro.name if len(files) == 1 else f"{files[0].parent.name} ({len(files)} ficheiros)"

        ok, message = self.ensure_open()
        if not ok:
            return False, message
        if "automaticamente" in message:
            self._log(message)

        ok, message = self.activate()
        self._log(message)
        if not ok:
            return False, message

        window = self._find_window()
        if window is None:
            return False, "A janela do WhatsApp desapareceu após a activação."

        self._reset_composer(window)

        ok, message = self._click_button(window, STATUS_NAMES)
        self._log(message)
        if not ok:
            return False, message

        time.sleep(2)

        ok, message = self._click_button(window, PHOTO_NAMES)
        self._log(message)
        if not ok:
            return False, message

        time.sleep(1)

        dialog = self._find_open_dialog()
        if dialog is None:
            return False, "A janela 'Open' não foi encontrada."

        ok, message = self._select_files(dialog, files)
        self._log(message)
        if not ok:
            return False, message

        self._log("A aguardar o carregamento do ficheiro no WhatsApp...")

        send = self._wait_send(window, expected=len(files))
        if send == "SEND2":
            self._reset_composer(window)
            return False, (
                "O WhatsApp tinha mais de um ficheiro seleccionado. "
                "O rascunho foi fechado e a publicação será tentada de novo."
            )
        if send is None:
            self._reset_composer(window)
            return False, f"O botão de enviar não apareceu em {SEND_WAIT_SECONDS} s (ficheiro demasiado grande?)."

        try:
            self.send_clicked = True
            send.click_input()
        except Exception as exc:
            return False, f"Erro ao clicar no botão de enviar: {exc}"

        self._log(
            f"Botão de enviar ({len(files)} seleccionado{'s' if len(files) > 1 else ''}) clicado. "
            "A confirmar o retorno ao Status..."
        )

        if not self._confirm_return_to_status(window):
            return False, (
                "A publicação não pôde ser confirmada. "
                "O WhatsApp não regressou ao estado Status/My status."
            )

        return True, f"Publicação confirmada no WhatsApp: {label}"
