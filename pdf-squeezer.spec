# SPDX-License-Identifier: AGPL-3.0-only
"""PyInstaller configuration for the portable PDF Squeezer executable."""

from pathlib import Path


project_root = Path(SPECPATH)

a = Analysis(
    [str(project_root / "pdf_squeezer.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "LICENSE"), "."),
        (str(project_root / "THIRD_PARTY_NOTICES.md"), "."),
    ],
    hiddenimports=["tkinterdnd2"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["numpy"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PDF Squeezer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "assets" / "pdf-squeezer.ico"),
)

# One-folder mode starts much faster than one-file mode because PyInstaller
# does not extract Python, PyMuPDF, Pillow, and Tkinter to a temporary
# directory on every launch. The release zip contains this whole folder.
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PDF Squeezer",
)
