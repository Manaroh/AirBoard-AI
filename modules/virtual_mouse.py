"""Souris virtuelle avec PyAutoGUI."""
from __future__ import annotations

import time
from typing import Tuple

import numpy as np

try:
    import pyautogui
except Exception:
    pyautogui = None


class VirtualMouse:
    def __init__(self, cam_size: Tuple[int, int], margin: int = 70, smoothing: float = 0.70, click_cooldown: float = 0.35):
        self.enabled = pyautogui is not None
        self.cam_w, self.cam_h = cam_size
        self.margin = margin
        self.smoothing = smoothing
        self.click_cooldown = click_cooldown
        self.last_x = 0.0
        self.last_y = 0.0
        self.last_click = 0.0
        if self.enabled:
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0
            self.screen_w, self.screen_h = pyautogui.size()
        else:
            self.screen_w, self.screen_h = 0, 0

    def move(self, x: int, y: int):
        if not self.enabled:
            return
        mx = np.interp(x, (self.margin, self.cam_w - self.margin), (0, self.screen_w))
        my = np.interp(y, (self.margin, self.cam_h - self.margin), (0, self.screen_h))
        mx = max(0, min(self.screen_w - 1, mx))
        my = max(0, min(self.screen_h - 1, my))

        if self.last_x == 0 and self.last_y == 0:
            self.last_x, self.last_y = mx, my
        else:
            self.last_x = self.last_x + (mx - self.last_x) * self.smoothing
            self.last_y = self.last_y + (my - self.last_y) * self.smoothing

        pyautogui.moveTo(self.last_x, self.last_y, duration=0)

    def click(self):
        if not self.enabled:
            return
        now = time.time()
        if now - self.last_click > self.click_cooldown:
            pyautogui.click()
            self.last_click = now
