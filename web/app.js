const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const pages = {
  hardware: "Virtual hardware",
  dashboard: "Live dashboard",
  registers: "Register viewer",
  tests: "Test reports",
};
let latestState = null;
let latestTests = null;
let toastTimer = null;
let registerRows = [];

function showToast(message, error = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", error);
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3200);
}

async function apiGet(path) {
  const response = await fetch(path, { cache: "no-store" });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json();
}

async function apiPost(action, values = {}) {
  const response = await fetch("/api/action", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, ...values }),
  });
  const result = await response.json();
  if (!response.ok || !result.ok) throw new Error(result.message || "Action failed");
  return result;
}

function setView(view) {
  $$(".nav-tab").forEach((button) => button.classList.toggle("active", button.dataset.view === view));
  $$(".view").forEach((section) => section.classList.toggle("active", section.id === `view-${view}`));
  $("#page-title").textContent = pages[view] || pages.hardware;
  if (view === "registers" && !registerRows.length && latestState?.status !== "stopped") refreshRegisters();
  history.replaceState(null, "", `#${view}`);
}

function setDot(id, value) {
  const node = $(id);
  node.className = `status-dot${value === true ? " ok" : value === false ? " bad" : ""}`;
}

function renderStatus(state) {
  const status = state.status || "stopped";
  const label = status.toUpperCase();
  const pill = $("#status-pill");
  pill.innerHTML = `<i></i> ${label}`;
  pill.classList.toggle("live", status === "running");
  pill.classList.toggle("paused", status === "paused");
  $("#connection-dot").className = `connection-dot${status === "running" ? " live" : status === "paused" ? " paused" : ""}`;
  $("#side-status").textContent = status === "running" ? "Renode connected" : status[0].toUpperCase() + status.slice(1);
  $("#svg-cpu-status").textContent = status === "running" ? "CORTEX-M4 RUNNING" : status.toUpperCase();
  const pauseButton = $('[data-action="pause"]');
  pauseButton.textContent = status === "paused" ? "▶ Resume" : "Ⅱ Pause";
  pauseButton.dataset.action = status === "paused" ? "resume" : "pause";
}

function renderState(state) {
  latestState = state;
  renderStatus(state);
  $("#gpio-state").textContent = state.led === "unknown" ? (state.gpio_ready ? "Ready" : "Waiting") : state.led.toUpperCase();
  $("#uart-state").textContent = state.uart_ready ? "Ready" : "Waiting";
  $("#i2c-state").textContent = state.bmp180 === "ready" ? "BMP180 · ID 0x55" : state.bmp180;
  $("#spi-state").textContent = state.spi;
  setDot("#gpio-dot", state.led === "unknown" ? state.gpio_ready : true);
  setDot("#uart-dot", state.uart_ready);
  setDot("#i2c-dot", state.bmp180 === "ready" ? true : state.bmp180 === "not detected" ? false : null);
  setDot("#spi-dot", state.spi === "ready" ? true : state.spi === "error" ? false : null);

  const isOn = state.led === "on";
  $("#svg-led").classList.toggle("on", isOn);
  $("#svg-led-halo").classList.toggle("on", isOn);
  $("#pin-pd12").textContent = state.led === "unknown" ? "—" : state.led.toUpperCase();
  $("#pin-pd12").style.color = isOn ? "#47d7a0" : "";
  $("#svg-voltage").textContent = state.adc_voltage == null ? `${Number(state.adc_target).toFixed(2)} V target` : `${state.adc_voltage.toFixed(4)} V`;
  $("#voltage-label").textContent = `${Number(state.adc_target).toFixed(2)} V`;
  $("#adc-range").value = state.adc_target;
  $("#dash-led").textContent = state.led === "unknown" ? "—" : state.led.toUpperCase();
  $("#dash-led-sub").textContent = state.led === "unknown" ? "Waiting for firmware" : "GPIOD output · pin 12";
  $("#dash-adc").textContent = state.adc_voltage == null ? "—" : `${state.adc_voltage.toFixed(4)} V`;
  $("#dash-adc-sub").textContent = state.adc_sample == null ? "No sample yet" : `Raw sample ${state.adc_sample} · SPI1`;
  $("#chart-voltage-value").textContent = state.adc_voltage == null ? "—" : `${state.adc_voltage.toFixed(4)} V`;
  $("#sensor-voltage").textContent = state.adc_voltage == null ? "—" : `${state.adc_voltage.toFixed(4)} V`;
  $("#dash-bmp").textContent = state.bmp180 === "ready" ? "DETECTED" : state.bmp180 === "not detected" ? "MISSING" : "—";
  $("#dash-bmp-sub").textContent = state.bmp180_id ? `Chip ID ${state.bmp180_id} · I2C1` : "Chip ID probe";
  $("#dash-ticks").textContent = state.ticks;
  $("#chart-tick-value").textContent = state.ticks;
  $("#chart-led-value").textContent = state.led === "unknown" ? "—" : state.led.toUpperCase();
  $("#uart-connected-label").textContent = state.uart_ready ? "USART2 READY" : "DISCONNECTED";
  $("#uart-connected-label").classList.toggle("live", state.uart_ready);

  renderTerminal(state.uart_log || []);
  drawCharts(state.history || []);
  if (state.error) showToast(state.error, true);
}

