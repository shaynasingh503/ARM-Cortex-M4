"""Local web control plane for the Renode STM32F407 project demo."""

from __future__ import annotations

import argparse
import copy
import json
import re
import socket
import subprocess
import shutil
import sys
import threading
import time
import webbrowser
import xml.etree.ElementTree as ET
from collections import deque
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
WEB_ROOT = Path(__file__).resolve().parent
ANSI_ESCAPE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
HEX_WORD = re.compile(r"0x[0-9a-fA-F]{1,8}\Z")
ADC_REFERENCE_VOLTS = 3.3
ADC_FULL_SCALE = 131072

REGISTER_MAP = [
    ("RCC AHB1ENR", 0x40023830), ("RCC APB1ENR", 0x40023840),
    ("RCC APB2ENR", 0x40023844),
    ("GPIOA MODER", 0x40020000), ("GPIOA AFRL", 0x40020020),
    ("GPIOD MODER", 0x40020C00), ("GPIOD IDR", 0x40020C10),
    ("GPIOD ODR", 0x40020C14),
    ("USART2 SR", 0x40004400), ("USART2 BRR", 0x40004408),
    ("USART2 CR1", 0x4000440C),
    ("TIM2 CR1", 0x40000000), ("TIM2 DIER", 0x4000000C),
    ("TIM2 CNT", 0x40000024), ("TIM2 PSC", 0x40000028),
    ("TIM2 ARR", 0x4000002C),
    ("I2C1 CR1", 0x40005400), ("SPI1 CR1", 0x40013000),
    ("SPI1 SR", 0x40013008),
    ("NVIC ISER0", 0xE000E100), ("NVIC ISER1", 0xE000E104),
]


def timestamp() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


