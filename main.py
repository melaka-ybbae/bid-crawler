#!/usr/bin/env python3
"""대학입찰 크롤러 - 엔트리포인트"""
import sys
import os

# 앱 디렉토리를 path에 추가 (PyInstaller 호환)
if getattr(sys, 'frozen', False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

import tkinter as tk
from gui import BidCrawlerApp
from config import ensure_data_dir


def main():
    ensure_data_dir()
    root = tk.Tk()
    app = BidCrawlerApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
