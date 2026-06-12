"""Interface AirBoard : barre d'outils propre, overlay volume, sans texte surchargé."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

BGRColor = Tuple[int, int, int]
Point    = Tuple[int, int]


@dataclass
class Button:
    name:     str
    label:    str
    rect:     Tuple[int, int, int, int]  # x1 y1 x2 y2
    shortcut: str = ""
    color:    Optional[BGRColor] = None


# Couleurs de l'UI
_TOOLBAR_BG   = (30,  34,  40)
_TOOLBAR_LINE = (60,  65,  72)
_BTN_NORMAL   = (52,  58,  68)
_BTN_ACTIVE   = (0,  120, 220)
_BTN_HOVER    = (70,  80,  95)
_TEXT_LIGHT   = (230, 235, 245)
_TEXT_DIM     = (140, 148, 162)
_ACCENT       = (0,  160, 255)

COLOR_MAP: Dict[str, BGRColor] = {
    "rouge": (0,   0, 255),
    "bleu":  (255, 0,   0),
    "vert":  (0,  200,  60),
    "noir":  (20,  20,  20),
    "jaune": (0,  220, 220),
}


class UIManager:
    def __init__(self, width: int, toolbar_height: int, split_x: int):
        self.width          = int(width)
        self.toolbar_height = int(toolbar_height)
        self.split_x        = int(split_x)
        self.colors         = COLOR_MAP.copy()
        self.buttons: List[Button] = []
        self._build_buttons()

    # ------------------------------------------------------------------
    def _build_buttons(self) -> None:
        th = self.toolbar_height
        pad_y  = 10
        btn_h  = th - pad_y * 2
        gap    = 6
        x      = 10

        # Outils principaux
        tools = [
            ("draw",         "Dessin",  "d"),
            ("eraser",       "Gomme",   "e"),
            ("mouse",        "Souris",  "m"),
            ("volume",       "Volume",  "v"),
            ("import_image", "Image",   "i"),
            ("delete_object","Suppr",   "x"),
            ("ocr",          "OCR",     "o"),
            ("clear",        "Clear",   "c"),
            ("save",         "Save",    "s"),
        ]
        widths_tools = [80, 76, 76, 78, 72, 66, 58, 64, 60]

        for (name, label, sc), w in zip(tools, widths_tools):
            self.buttons.append(Button(name, label, (x, pad_y, x + w, pad_y + btn_h), sc))
            x += w + gap

        # Séparateur visuel : petit espace
        x += 10

        # Pastilles couleur
        color_items = [
            ("rouge", "1",  "1"),
            ("bleu",  "2",  "2"),
            ("noir",  "4",  "4"),
            ("jaune", "5",  "5"),
        ]
        cw = 44
        for cname, label, sc in color_items:
            self.buttons.append(
                Button(f"color:{cname}", label,
                       (x, pad_y, x + cw, pad_y + btn_h), sc, COLOR_MAP[cname])
            )
            x += cw + gap

    # ------------------------------------------------------------------
    def hit_test(self, point: Point) -> Optional[str]:
        x, y = point
        for b in self.buttons:
            x1, y1, x2, y2 = b.rect
            if x1 <= x <= x2 and y1 <= y <= y2:
                return b.name
        return None

    def index_of(self, name: str) -> int:
        for i, b in enumerate(self.buttons):
            if b.name == name:
                return i
        return -1

    def color_from_button(self, button_name: str) -> Optional[BGRColor]:
        if not button_name.startswith("color:"):
            return None
        return self.colors.get(button_name.split(":", 1)[1])

    # ------------------------------------------------------------------
    def draw_toolbar(self, frame, mode: str, active_color: BGRColor,
                     thickness: int, selected_index: Optional[int] = None) -> None:
        h = self.toolbar_height
        # Fond foncé
        cv2.rectangle(frame, (0, 0), (self.width, h), _TOOLBAR_BG, -1)
        cv2.line(frame, (0, h - 1), (self.width, h - 1), _TOOLBAR_LINE, 1)

        for i, b in enumerate(self.buttons):
            x1, y1, x2, y2 = b.rect
            is_selected = selected_index is not None and i == selected_index

            if b.color is not None:
                # Pastille couleur
                radius = min((x2 - x1), (y2 - y1)) // 2 - 2
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                cv2.circle(frame, (cx, cy), radius, b.color, -1, cv2.LINE_AA)
                # Anneau si couleur active
                if b.color == active_color:
                    cv2.circle(frame, (cx, cy), radius + 3, (255, 255, 255), 2, cv2.LINE_AA)
                if is_selected:
                    cv2.circle(frame, (cx, cy), radius + 5, _ACCENT, 2, cv2.LINE_AA)
                # Numéro
                cv2.putText(frame, b.label, (cx - 5, cy + 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
            else:
                is_active_mode = b.name == mode or (b.name == "eraser" and mode == "draw_eraser")
                bg = _BTN_ACTIVE if is_active_mode else _BTN_NORMAL
                cv2.rectangle(frame, (x1, y1), (x2, y2), bg, -1, cv2.LINE_AA)
                if is_selected:
                    cv2.rectangle(frame, (x1, y1), (x2, y2), _ACCENT, 2)
                # Label
                text_col = (255, 255, 255) if is_active_mode else _TEXT_LIGHT
                cv2.putText(frame, b.label, (x1 + 6, y1 + 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.46, text_col, 1, cv2.LINE_AA)
                # Raccourci
                cv2.putText(frame, f"[{b.shortcut}]", (x1 + 6, y2 - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.36, _TEXT_DIM, 1, cv2.LINE_AA)

        # Info mode + epaisseur (droite)
        info = f"Mode: {mode}  |  Trait: {thickness}px  |  < > nav  |  Entree: appliquer"
        cv2.putText(frame, info, (self.width - 490, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.44, _TEXT_DIM, 1, cv2.LINE_AA)

    # ------------------------------------------------------------------
    def draw_hud(self, frame, mode: str, active_color: BGRColor,
                 gesture_name: str = "", msg: str = "",
                 gesture_progress: int = 0, gesture_required: int = 5) -> None:
        """HUD bas de caméra : mode, couleur, geste, message OCR bien visible."""
        fh, fw = frame.shape[:2]
        bar_h = 62
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, fh - bar_h), (fw, fh), (15, 17, 22), -1)
        cv2.addWeighted(overlay, 0.80, frame, 0.20, 0, frame)
        cv2.line(frame, (0, fh - bar_h), (fw, fh - bar_h), (55, 62, 72), 1)

        # --- Ligne 1 : mode + couleur + geste ---
        y1 = fh - bar_h + 22
        cv2.circle(frame, (18, y1 - 5), 13, active_color, -1, cv2.LINE_AA)
        cv2.circle(frame, (18, y1 - 5), 13, (200, 200, 200), 1, cv2.LINE_AA)

        mode_text = mode.upper().replace("DRAW_ERASER", "GOMME").replace("DRAW", "DESSIN")
        cv2.putText(frame, mode_text, (38, y1),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.60, (230, 235, 245), 1, cv2.LINE_AA)

        # Geste détecté + barre de progression
        if gesture_name:
            gx = fw // 2 - 80
            cv2.putText(frame, f"Geste: {gesture_name}", (gx, y1),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (120, 230, 120), 1, cv2.LINE_AA)
            # Mini barre de progression
            bar_w = 100
            filled = int(bar_w * min(gesture_progress, gesture_required) / gesture_required)
            cv2.rectangle(frame, (gx, y1 + 5), (gx + bar_w, y1 + 12), (50, 60, 50), -1)
            cv2.rectangle(frame, (gx, y1 + 5), (gx + filled, y1 + 12), (80, 220, 80), -1)

        # --- Ligne 2 : message (OCR ou info) bien visible ---
        y2 = fh - 10
        if msg:
            # Fond de texte pour lisibilité
            is_ocr = msg.startswith("OCR:")
            txt_color = (80, 255, 180) if is_ocr else (190, 198, 215)
            font_scale = 0.58 if is_ocr else 0.46
            thickness  = 2    if is_ocr else 1
            short = msg[:90]
            cv2.putText(frame, short, (12, y2),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale, txt_color, thickness, cv2.LINE_AA)

    # ------------------------------------------------------------------
    def draw_volume_bar(self, frame, percent: int, hw_available: bool) -> None:
        """Barre de volume animée sur le côté droit de la caméra."""
        fh, fw = frame.shape[:2]
        bar_w  = 28
        bar_h  = int(fh * 0.55)
        x1     = fw - bar_w - 14
        y_bot  = fh - 55
        y_top  = y_bot - bar_h

        # Fond
        cv2.rectangle(frame, (x1, y_top), (x1 + bar_w, y_bot), (35, 38, 45), -1, cv2.LINE_AA)

        # Remplissage
        fill_h = int(bar_h * percent / 100)
        if fill_h > 0:
            fill_color = (0, 200, 100) if percent < 70 else (0, 140, 255) if percent < 90 else (0, 80, 255)
            cv2.rectangle(frame,
                          (x1 + 3, y_bot - fill_h),
                          (x1 + bar_w - 3, y_bot),
                          fill_color, -1, cv2.LINE_AA)

        # Contour
        cv2.rectangle(frame, (x1, y_top), (x1 + bar_w, y_bot), (90, 98, 112), 1, cv2.LINE_AA)

        # Texte %
        cv2.putText(frame, f"{percent}%", (x1 - 4, y_top - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, (200, 210, 225), 1, cv2.LINE_AA)
        label = "VOL" if hw_available else "VOL(off)"
        cv2.putText(frame, label, (x1 - 2, y_bot + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (140, 150, 165), 1, cv2.LINE_AA)

    # ------------------------------------------------------------------
    def draw_color_confirm(self, frame, color_name: str, color_bgr: BGRColor) -> None:
        """Flash de confirmation quand une couleur est sélectionnée par geste."""
        fh, fw = frame.shape[:2]
        overlay = frame.copy()
        cv2.rectangle(overlay, (fw // 2 - 130, fh // 2 - 32), (fw // 2 + 130, fh // 2 + 32),
                      color_bgr, -1)
        cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)
        cv2.putText(frame, f">> {color_name.upper()}",
                    (fw // 2 - 80, fh // 2 + 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)