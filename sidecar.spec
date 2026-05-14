# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec — builds the Python OCR sidecar exe."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None
root = Path(SPECPATH)

onnxrt_data = collect_data_files('onnxruntime')

hidden = (
    collect_submodules('onnxruntime')
    + ['docx', 'cv2', 'numpy', 'PIL']
)

a = Analysis(
    [str(root / 'backend' / 'sidecar.py')],
    pathex=[str(root)],
    binaries=[],
    datas=onnxrt_data,
    hiddenimports=hidden,
    hookspath=[],
    excludes=[
        'matplotlib', 'tkinter', 'IPython', 'notebook', 'pytest',
        'torch', 'easyocr', 'vietocr',
        'fastapi', 'uvicorn', 'starlette', 'pywebview',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='sidecar',
    debug=False,
    strip=False,
    upx=True,
    console=True,
    target_arch=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name='sidecar',
)