function renderTerminal(lines) {
  const terminal = $("#uart-terminal");
  const visible = lines.slice(-90);
  if (!visible.length) {
    terminal.innerHTML = '<div class="terminal-empty">Start the simulation to see firmware UART messages.</div>';
    return;
  }
  terminal.innerHTML = visible.map((entry) =>
    `<div class="terminal-line"><span class="time">${escapeHtml(entry.time)}</span>${escapeHtml(entry.line)}</div>`
  ).join("");
  terminal.scrollTop = terminal.scrollHeight;
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
}

function drawLineChart(canvas, data, getValue, color, label, clampMin = 0) {
  if (!canvas || !canvas.offsetWidth) return;
  const scale = window.devicePixelRatio || 1;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  canvas.width = width * scale;
  canvas.height = height * scale;
  const context = canvas.getContext("2d");
  context.scale(scale, scale);
  context.clearRect(0, 0, width, height);
  const left = 38, right = 12, top = 12, bottom = 26;
  const plotW = width - left - right, plotH = height - top - bottom;
  context.font = "9px DM Mono, Consolas, monospace";
  context.strokeStyle = "#26374b";
  context.fillStyle = "#74889e";
  context.lineWidth = 1;
  for (let row = 0; row <= 3; row++) {
    const y = top + plotH * row / 3;
    context.beginPath(); context.moveTo(left, y); context.lineTo(width - right, y); context.stroke();
    context.fillText(row === 0 ? label : "", 4, y + 3);
  }
  const values = data.map(getValue).filter((value) => Number.isFinite(value));
  if (!values.length) {
    context.fillStyle = "#6e8197";
    context.fillText("Waiting for live samples…", left + 10, top + plotH / 2);
    return;
  }
  let min = Math.min(...values, clampMin), max = Math.max(...values);
  if (max - min < 0.02) { max += 0.05; min = Math.max(clampMin, min - 0.05); }
  const points = values.map((value, index) => ({
    x: left + (values.length < 2 ? plotW / 2 : index * plotW / (values.length - 1)),
    y: top + plotH - ((value - min) / (max - min || 1)) * plotH,
  }));
  context.strokeStyle = color; context.lineWidth = 2; context.beginPath();
  points.forEach((point, index) => index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y));
  context.stroke();
  points.slice(-36).forEach((point) => { context.fillStyle = color; context.beginPath(); context.arc(point.x, point.y, 2.5, 0, Math.PI * 2); context.fill(); });
  context.fillStyle = "#8296aa";
  context.fillText(`${max.toFixed(label === "V" ? 2 : 0)}`, 5, top + 8);
  context.fillText(`${min.toFixed(label === "V" ? 2 : 0)}`, 5, top + plotH);
}

