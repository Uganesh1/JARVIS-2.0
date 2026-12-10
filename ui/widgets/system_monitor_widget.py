"""SYSTEM STATUS panel: CPU, RAM, Disk and Network gauges fed by real psutil readings."""
from __future__ import annotations

import psutil
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from services.system_monitor import format_rate
from ui.widgets.circular_gauge import CircularGauge
from ui.widgets.hud import HudPanel


def _caption() -> QLabel:
    label = QLabel("--")
    label.setAlignment(Qt.AlignCenter)
    label.setProperty("role", "caption")
    label.setMinimumWidth(10)
    return label


class SystemMonitorWidget(HudPanel):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, "SYSTEM STATUS", icon="icons/cpu.png", glyph="stats",
                         frame_asset="panels/left_panel.png", parent=parent)
        self.cpu = CircularGauge(ctx, "CPU", "icons/cpu.png", "accent")
        self.ram = CircularGauge(ctx, "RAM", "icons/ram.png", "purple")
        self.disk = CircularGauge(ctx, "DISK", "icons/storage.png", "green")
        self.net = CircularGauge(ctx, "NET", "icons/network.png", "amber", thresholds=None)

        row = QHBoxLayout()
        row.setSpacing(4)
        self._captions: list[QLabel] = []
        for gauge in (self.cpu, self.ram, self.disk, self.net):
            column = QVBoxLayout()
            column.setSpacing(2)
            column.addWidget(gauge, 1)
            caption = _caption()
            self._captions.append(caption)
            column.addWidget(caption)
            row.addLayout(column, 1)
        self.body.addLayout(row, 1)

        self.rates = QLabel("▲ --   ▼ --")
        self.rates.setAlignment(Qt.AlignCenter)
        self.rates.setProperty("role", "caption")
        self.body.addWidget(self.rates)

        self._cores = psutil.cpu_count(logical=True) or 0
        ctx.monitor.updated.connect(self.on_update)
        if ctx.monitor.latest:
            self.on_update(ctx.monitor.latest)

    def on_update(self, d: dict) -> None:
        self.cpu.set_value(d["cpu"] / 100, f"{d['cpu']:.0f}%")
        self.ram.set_value(d["ram"] / 100, f"{d['ram']:.0f}%")
        self.disk.set_value(d["disk"] / 100, f"{d['disk']:.0f}%")
        down_v, down_u = format_rate(d["down"])
        up_v, up_u = format_rate(d["up"])
        self.net.set_value(d["net_frac"], down_v, down_u)
        gib = 2 ** 30
        self._captions[0].setText(f"{self._cores} threads")
        self._captions[1].setText(f"{d['ram_used'] / gib:.1f}/{d['ram_total'] / gib:.1f} GB")
        self._captions[2].setText(f"{d['disk_path'][:2]} {d['disk_used'] / gib:.0f}/{d['disk_total'] / gib:.0f} GB")
        self._captions[3].setText("download")
        self.rates.setText(f"▲ {up_v} {up_u}     ▼ {down_v} {down_u}")
