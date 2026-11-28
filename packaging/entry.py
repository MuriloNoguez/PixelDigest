"""Entrada do executável, sem imports relativos ao script do PyInstaller."""
import sys

# Executáveis GUI do Windows podem não ter stdout/stderr; logs vão para arquivo.
if sys.stdout is None or sys.stderr is None:
    import os
    if sys.stdout is None:
        sys.stdout = open(os.devnull, 'w', encoding='utf-8')
    if sys.stderr is None:
        sys.stderr = open(os.devnull, 'w', encoding='utf-8')

if sys.platform == 'win32':
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('PixelDigest.App')

from pixeldigest.__main__ import main

if __name__ == '__main__':
    main()