function drawCharts(history) {
  const withVoltage = history.filter((entry) => Number.isFinite(entry.voltage));
  drawLineChart($("#voltage-chart"), withVoltage, (entry) => entry.voltage, "#68b6ff", "V", 0);
  drawLineChart($("#led-chart"), history, (entry) => entry.led === "on" ? 1 : entry.led === "off" ? 0 : NaN, "#50d9a0", "HIGH/LOW", 0);
  drawLineChart($("#tick-chart"), history, (entry) => entry.ticks, "#f3bd63", "TICKS", 0);
}

function renderTests(tests) {
  latestTests = tests;
  $("#test-total").textContent = tests.total || (tests.running ? "…" : "—");
  $("#test-passed").textContent = tests.passed ?? "—";
  $("#test-failed").textContent = tests.failed ?? "—";
  const rate = tests.total ? `${Math.round((tests.passed / tests.total) * 100)}%` : "—";
  $("#test-rate").textContent = rate;
  $("#test-state").textContent = tests.running ? "Running" : tests.total ? "Complete" : "Not run";
  $("#run-tests").disabled = Boolean(tests.running);
  $("#run-tests").textContent = tests.running ? "◌ Running tests…" : "▶ Run all tests";
  const cases = tests.cases || [];
  $("#test-cases").innerHTML = cases.length ? cases.map((test) => {
    const status = test.status || "UNKNOWN";
    const lower = test.name.toLowerCase();
    const check = lower.includes("gpio") ? "GPIO · UART · TIM2 · NVIC" : lower.includes("bmp180") ? "I2C1 sensor chip ID" : lower.includes("ad4011") ? "SPI1 ADC voltage" : "Test runner";
    return `<tr><td>${escapeHtml(test.name)}</td><td>${check}</td><td class="${status === "PASS" ? "result-pass" : "result-fail"}">${status === "PASS" ? "✓ PASS" : `✕ ${escapeHtml(status)}`}</td><td>${escapeHtml(test.message || "Assertions completed")}</td></tr>`;
  }).join("") : `<tr><td colspan="4" class="placeholder">${tests.running ? "Waiting for Robot Framework results…" : "No tests have run from this website yet."}</td></tr>`;
  $("#test-output").textContent = tests.output || "Run the suite to capture its actual output here.";
}

async function refresh() {
  try {
    const response = await apiGet("/api/state");
    renderState(response.state);
    renderTests(response.tests);
  } catch (error) {
    $("#side-status").textContent = "Web server unavailable";
  }
}

