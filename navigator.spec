# PyInstaller build file: pyinstaller --noconfirm navigator.spec
#
# Windows (decision 0026): a folder build (onedir), not a single self-extracting .exe, with no UPX,
# a full version resource and an icon. A single-file build unpacks itself into %TEMP% at every start,
# and packed or anonymous executables are what antivirus heuristics flag most; a plain folder with
# a described .exe is not. The release workflow also builds PyInstaller's bootloader from source,
# so the .exe does not share its launcher with every other PyInstaller program.
import re
import sys
from pathlib import Path

VERSION = re.search(r'__version__ = "([^"]+)"', Path("navigator/__init__.py").read_text()).group(1)
NAME = "Decarbonisation Navigator"

datas = [("navigator/config", "navigator/config"), ("navigator/ui/fonts", "navigator/ui/fonts"), ("navigator/i18n/*.json", "navigator/i18n"), ("navigator/i18n/*.md", "navigator/i18n"),
         ("navigator/resources", "navigator/resources")]
excludes = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
            "pkg_resources", "setuptools"]          # not used; less in the package, fewer hooks

a = Analysis(["run.py"], pathex=["."], datas=datas, excludes=excludes)
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=NAME, console=False, upx=False,
              icon="navigator/resources/icon.png")
    coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)
    app = BUNDLE(coll, name=f"{NAME}.app", bundle_identifier="gr.katsampas.decarbonisation-navigator",
                 icon="navigator/resources/icon.png",
                 version=VERSION, info_plist={"NSHighResolutionCapable": True,
                                              "CFBundleShortVersionString": VERSION})
elif sys.platform == "win32":
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)
    nums = tuple(int(x) for x in (VERSION.split(".") + ["0", "0", "0"])[:4])
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums),
        kids=[StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Christos Katsampas"),
            StringStruct("FileDescription", "Decarbonisation Navigator - ship decarbonisation investment appraisal"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "DecarbonisationNavigator"),
            StringStruct("LegalCopyright", "(c) 2026 Christos Katsampas"),
            StringStruct("OriginalFilename", "DecarbonisationNavigator.exe"),
            StringStruct("ProductName", NAME),
            StringStruct("ProductVersion", VERSION)])]),
              VarFileInfo([VarStruct("Translation", [1033, 1200])])])
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DecarbonisationNavigator", console=False,
              upx=False, version=info, icon="navigator/resources/icon.ico")
    coll = COLLECT(exe, a.binaries, a.datas, name="DecarbonisationNavigator", upx=False)
else:                                   # Linux: a plain folder build (used to check this file)
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DecarbonisationNavigator", console=False, upx=False)
    coll = COLLECT(exe, a.binaries, a.datas, name="DecarbonisationNavigator", upx=False)
