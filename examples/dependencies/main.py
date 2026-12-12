"""Run offline native checks on the phone and show the result in the sample app."""

import runpy
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow  # noqa: F401
from PySide6.QtQuickControls2 import QQuickStyle

app = QGuiApplication(sys.argv)
QQuickStyle.setStyle("Material")
engine = QQmlApplicationEngine()
base = Path(__file__).parent
try:
    runpy.run_path(str(base / "smoke.py"))
except Exception:  # noqa: BLE001 - display any import or test failure on the device
    traceback.print_exc()
    message = traceback.format_exc().splitlines()[-1]
else:
    message = "All native checks passed"
print(f"NativeCheck result {message}", flush=True)
engine.rootContext().setContextProperty("resultMessage", message)
engine.load(QUrl.fromLocalFile(str(base / "Main.qml")))
if not engine.rootObjects():
    raise SystemExit("QML window creation failed")
raise SystemExit(app.exec())
