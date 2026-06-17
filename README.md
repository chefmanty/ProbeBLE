# ProbeBLE

A PyQt5 desktop app for live monitoring of CQ60 Bluetooth Low Energy (BLE)
temperature probes. It scans for advertising probes, shows their readings in a
sortable table and detail view, plots them on real-time strip charts, and logs
each probe to its own CSV file.

## Features

- Live scan and display of nearby CQ60 probes (RSSI, battery, and food / ambient
  / tip / external temperatures)
- Two real-time strip charts for any graphable field
- Per-device CSV logging, started/stopped per probe from the right-click menu
- Hide/show and describe individual probes

## Requirements

- Windows with a Bluetooth adapter (the app scans via SimpleBLE / WinRT)
- Python 3
- Python packages: `simplepyble`, `PyQt5`, `pyqtgraph`, `bleak`, `pyserial`

## Setup

From this folder:

1. Install Python (one time) -- `ProbeBLE-Setup-1-InstallPython.cmd`
   (runs `winget install python3`).
2. Install the Python packages -- `ProbeBLE-Setup-2-InstallPackages.cmd`
   (runs `python ProbeBLE-Setup-2-InstallPackages.py`).

Or install the packages manually:

    pip install simplepyble PyQt5 pyqtgraph bleak pyserial

## Run

    ProbeBLE.cmd            (runs: python ProbeBLE.py)

Optionally restrict scanning to specific probe MAC addresses:

    python ProbeBLE.py ff:00:00:00:00:01 ff:00:00:00:00:02

With no arguments, all detected CQ60 probes are shown.

## Logging

Right-click a probe row and choose **Start Logging** / **Stop Logging**. Each
logging session writes a separate CSV under `logs/`:

    logs/ProbeBLE_YYYYMMDD_HHMMSS_ffffff_<mac>[_<name>].csv

Rows are flushed as they arrive, and each Start creates a new file. The `logs/`
folder is not tracked in git.

## Project layout

| Path | Purpose |
| --- | --- |
| `ProbeBLE.py` | Main application and BLE scan loop |
| `DataTableWidget.py`, `DataDetailsTableWidget.py` | Device table and detail views |
| `StripChartWidget.py` | Real-time charts |
| `DataManager.py`, `DataTypes.py` | Time-series storage and value formatting |
| `cq60scripts/cq60_ble.py` | CQ60 advertisement decoding (used by the app) |
| `cq60scripts/cqpy/cqlog.py` | Logging helper (used by the app) |
| `cq60scripts/` (other) | Production, test, and firmware tooling for CQ60 probes |

Generated data (`logs/`) and Python caches (`__pycache__/`) are excluded from
the repository.