"""Détection de la main avec MediaPipe.
Retourne les 21 landmarks de la main sous forme de coordonnées pixel.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import cv2
import mediapipe as mp


@dataclass
class Landmark:
    id: int
    x: int
    y: int
    z: float


@dataclass
class HandResult:
    landmarks: List[Landmark]
    handedness: str


class HandTracker:
    def __init__(self, max_hands: int = 1, detection_conf: float = 0.7, tracking_conf: float = 0.7):
        self.mp_hands = mp.solutions.hands
        self.mp_draw = mp.solutions.drawing_utils
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_hands,
            min_detection_confidence=detection_conf,
            min_tracking_confidence=tracking_conf,
        )
        self.results = None

    def process(self, frame_bgr) -> Optional[HandResult]:
        h, w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        frame_rgb.flags.writeable = False
        self.results = self.hands.process(frame_rgb)
        frame_rgb.flags.writeable = True

        if not self.results.multi_hand_landmarks:
            return None

        hand_lms = self.results.multi_hand_landmarks[0]
        handedness = "Unknown"
        if self.results.multi_handedness:
            handedness = self.results.multi_handedness[0].classification[0].label

        landmarks = [
            Landmark(i, int(lm.x * w), int(lm.y * h), float(lm.z))
            for i, lm in enumerate(hand_lms.landmark)
        ]
        return HandResult(landmarks=landmarks, handedness=handedness)

    def draw(self, frame_bgr) -> None:
        if not self.results or not self.results.multi_hand_landmarks:
            return
        for hand_lms in self.results.multi_hand_landmarks:
            self.mp_draw.draw_landmarks(frame_bgr, hand_lms, self.mp_hands.HAND_CONNECTIONS)

    def close(self) -> None:
        self.hands.close()
