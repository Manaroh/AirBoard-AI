"""Reconnaissance de gestes - selection stable de couleur."""
from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple

from modules.hand_tracker import Landmark

TIP_IDS = [4, 8, 12, 16, 20]
PIP_IDS = [2, 6, 10, 14, 18]
MCP_IDS = [2, 5, 9, 13, 17]
FINGER_NAMES = ["thumb", "index", "middle", "ring", "pinky"]


def lm_xy(landmarks: List[Landmark], idx: int) -> Tuple[int, int]:
    lm = landmarks[idx]
    return lm.x, lm.y


def distance(landmarks: List[Landmark], a: int, b: int) -> float:
    ax, ay = lm_xy(landmarks, a)
    bx, by = lm_xy(landmarks, b)
    return math.hypot(ax - bx, ay - by)


def dist_xy(a: Tuple[int,int], b: Tuple[int,int]) -> float:
    return math.hypot(a[0]-b[0], a[1]-b[1])


def palm_center(landmarks: List[Landmark]) -> Tuple[int, int]:
    ids = [0, 5, 9, 13, 17]
    xs = [landmarks[i].x for i in ids]
    ys = [landmarks[i].y for i in ids]
    return int(sum(xs) / len(xs)), int(sum(ys) / len(ys))


def fingers_up(landmarks: List[Landmark], handedness: str = "Right") -> Dict[str, bool]:
    states: Dict[str, bool] = {}
    thumb_tip = landmarks[4]
    thumb_ip  = landmarks[3]
    thumb_mcp = landmarks[2]
    states["thumb"] = bool(abs(thumb_tip.x - thumb_mcp.x) > 25 or thumb_tip.y < thumb_ip.y - 8)
    for name, tip_id, pip_id in zip(FINGER_NAMES[1:], TIP_IDS[1:], PIP_IDS[1:]):
        states[name] = landmarks[tip_id].y < landmarks[pip_id].y - 5
    return states


def count_up(fingers: Dict[str, bool]) -> int:
    return sum(bool(v) for v in fingers.values())


def is_drawing_gesture(fingers: Dict[str, bool]) -> bool:
    """Index seul leve = dessin."""
    return (
        fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_open_hand(fingers: Dict[str, bool]) -> bool:
    """Main completement ouverte = gomme (5 doigts leves, pouce compris)."""
    return (
        fingers.get("thumb", False)
        and fingers.get("index", False)
        and fingers.get("middle", False)
        and fingers.get("ring", False)
        and fingers.get("pinky", False)
    )


def is_four_fingers(fingers: Dict[str, bool]) -> bool:
    """4 doigts leves SANS pouce = vert. Geste naturel et facile."""
    return (
        fingers.get("index", False)
        and fingers.get("middle", False)
        and fingers.get("ring", False)
        and fingers.get("pinky", False)
        and not fingers.get("thumb", False)
    )


def is_fist(fingers: Dict[str, bool]) -> bool:
    """Poing ferme = noir."""
    return (
        not fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_two_fingers(fingers: Dict[str, bool]) -> bool:
    """Index + majeur = bleu (V)."""
    return (
        fingers.get("index", False)
        and fingers.get("middle", False)
        and not fingers.get("ring", False)
        and not fingers.get("pinky", False)
    )


def is_three_fingers(fingers: Dict[str, bool]) -> bool:
    """Garde pour compatibilite - non utilise."""
    return False


def is_ok_sign(landmarks: List[Landmark]) -> bool:
    """
    Signe OK = rouge.
    Detection directe sur les landmarks sans passer par fingers_up
    car quand le pouce touche l index, fingers_up dit index=True ce qui
    fausse tout. On mesure juste la distance pouce-index vs taille main.
    Les autres doigts (majeur, annulaire, auriculaire) doivent etre leves :
    leur tip doit etre au-dessus de leur pip.
    """
    # Distance pouce (4) - index (8)
    d_pinch = distance(landmarks, 4, 8)
    # Taille reference = distance paume-base-majeur (0 -> 9)
    hand_size = distance(landmarks, 0, 9)
    ratio = d_pinch / max(hand_size, 1)

    # Pouce et index proches (cercle OK)
    if ratio > 0.40:
        return False

    # Majeur, annulaire, auriculaire doivent etre leves
    for tip_id, pip_id in [(12, 10), (16, 14), (20, 18)]:
        if not (landmarks[tip_id].y < landmarks[pip_id].y - 5):
            return False

    return True


def is_phone_sign(fingers: Dict[str, bool]) -> bool:
    """Pouce + auriculaire = jaune."""
    return (
        fingers.get("thumb", False)
        and fingers.get("pinky", False)
        and not fingers.get("index", False)
        and not fingers.get("middle", False)
        and not fingers.get("ring", False)
    )


# -----------------------------------------------------------------------
class StableGestureSelector:
    REQUIRED_FRAMES = 10   # frames consecutifs pour confirmer
    NEUTRAL_FRAMES  = 5    # frames neutres pour reset

    def __init__(self):
        self._candidate: Optional[str] = None
        self._count: int = 0
        self._neutral: int = 0
        # Pas de verrou : permet de re-selectionner la meme couleur
        self._last_fired: Optional[str] = None
        self._fired_count: int = 0

    def update(self, fingers: Dict[str, bool], landmarks: List[Landmark]) -> Optional[str]:
        """Retourne une commande couleur quand le geste est stabilise."""

        # Main ouverte = reset (gomme, pas de couleur)
        if is_open_hand(fingers):
            self._reset_candidate()
            return None

        # Detection dans l ordre de priorite
        gesture = None
        if is_ok_sign(landmarks):
            gesture = "color:rouge"
        elif is_phone_sign(fingers):
            gesture = "color:jaune"
        elif is_fist(fingers):
            gesture = "color:noir"
        elif is_two_fingers(fingers):
            gesture = "color:bleu"

        if gesture is None:
            self._neutral += 1
            if self._neutral >= self.NEUTRAL_FRAMES:
                self._reset_candidate()
            return None

        self._neutral = 0

        if gesture == self._candidate:
            self._count += 1
        else:
            self._candidate = gesture
            self._count = 1
            self._fired_count = 0

        # Declenche apres REQUIRED_FRAMES, puis toutes les 15 frames si tenu
        if self._count >= self.REQUIRED_FRAMES:
            frames_since = self._count - self.REQUIRED_FRAMES
            if frames_since == 0 or (frames_since > 0 and frames_since % 20 == 0):
                return gesture

        return None

    @property
    def progress(self) -> int:
        return min(self._count, self.REQUIRED_FRAMES)

    @property
    def candidate_name(self) -> str:
        if self._candidate:
            return self._candidate.split(":")[-1]
        return ""

    def _reset_candidate(self):
        self._candidate = None
        self._count = 0
        self._neutral = 0
        self._fired_count = 0


class Cooldown:
    def __init__(self, seconds: float):
        self.seconds = seconds
        self.last = 0.0

    def ready(self) -> bool:
        now = time.time()
        if now - self.last >= self.seconds:
            self.last = now
            return True
        return False