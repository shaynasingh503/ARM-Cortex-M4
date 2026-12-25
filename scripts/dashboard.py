"""Free Tkinter dashboard for the Renode STM32F407 virtual demo."""

from __future__ import annotations

import queue
import socket
import subprocess
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


ROOT = Path(__file__).resolve().parent.parent
ADC_REFERENCE_VOLTS = 3.3
ADC_FULL_SCALE = 131072


class Dashboard:
    """Launch Renode and turn firmware UART lines into dashboard indicators."""

    def __init__(self, window: tk.Tk) -> None:
        self.window = window
        self.window.title("Virtual Microcontroller Dashboard | STM32F407")
        self.window.geometry("900x620")
        self.window.minsize(720, 500)
        self.window.configure(bg="#101820")

        self.process: subprocess.Popen[str] | None = None
        self.uart_socket: socket.socket | None = None
        self.output_queue: queue.Queue[str] = queue.Queue()
        self.tick_count = 0
        self.rx_count = 0
        self.states: dict[str, tk.StringVar] = {}
        self.indicators: dict[str, tk.Label] = {}
        self._build_ui()

        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.after(150, self._poll)

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 10), padding=7)

        header = tk.Frame(self.window, bg="#101820", padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="Virtual Microcontroller Dashboard",
                 font=("Segoe UI", 21, "bold"), fg="#f2f6fa", bg="#101820").pack(anchor="w")
        tk.Label(header, text="STM32F407 Cortex-M4  ·  Renode simulation  ·  Live firmware UART",
                 font=("Segoe UI", 10), fg="#9db0c2", bg="#101820").pack(anchor="w", pady=(4, 0))

        controls = tk.Frame(self.window, bg="#101820", padx=22)
        controls.pack(fill="x", pady=(0, 12))
        self.start_button = ttk.Button(controls, text="Start simulation", command=self.start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(controls, text="Stop simulation", command=self.stop, state="disabled")
        self.stop_button.pack(side="left", padx=8)
        self.ping_button = ttk.Button(controls, text="Send UART P", command=self.send_uart_byte, state="disabled")
        self.ping_button.pack(side="left")
        self.process_state = tk.StringVar(value="Simulation stopped")
        tk.Label(controls, textvariable=self.process_state, font=("Segoe UI", 10),
                 fg="#c4d1dc", bg="#101820").pack(side="left", padx=12)

        cards = tk.Frame(self.window, bg="#101820", padx=16)
        cards.pack(fill="x")
        definitions = [
            ("GPIO LED", "Waiting", "LED"),
            ("USART2 UART", "Waiting", "UART"),
            ("BMP180 · I2C1", "Waiting", "I2C"),
            ("AD4011 · SPI1", "Waiting", "SPI"),
            ("ADC voltage", "—", "VOLTAGE"),
            ("Timer interrupts", "0", "TICKS"),
        ]
        for index, (title, initial, key) in enumerate(definitions):
            card = tk.Frame(cards, bg="#1b2a36", padx=16, pady=14,
                            highlightthickness=1, highlightbackground="#2b4050")
            card.grid(row=index // 3, column=index % 3, sticky="nsew", padx=6, pady=6)
            tk.Label(card, text=title, font=("Segoe UI", 10), fg="#a9bdcc",
                     bg="#1b2a36").pack(anchor="w")
            value = tk.StringVar(value=initial)
            self.states[key] = value
            color = tk.Label(card, text="●", font=("Segoe UI", 14, "bold"),
                             fg="#607482", bg="#1b2a36")
            color.pack(side="left", pady=(7, 0))
            self.indicators[key] = color
            tk.Label(card, textvariable=value, font=("Segoe UI", 17, "bold"),
                     fg="#f2f6fa", bg="#1b2a36").pack(side="left", padx=9, pady=(7, 0))
        for column in range(3):
            cards.grid_columnconfigure(column, weight=1, uniform="card")

        event_panel = tk.Frame(self.window, bg="#1b2a36", padx=14, pady=12)
        event_panel.pack(fill="both", expand=True, padx=22, pady=(10, 8))
        tk.Label(event_panel, text="Live firmware events", font=("Segoe UI", 12, "bold"),
                 fg="#f2f6fa", bg="#1b2a36").pack(anchor="w", pady=(0, 8))
        self.events = tk.Listbox(event_panel, bg="#0c1319", fg="#b9f6ca",
                                 font=("Consolas", 10), borderwidth=0,
                                 highlightthickness=0, selectbackground="#28485b")
        self.events.pack(fill="both", expand=True)
        footer = tk.Label(self.window,
                          text="UART test: click ‘Send UART P’; RX OK confirms the USART2 receive interrupt.",
                          font=("Segoe UI", 9), fg="#9db0c2", bg="#101820", padx=22, pady=8)
        footer.pack(fill="x")

    def start(self) -> None:
        if self.process is not None and self.process.poll() is None:
            return
        try:
            # Pick an unused local port for Renode's bidirectional UART socket.
            port_probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            port_probe.bind(("127.0.0.1", 0))
            uart_port = port_probe.getsockname()[1]
            port_probe.close()
            monitor_commands = (
                "include @renode/board.resc; "
                f'emulation CreateServerSocketTerminal {uart_port} "dashboard_uart" false; '
                "connector Connect sysbus.usart2 dashboard_uart"
            )
            self.process = subprocess.Popen(
                ["renode", "--console", "--disable-gui", "--execute", monitor_commands],
                cwd=ROOT,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
            )
            self.tick_count = 0
            self.rx_count = 0
            self._reset_cards()
            self.start_button.configure(state="disabled")
            self.stop_button.configure(state="normal")
            self.ping_button.configure(state="normal")
            self.process_state.set("Starting Renode…")
            threading.Thread(target=self._read_process_output, daemon=True).start()
            threading.Thread(target=self._connect_uart, args=(uart_port,), daemon=True).start()
            self._event("Launching Renode virtual STM32F407")
        except FileNotFoundError:
            messagebox.showerror("Renode not found", "Install Renode and make sure `renode` is available in PATH.")
        except OSError as error:
            messagebox.showerror("Could not start Renode", str(error))

    def _reset_cards(self) -> None:
        for key, label in [("LED", "Waiting"), ("UART", "Waiting"), ("I2C", "Waiting"),
                           ("SPI", "Waiting"), ("VOLTAGE", "—"), ("TICKS", "0")]:
            self.states[key].set(label)
            self.indicators[key].configure(fg="#607482")

    def _read_process_output(self) -> None:
        process = self.process
        if process is not None and process.stdout is not None:
            for line in process.stdout:
                self.output_queue.put("@MONITOR:" + line.rstrip())

    def _connect_uart(self, port: int) -> None:
        """Connect to Renode before starting the CPU so no startup bytes are lost."""
        process = self.process
        if process is None:
            return
        deadline = time.monotonic() + 30
        client: socket.socket | None = None
        while time.monotonic() < deadline and process.poll() is None:
            try:
                client = socket.create_connection(("127.0.0.1", port), timeout=0.5)
                break
            except OSError:
                time.sleep(0.2)
        if client is None:
            self.output_queue.put("@SOCKET_ERROR: Could not connect to Renode's UART socket.")
            return

        self.uart_socket = client
        try:
            if process.stdin is None:
                raise OSError("Renode monitor input is unavailable")
            process.stdin.write("start\n")
            process.stdin.flush()
            self.output_queue.put("@CONNECTED")
            pending = ""
            while process.poll() is None:
                chunk = client.recv(1024)
                if not chunk:
                    break
                pending += chunk.decode("ascii", errors="replace")
                while "\n" in pending:
                    line, pending = pending.split("\n", 1)
                    line = line.rstrip("\r").strip()
                    if line:
                        self.output_queue.put("@UART:" + line)
            if pending.strip():
                self.output_queue.put("@UART:" + pending.strip())
        except (OSError, BrokenPipeError) as error:
            self.output_queue.put(f"@SOCKET_ERROR: UART connection ended: {error}")
        finally:
            client.close()
            if self.uart_socket is client:
                self.uart_socket = None

    def _poll(self) -> None:
        while not self.output_queue.empty():
            line = self.output_queue.get_nowait()
            if line == "@CONNECTED":
                self.process_state.set("Renode running · UART connected")
                self.ping_button.configure(state="normal")
                self._event("UART connected; simulation started")
            elif line.startswith("@UART:"):
                self._handle_uart_line(line[6:])
            elif line.startswith("@SOCKET_ERROR:"):
                self._event(line[14:180], error=True)
            elif line.startswith("@MONITOR:"):
                monitor_line = line[9:]
                if "ERROR" in monitor_line or "Exception" in monitor_line or "denied" in monitor_line.lower():
                    self._event(monitor_line[:180], error=True)

        if self.process is not None:
            if self.process.poll() is None:
                if self.uart_socket is None:
                    self.process_state.set("Starting Renode…")
            else:
                self.process_state.set("Renode stopped")
                self.start_button.configure(state="normal")
                self.stop_button.configure(state="disabled")
                self.ping_button.configure(state="disabled")
                self.process = None

        self.window.after(150, self._poll)

    def _handle_uart_line(self, line: str) -> None:
        if line == "GPIO_READY":
            self._set("LED", "Ready", True)
        elif line == "UART_READY":
            self._set("UART", "Ready", True)
        elif line == "BMP180_READY":
            self._set("I2C", "BMP180 ready", True)
        elif line == "BMP180_MISSING":
            self._set("I2C", "Not detected", False)
        elif line == "SPI_ADC_READY":
            self._set("SPI", "ADC ready", True)
        elif line == "SPI_ADC_ERROR":
            self._set("SPI", "Read error", False)
        elif line.startswith("SPI_ADC_RAW="):
            try:
                sample = int(line.split("=", 1)[1], 16)
                voltage = sample * ADC_REFERENCE_VOLTS / ADC_FULL_SCALE
                self.states["VOLTAGE"].set(f"{voltage:.4f} V")
                self.indicators["VOLTAGE"].configure(fg="#36c5f0")
            except ValueError:
                self._event(f"Unrecognized ADC sample: {line}", error=True)
        elif line == "LED_ON":
            self._set("LED", "ON", True, color="#39d98a")
            self._event("PD12 LED switched ON")
        elif line == "LED_OFF":
            self._set("LED", "OFF", True, color="#607482")
            self._event("PD12 LED switched OFF")
        elif line == "TICK":
            self.tick_count += 10
            self.states["TICKS"].set(str(self.tick_count))
            self.indicators["TICKS"].configure(fg="#36c5f0")
            self._event(f"TIM2 heartbeat · {self.tick_count} updates")
        elif line == "RX_OK":
            self.rx_count += 1
            self._set("UART", f"RX OK ({self.rx_count})", True)
            self._event("USART2 receive interrupt acknowledged input")
        elif line.endswith("READY") or line.endswith("ERROR"):
            self._event(line, error=line.endswith("ERROR"))

    def _set(self, key: str, value: str, good: bool, color: str | None = None) -> None:
        self.states[key].set(value)
        self.indicators[key].configure(fg=color or ("#39d98a" if good else "#ff6b6b"))

    def _event(self, message: str, error: bool = False) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.events.insert(tk.END, f"{stamp}  {message}")
        self.events.itemconfigure(tk.END, fg="#ff8b8b" if error else "#b9f6ca")
        self.events.yview_moveto(1.0)

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self.process_state.set("Stopping Renode…")

    def send_uart_byte(self) -> None:
        if self.process is None or self.process.poll() is not None or self.uart_socket is None:
            return
        try:
            self.uart_socket.sendall(b"P")
            self._event("Injected ASCII P into USART2")
        except OSError as error:
            self._event(f"Could not send UART input: {error}", error=True)

    def close(self) -> None:
        self.stop()
        self.window.destroy()


def main() -> None:
    window = tk.Tk()
    Dashboard(window)
    window.mainloop()


if __name__ == "__main__":
    main()