async function perform(action, values = {}) {
  try {
    const result = await apiPost(action, values);
    showToast(result.message || "Done");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function refreshRegisters() {
  const button = $("#refresh-registers");
  const message = $("#register-message");
  button.disabled = true;
  button.textContent = "Reading…";
  message.classList.remove("error");
  message.textContent = "Pausing the core briefly and reading actual CPU/peripheral values…";
  try {
    const result = await apiGet("/api/registers");
    if (!result.ok) throw new Error(result.message);
    registerRows = result.peripherals;
    $("#core-registers").innerHTML = result.core.map((register) => `<div class="core-reg"><span>${escapeHtml(register.name)}</span><code>${register.value}</code></div>`).join("");
    $("#peripheral-registers").innerHTML = result.peripherals.map((register) => {
      let detail = "Memory-mapped 32-bit register";
      if (register.name === "GPIOD ODR") detail = `PD12 LED output is ${(register.raw & (1 << 12)) ? "HIGH" : "LOW"}`;
      if (register.name === "USART2 BRR") detail = "Baud divider configured by UART driver";
      if (register.name === "TIM2 PSC") detail = "Timer prescaler";
      if (register.name.startsWith("NVIC")) detail = "Enabled external interrupt bit mask";
      return `<tr><td>${escapeHtml(register.name)}</td><td><code>${register.address}</code></td><td><code>${register.value}</code></td><td>${detail}</td></tr>`;
    }).join("");
    $("#gpio-bits").innerHTML = result.gpiod_odr_bits.map((bit) => `<div class="bit-cell ${bit.value ? "high" : ""} ${bit.bit === 12 ? "led-bit" : ""}"><small>${bit.bit}</small><b>${bit.value}</b></div>`).join("");
    message.textContent = `Read ${result.core.length} core registers and ${result.peripherals.length} peripheral registers from Renode at ${new Date().toLocaleTimeString()}.`;
    showToast("Live register snapshot refreshed.");
  } catch (error) {
    message.classList.add("error");
    message.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "↻ Read registers";
  }
}

function exportLogs() {
  if (!latestState) return showToast("Start the simulation to collect a log.", true);
  const content = [
    "Virtual ARM Cortex-M4 local demo log",
    `Exported: ${new Date().toISOString()}`,
    "",
    "UART output:",
    ...(latestState.uart_log || []).map((entry) => `[${entry.time}] ${entry.line}`),
    "",
    "Observed events:",
    ...(latestState.events || []).map((entry) => `[${entry.time}] ${entry.level.toUpperCase()} ${entry.message}`),
    "",
    "Robot Framework run:",
    latestTests?.output || "No website test run recorded.",
  ].join("\n");
  const url = URL.createObjectURL(new Blob([content], { type: "text/plain" }));
  const anchor = document.createElement("a"); anchor.href = url; anchor.download = "cortex-m4-demo-log.txt"; anchor.click(); URL.revokeObjectURL(url);
}

$$('.nav-tab').forEach((button) => button.addEventListener("click", () => setView(button.dataset.view)));
$$('[data-action]').forEach((button) => button.addEventListener("click", () => perform(button.dataset.action)));
$("#adc-range").addEventListener("input", (event) => { $("#voltage-label").textContent = `${Number(event.target.value).toFixed(2)} V`; });
$("#apply-voltage").addEventListener("click", () => perform("set_adc", { voltage: Number($("#adc-range").value) }));
$("#uart-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#uart-input");
  if (!input.value) return;
  await perform("uart", { message: input.value });
  input.value = "";
});
$("#export-logs").addEventListener("click", exportLogs);
$("#refresh-registers").addEventListener("click", refreshRegisters);
$("#run-tests").addEventListener("click", () => perform("run_tests"));
$("#pin-grid").addEventListener("click", (event) => {
  const button = event.target.closest(".pin-item");
  if (!button) return;
  $$(".pin-item").forEach((pin) => pin.classList.toggle("selected", pin === button));
  const pin = button.dataset.pin;
  const descriptions = {
    PD12: `GPIO output driving the green Discovery LED; current state: ${latestState?.led || "unknown"}.`,
    PA2: "USART2 transmit, configured for alternate function 7 at 115200 baud.",
    PA3: `USART2 receive, configured for alternate function 7; received ${latestState?.rx_count || 0} acknowledgement(s).`,
    PB6: "I2C1 clock line, alternate function 4; connects to the virtual BMP180.",
    PB7: "I2C1 data line, alternate function 4; connects to the virtual BMP180.",
    PA4: "SPI1 chip select controlled by the bare-metal driver.",
    PA5: "SPI1 clock output, alternate function 5.",
    PA6: "SPI1 MISO input, alternate function 5.",
    PA7: "SPI1 MOSI output, alternate function 5.",
    PA0: "Not configured by the current firmware; pressing this visual pin will not generate an interrupt.",
  };
  $("#pin-detail").textContent = `${pin}: ${descriptions[pin] || "No pin details available."}`;
});

const initial = location.hash.slice(1);
if (pages[initial]) setView(initial);
refresh();
setInterval(refresh, 900);
window.addEventListener("resize", () => latestState && drawCharts(latestState.history || []));
