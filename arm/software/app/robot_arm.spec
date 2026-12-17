# PyInstaller recipe for the desktop app. Build it with build_app.ps1.
from pathlib import Path
SW = Path(SPECPATH).parent; ARM = SW.parent
datas = [(str(ARM / "urdf/robot_arm.urdf"), "urdf"), (str(ARM / "urdf/meshes"), "urdf/meshes"), (str(ARM / "exports/mass_properties.json"), "exports"),
         (str(ARM / "analysis/sizing_results.json"), "analysis"), (str(ARM / "analysis/fea_results.json"), "analysis"), (str(SW / "app/robot_arm.ico"), "app")]
hidden = ["gui_demo", "armlib.hw.sim", "armlib.hw.emulator", "armlib.hw.can_backend", "can.interfaces.gs_usb", "can.interfaces.slcan", "can.interfaces.virtual", "vtkmodules.all"]
# CAD, analysis and document tools that the app does not use
skip = ["build123d", "OCP", "numba", "llvmlite", "skimage", "shapely", "trimesh", "manifold3d", "pyamg", "IPython", "jedi", "pytest", "tkinter", "lxml", "openpyxl", "rtree", "lib3mf", "wireviz", "pypdfium2",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtMultimedia", "PyQt5", "PyQt6", "PySide2"]
a = Analysis([str(SW / "gui.py")], pathex=[str(SW), str(ARM)], datas=datas, hiddenimports=hidden, excludes=skip, noarchive=False)
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="Robot Arm", icon=str(SW / "app/robot_arm.ico"), console=False, upx=False)
COLLECT(exe, a.binaries, a.datas, name="Robot Arm", upx=False)
