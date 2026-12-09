import time
from pathlib import Path
from pywinauto import Desktop

# Títulos aceites para a janela do WhatsApp Desktop (por ordem de preferência)
WINDOW_TITLES = ("WhatsApp Beta", "WhatsApp")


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

    def _find_button(self, window, name):
        try:
            for button in window.descendants(control_type="Button"):
                try:
                    if (
                        button.is_visible()
                        and button.is_enabled()
                        and button.window_text().strip() == name
                    ):
                        return button
                except Exception:
                    pass
        except Exception:
            pass
        return None

    def _click_button(self, window, name):
        button = self._find_button(window, name)
        if button is None:
            return False, f"Botão {name!r} não foi encontrado."
        try:
            button.click_input()
            time.sleep(1)
            return True, f"Botão {name!r} clicado."
        except Exception as exc:
            return False, f"Erro ao clicar {name!r}: {exc}"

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

    def _wait_send(self, window, seconds=15):
        end = time.time() + seconds
        while time.time() < end:
            button = self._find_button(window, "Send 1 selected")
            if button is not None:
                return button
            if self._find_button(window, "Send 2 selected") is not None:
                return "SEND2"
            time.sleep(0.5)
        return None

    def _confirm_return_to_status(self, window, seconds=20):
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
                        if "my status" in name:
                            my_status = True
                        if (
                            "send 1 selected" in name
                            or "send 2 selected" in name
                            or "remove attachment" in name
                        ):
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
        ficheiro = Path(ficheiro)
        self.send_clicked = False

        if not ficheiro.exists():
            return False, "O ficheiro seleccionado não existe."

        ok, message = self.activate()
        self._log(message)
        if not ok:
            return False, message

        window = self._find_window()
        if window is None:
            return False, "A janela do WhatsApp desapareceu após a activação."

        ok, message = self._click_button(window, "Status")
        self._log(message)
        if not ok:
            return False, message

        time.sleep(2)

        ok, message = self._click_button(window, "Photo and video")
        self._log(message)
        if not ok:
            return False, message

        time.sleep(1)

        dialog = self._find_open_dialog()
        if dialog is None:
            return False, "A janela 'Open' não foi encontrada."

        ok, message = self._select_file(dialog, ficheiro)
        self._log(message)
        if not ok:
            return False, message

        self._log("A aguardar o carregamento do ficheiro no WhatsApp...")

        send = self._wait_send(window)
        if send == "SEND2":
            return False, (
                "O WhatsApp apresentou 'Send 2 selected'. "
                "A publicação foi interrompida."
            )
        if send is None:
            return False, "O botão 'Send 1 selected' não foi detectado."

        try:
            self.send_clicked = True
            send.click_input()
        except Exception as exc:
            return False, f"Erro ao clicar em 'Send 1 selected': {exc}"

        self._log(
            "Botão 'Send 1 selected' clicado. "
            "A confirmar o retorno ao Status..."
        )

        if not self._confirm_return_to_status(window):
            return False, (
                "A publicação não pôde ser confirmada. "
                "O WhatsApp não regressou ao estado Status/My status."
            )

        return True, f"Publicação confirmada no WhatsApp: {ficheiro.name}"