class RenodeSession:
    """Owns one local Renode process, its UART socket, and observed telemetry."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._monitor_write_lock = threading.Lock()
        self._monitor_condition = threading.Condition()
        self._monitor_sequence = 0
        self._monitor_lines: deque[tuple[int, str]] = deque(maxlen=4000)
        self._process: subprocess.Popen[str] | None = None
        self._uart: socket.socket | None = None
        self._test_thread: threading.Thread | None = None
        self._state: dict[str, Any] = {
            "status": "stopped", "adc_target": 1.0, "adc_sample": None,
            "adc_voltage": None, "led": "unknown", "gpio_ready": False,
            "uart_ready": False, "bmp180": "not checked", "bmp180_id": None,
            "spi": "not checked", "ticks": 0, "rx_count": 0,
            "temperature_c": None, "pressure_hpa": None,
            "events": [], "history": [], "uart_log": [], "monitor_messages": [],
            "error": None,
        }
        self._tests: dict[str, Any] = {"running": False, "passed": 0, "failed": 0,
                                      "total": 0, "cases": [], "output": "No test run in this session."}
        self._append_event("Web control server ready")

    def _append_event(self, message: str, level: str = "info") -> None:
        with self._lock:
            events = self._state["events"]
            events.append({"time": timestamp(), "message": message, "level": level})
            del events[:-160]

    def _reset_telemetry(self) -> None:
        with self._lock:
            target = self._state["adc_target"]
            events = self._state["events"]
            self._state.update({
                "status": "starting", "adc_target": target, "adc_sample": None,
                "adc_voltage": None, "led": "unknown", "gpio_ready": False,
                "uart_ready": False, "bmp180": "not checked", "bmp180_id": None,
                "spi": "not checked", "ticks": 0, "rx_count": 0,
                "temperature_c": None, "pressure_hpa": None,
                "events": events, "history": [], "uart_log": [], "error": None,
            })

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            state = copy.deepcopy(self._state)
            process = self._process
            if process is None or process.poll() is not None:
                if state["status"] not in ("stopped", "testing"):
                    state["status"] = "stopped"
            return state

    def test_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._tests)

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return {"ok": True, "message": "Simulation is already running."}
            self._process = None
            self._uart = None
            self._reset_telemetry()

        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            probe.bind(("127.0.0.1", 0))
            uart_port = probe.getsockname()[1]
        finally:
            probe.close()

        voltage = float(self.snapshot()["adc_target"])
        commands = (
            "include @renode/board.resc; "
            f"sysbus.spi1.adc.vin Volts {voltage:.2f}; "
            f'emulation CreateServerSocketTerminal {uart_port} "web_uart" false; '
            "connector Connect sysbus.usart2 web_uart"
        )
        try:
            process = subprocess.Popen(
                ["renode", "--console", "--disable-gui", "--execute", commands],
                cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, errors="replace",
            )
        except OSError as error:
            with self._lock:
                self._state["status"] = "error"
                self._state["error"] = str(error)
            self._append_event(f"Could not launch Renode: {error}", "error")
            return {"ok": False, "message": str(error)}

        with self._lock:
            self._process = process
        threading.Thread(target=self._read_monitor, args=(process,), daemon=True).start()
        threading.Thread(target=self._connect_uart, args=(process, uart_port), daemon=True).start()
        self._append_event("Loading virtual STM32F407 platform")
        return {"ok": True, "message": "Renode is loading; waiting for USART2."}

    def _read_monitor(self, process: subprocess.Popen[str]) -> None:
        if process.stdout is None:
            return
        for raw_line in process.stdout:
            line = ANSI_ESCAPE.sub("", raw_line).strip()
            if not line:
                continue
            with self._monitor_condition:
                self._monitor_sequence += 1
                self._monitor_lines.append((self._monitor_sequence, line))
                self._monitor_condition.notify_all()
            if "WARNING" in line or "ERROR" in line or "Exception" in line:
                with self._lock:
                    messages = self._state["monitor_messages"]
                    messages.append(line[:240])
                    del messages[:-80]
                if "ERROR" in line or "Exception" in line:
                    self._append_event(line[:180], "error")

    def _connect_uart(self, process: subprocess.Popen[str], port: int) -> None:
        client: socket.socket | None = None
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline and process.poll() is None:
            try:
                client = socket.create_connection(("127.0.0.1", port), timeout=0.5)
                break
            except OSError:
                time.sleep(0.2)
        if client is None:
            with self._lock:
                if self._process is process:
                    self._state["status"] = "error"
                    self._state["error"] = "Could not connect to Renode's UART socket."
            self._append_event("Could not connect to Renode's UART socket", "error")
            return

        client.settimeout(1.0)
        with self._lock:
            if self._process is not process:
                client.close()
                return
            self._uart = client
            self._state["status"] = "running"
        try:
            if process.stdin is None:
                raise OSError("Renode monitor input is unavailable")
            with self._monitor_write_lock:
                process.stdin.write("start\n")
                process.stdin.flush()
            self._append_event("USART2 connected; simulation started")
            pending = ""
            while process.poll() is None:
                try:
                    chunk = client.recv(1024)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                pending += chunk.decode("ascii", errors="replace")
                while "\n" in pending:
                    line, pending = pending.split("\n", 1)
                    line = line.strip("\r\t ")
                    if line:
                        self._handle_uart_line(line)
        except OSError as error:
            if process.poll() is None:
                self._append_event(f"UART connection ended: {error}", "warning")
        finally:
            client.close()
            with self._lock:
                if self._uart is client:
                    self._uart = None

    def _handle_uart_line(self, line: str) -> None:
        event: str | None = None
        with self._lock:
            self._state["uart_log"].append({"time": timestamp(), "line": line})
            del self._state["uart_log"][:-240]
            self._state["history"].append({
                "time": time.time(), "voltage": self._state["adc_voltage"],
                "ticks": self._state["ticks"], "led": self._state["led"],
            })
            if line == "GPIO_READY":
                self._state["gpio_ready"] = True
                event = "GPIO initialized"
            elif line == "UART_READY":
                self._state["uart_ready"] = True
                event = "USART2 initialized"
            elif line == "BMP180_READY":
                self._state["bmp180"] = "ready"
                self._state["bmp180_id"] = "0x55"
                event = "BMP180 chip ID 0x55 detected over I2C1"
            elif line == "BMP180_MISSING":
                self._state["bmp180"] = "not detected"
                event = "BMP180 was not detected"
            elif line == "SPI_ADC_READY":
                self._state["spi"] = "ready"
                event = "AD4011 ADC initialized over SPI1"
            elif line == "SPI_ADC_ERROR":
                self._state["spi"] = "error"
                event = "SPI ADC transfer failed"
            elif line.startswith("SPI_ADC_RAW="):
                try:
                    sample = int(line.split("=", 1)[1], 16)
                    voltage = sample * ADC_REFERENCE_VOLTS / ADC_FULL_SCALE
                    self._state["adc_sample"] = sample
                    self._state["adc_voltage"] = voltage
                    event = f"ADC sample {sample} = {voltage:.4f} V"
                except ValueError:
                    event = f"Invalid ADC UART record: {line}"
            elif line == "LED_ON":
                self._state["led"] = "on"
                event = "PD12 green LED ON"
            elif line == "LED_OFF":
                self._state["led"] = "off"
                event = "PD12 green LED OFF"
            elif line == "TICK":
                self._state["ticks"] += 10
                event = f"TIM2 heartbeat; {self._state['ticks']} timer updates"
            elif line == "RX_OK":
                self._state["rx_count"] += 1
                event = "USART2 receive interrupt returned RX_OK"
            else:
                event = line
            history = self._state["history"]
            del history[:-240]
        if event:
            self._append_event(event)

    def _write_monitor(self, command: str) -> None:
        with self._monitor_write_lock:
            process = self._process
            if process is None or process.poll() is not None or process.stdin is None:
                raise RuntimeError("Renode is not running")
            process.stdin.write(command + "\n")
            process.stdin.flush()

    def pause(self) -> dict[str, Any]:
        self._write_monitor("pause")
        with self._lock:
            self._state["status"] = "paused"
        self._append_event("Simulation paused")
        return {"ok": True, "message": "Simulation paused."}

    def resume(self) -> dict[str, Any]:
        self._write_monitor("start")
        with self._lock:
            self._state["status"] = "running"
        self._append_event("Simulation resumed")
        return {"ok": True, "message": "Simulation resumed."}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            process = self._process
            client = self._uart
            self._process = None
            self._uart = None
            self._state["status"] = "stopped"
        if client is not None:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            client.close()
        if process is not None and process.poll() is None:
            try:
                if process.stdin is not None:
                    process.stdin.write("quit\n")
                    process.stdin.flush()
                process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
        self._append_event("Simulation stopped")
        return {"ok": True, "message": "Simulation stopped."}

    def reset(self) -> dict[str, Any]:
        self.stop()
        return self.start()

    def set_adc_voltage(self, value: Any) -> dict[str, Any]:
        try:
            voltage = float(value)
        except (TypeError, ValueError):
            return {"ok": False, "message": "Enter an ADC voltage from 0.0 to 3.3 V."}
        if not 0.0 <= voltage <= 3.3:
            return {"ok": False, "message": "ADC voltage must be between 0.0 and 3.3 V."}
        with self._lock:
            self._state["adc_target"] = voltage
        self._append_event(f"ADC input set to {voltage:.2f} V; restarting firmware to sample it")
        return self.reset()

    def send_uart(self, message: Any) -> dict[str, Any]:
        if not isinstance(message, str) or not message or len(message) > 40:
            return {"ok": False, "message": "Enter 1 to 40 ASCII characters."}
        try:
            payload = message.encode("ascii")
        except UnicodeEncodeError:
            return {"ok": False, "message": "UART input accepts ASCII text only."}
        with self._lock:
            uart = self._uart
        if uart is None:
            return {"ok": False, "message": "Start the simulation and wait for the UART connection."}
        try:
            uart.sendall(payload)
        except OSError as error:
            return {"ok": False, "message": f"UART send failed: {error}"}
        self._append_event(f"UART TX: {message}")
        return {"ok": True, "message": f"Sent {len(payload)} byte(s)."}

    def read_registers(self) -> dict[str, Any]:
        with self._lock:
            process = self._process
            old_status = self._state["status"]
        if process is None or process.poll() is not None:
            return {"ok": False, "message": "Start the simulation to read registers."}
        was_running = old_status == "running"
        if was_running:
            self._write_monitor("pause")
        try:
            core_registers: list[dict[str, Any]] = []
            for index in range(16):
                value = self._query_hex(f"sysbus.cpu GetRegister {index}")
                name = (f"R{index}" if index < 13 else {13: "SP", 14: "LR", 15: "PC"}[index])
                core_registers.append({"name": name, "value": f"0x{value:08X}"})
            peripheral_registers: list[dict[str, Any]] = []
            for name, address in REGISTER_MAP:
                value = self._query_hex(f"sysbus ReadDoubleWord 0x{address:08X}")
                peripheral_registers.append({
                    "name": name, "address": f"0x{address:08X}",
                    "value": f"0x{value:08X}", "raw": value,
                })
            odr = next(row["raw"] for row in peripheral_registers if row["name"] == "GPIOD ODR")
            with self._lock:
                if was_running and self._process is process:
                    self._write_monitor("start")
                self._state["status"] = old_status
            self._append_event("Live CPU and peripheral registers refreshed")
            return {"ok": True, "core": core_registers,
                    "peripherals": peripheral_registers,
                    "gpiod_odr_bits": [
                        {"bit": bit, "value": (odr >> bit) & 1}
                        for bit in range(15, 7, -1)
                    ]}
        except (RuntimeError, TimeoutError, OSError) as error:
            if was_running and self._process is process and process.poll() is None:
                try:
                    self._write_monitor("start")
                except (RuntimeError, OSError):
                    pass
            with self._lock:
                self._state["status"] = old_status
            return {"ok": False, "message": str(error)}

    def _query_hex(self, command: str) -> int:
        with self._monitor_write_lock:
            process = self._process
            if process is None or process.poll() is not None or process.stdin is None:
                raise RuntimeError("Renode stopped during the register read")
            with self._monitor_condition:
                sequence = self._monitor_sequence
            process.stdin.write(command + "\n")
            process.stdin.flush()
            deadline = time.monotonic() + 3
            with self._monitor_condition:
                while time.monotonic() < deadline:
                    for line_sequence, line in self._monitor_lines:
                        if line_sequence > sequence and HEX_WORD.fullmatch(line):
                            return int(line, 16)
                    remaining = deadline - time.monotonic()
                    if remaining > 0:
                        self._monitor_condition.wait(remaining)
            raise TimeoutError(f"No register value received for {command}")

    def run_tests(self) -> dict[str, Any]:
        with self._lock:
            if self._tests["running"]:
                return {"ok": False, "message": "Tests are already running."}
            self._tests.update({"running": True, "passed": 0, "failed": 0,
                                "total": 0, "cases": [], "output": "Preparing test run…"})
        self.stop()
        threading.Thread(target=self._run_test_worker, daemon=True).start()
        return {"ok": True, "message": "Renode was stopped and the automated suite is starting."}

    def _run_test_worker(self) -> None:
        for generated in (ROOT / "robot_output.xml", ROOT / "log.html", ROOT / "report.html"):
            generated.unlink(missing_ok=True)
        try:
            renode_executable = shutil.which("renode")
            if renode_executable is None:
                raise FileNotFoundError("Renode was not found on PATH")
            renode_directory = Path(renode_executable).resolve().parent
            test_runner = renode_directory / "tests" / "run_tests.py"
            robot_css = renode_directory / "tests" / "robot.css"
            completed = subprocess.run(
                [
                    sys.executable, str(test_runner), "--css-file", str(robot_css),
                    "--exclude", "exclude_windows", "--exclude", "exclude_portable",
                    "--skip", "skip_windows",
                    "--robot-framework-remote-server-full-directory", str(renode_directory),
                    "--robot-framework-remote-server-name=renode.exe",
                    "-r", str(ROOT), ".\\tests\\renode_peripherals.robot",
                ],
                cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=300,
            )
            output = (completed.stdout + "\n" + completed.stderr)[-12000:]
            cases: list[dict[str, str]] = []
            xml_path = ROOT / "robot_output.xml"
            if xml_path.exists():
                tree = ET.parse(xml_path)
                for test in tree.findall(".//test"):
                    status = test.find("status")
                    if status is not None:
                        cases.append({"name": test.get("name", "Unnamed test"),
                                      "status": status.get("status", "UNKNOWN"),
                                      "message": status.get("message", "")})
            passed = sum(case["status"] == "PASS" for case in cases)
            failed = sum(case["status"] in ("FAIL", "ERROR") for case in cases)
            if not cases and completed.returncode != 0:
                cases = [{"name": "Renode test runner", "status": "FAIL",
                          "message": output[-1200:]}]
                failed = 1
            with self._lock:
                self._tests.update({"running": False, "passed": passed, "failed": failed,
                                    "total": len(cases), "cases": cases,
                                    "output": output or "No console output was produced.",
                                    "exit_code": completed.returncode})
            self._append_event(f"Validation finished: {passed} passed, {failed} failed",
                               "error" if failed else "info")
        except (OSError, subprocess.TimeoutExpired, ET.ParseError) as error:
            with self._lock:
                self._tests.update({"running": False, "output": str(error),
                                    "cases": [{"name": "Renode test runner", "status": "FAIL",
                                               "message": str(error)}],
                                    "total": 1, "passed": 0, "failed": 1})
            self._append_event(f"Validation failed: {error}", "error")


SESSION = RenodeSession()


class WebHandler(SimpleHTTPRequestHandler):
    server_version = "CortexM4Dashboard/1.0"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{timestamp()}] {self.address_string()} {fmt % args}")

    def _json(self, payload: Any, status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/api/state":
            self._json({"state": SESSION.snapshot(), "tests": SESSION.test_snapshot()})
        elif self.path == "/api/registers":
            self._json(SESSION.read_registers())
        elif self.path == "/api/tests":
            self._json(SESSION.test_snapshot())
        elif self.path in ("/report.html", "/log.html"):
            report = ROOT / self.path.lstrip("/")
            if not report.is_file():
                self._json({"ok": False, "message": "Run the Robot suite first to generate this report."}, 404)
                return
            data = report.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        else:
            super().do_GET()

    def do_POST(self) -> None:
        if not self.path.startswith("/api/"):
            self._json({"ok": False, "message": "Unknown API route."}, 404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 8192:
                self._json({"ok": False, "message": "Request is too large."}, 413)
                return
            payload = json.loads(self.rfile.read(size) or b"{}")
            action = payload.get("action")
            actions = {
                "start": lambda: SESSION.start(),
                "pause": lambda: SESSION.pause(),
                "resume": lambda: SESSION.resume(),
                "stop": lambda: SESSION.stop(),
                "reset": lambda: SESSION.reset(),
                "set_adc": lambda: SESSION.set_adc_voltage(payload.get("voltage")),
                "uart": lambda: SESSION.send_uart(payload.get("message")),
                "run_tests": lambda: SESSION.run_tests(),
            }
            if action not in actions:
                self._json({"ok": False, "message": "Unknown action."}, 400)
                return
            self._json(actions[action]())
        except (ValueError, json.JSONDecodeError) as error:
            self._json({"ok": False, "message": str(error)}, 400)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local STM32F407 project website.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), WebHandler)
    print(f"Virtual ARM Cortex-M4 website: http://127.0.0.1:{args.port}")
    print("This web server listens on this computer only. Press Ctrl+C to stop it.")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        SESSION.stop()
        server.server_close()


if __name__ == "__main__":
    main()
