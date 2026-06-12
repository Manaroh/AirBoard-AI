"""Canevas AirBoard : dessin, gomme, import auto d'objet, déplacement, zoom et sauvegarde.

Cette version travaille sur une zone de travail à gauche de l'écran.
Une photo importée est automatiquement transformée en objet mobile par segmentation GrabCut.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np

BGRColor = Tuple[int, int, int]
Point = Tuple[int, int]


class DrawingCanvas:
    def __init__(self, width: int, height: int, background: BGRColor = (248, 248, 248)):
        self.width = int(width)
        self.height = int(height)
        self.background = background
        self.canvas = np.full((self.height, self.width, 3), background, dtype=np.uint8)
        self.prev_point: Optional[Point] = None

        # Objet extrait automatiquement depuis une image importée.
        # Format RGBA : canaux BGR + alpha.
        self.object_rgba: Optional[np.ndarray] = None
        self.object_name: Optional[str] = None
        self.object_x = 0
        self.object_y = 0
        self.object_w = 0
        self.object_h = 0

    # ------------------------------------------------------------------
    # Dessin / gomme
    # ------------------------------------------------------------------
    def clear(self) -> None:
        """Efface uniquement le dessin, pas l'objet importé."""
        self.canvas[:] = self.background
        self.prev_point = None

    def clear_all(self) -> None:
        """Efface dessin + objet."""
        self.clear()
        self.delete_object()

    def reset_point(self) -> None:
        self.prev_point = None

    def draw_to(
        self,
        point: Point,
        color: BGRColor,
        thickness: int,
        min_distance: int = 1,
        max_jump: int = 170,
    ) -> None:
        """Dessine une ligne fluide sans grosses coupures ni grands traits parasites."""
        point = self._clamp_point(point)
        thickness = max(1, int(thickness))

        if self.prev_point is None:
            self.prev_point = point
            cv2.circle(self.canvas, point, max(1, thickness // 2), color, -1, cv2.LINE_AA)
            return

        dist = float(np.linalg.norm(np.array(point) - np.array(self.prev_point)))
        if dist > max_jump:
            # La main a probablement été perdue puis retrouvée ailleurs.
            self.prev_point = point
            return

        if dist >= min_distance:
            cv2.line(self.canvas, self.prev_point, point, color, thickness, cv2.LINE_AA)
            self.prev_point = point

    def erase_at(self, point: Point, radius: int) -> None:
        point = self._clamp_point(point)
        cv2.circle(self.canvas, point, int(radius), self.background, -1, cv2.LINE_AA)
        self.prev_point = None

    # ------------------------------------------------------------------
    # Import automatique d'objet depuis une photo
    # ------------------------------------------------------------------
    def import_object_from_image(self, path: str | Path) -> bool:
        """Importe une image, découpe automatiquement l'objet principal, puis le place au centre.

        L'algorithme utilise GrabCut avec un rectangle central. Si la segmentation échoue,
        il garde l'image entière comme objet pour ne jamais bloquer la démonstration.
        """
        path = Path(path)
        if not path.exists():
            return False

        data = np.fromfile(str(path), dtype=np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if img is None:
            return False

        rgba = self._extract_foreground_rgba(img)
        if rgba is None:
            # Sécurité : utiliser l'image entière comme objet opaque.
            alpha = np.full(img.shape[:2], 255, dtype=np.uint8)
            rgba = np.dstack([img, alpha])

        # Recadrer autour de l'alpha pour obtenir un vrai objet compact.
        rgba = self._crop_rgba_to_alpha(rgba)
        if rgba is None:
            return False

        self.object_rgba = rgba
        self.object_name = path.name
        self._fit_object_to_workspace()
        return True

    def _extract_foreground_rgba(self, img_bgr: np.ndarray) -> Optional[np.ndarray]:
        h, w = img_bgr.shape[:2]
        if h < 10 or w < 10:
            return None

        # Pour que GrabCut soit rapide, on segmente sur une version limitée.
        max_side = 900
        scale = min(1.0, max_side / max(h, w))
        if scale < 1.0:
            small = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        else:
            small = img_bgr.copy()
        sh, sw = small.shape[:2]

        # Rectangle central : on suppose que l'objet principal est plutôt au centre.
        margin_x = max(4, int(sw * 0.04))
        margin_y = max(4, int(sh * 0.04))
        rect = (margin_x, margin_y, sw - 2 * margin_x, sh - 2 * margin_y)

        mask = np.zeros((sh, sw), np.uint8)
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)

        try:
            cv2.grabCut(small, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
            mask2 = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype("uint8")
        except Exception:
            mask2 = self._fallback_mask(small)

        # Si GrabCut donne un résultat inutilisable, fallback couleur/fond.
        ratio = float(np.count_nonzero(mask2)) / float(mask2.size)
        if ratio < 0.02 or ratio > 0.96:
            mask2 = self._fallback_mask(small)

        mask2 = self._clean_mask(mask2)
        mask2 = self._largest_component(mask2)

        if scale < 1.0:
            mask_full = cv2.resize(mask2, (w, h), interpolation=cv2.INTER_NEAREST)
        else:
            mask_full = mask2

        mask_full = self._clean_mask(mask_full)
        if np.count_nonzero(mask_full) < 30:
            return None

        # Bord légèrement adouci pour un objet moins pixelisé.
        alpha = cv2.GaussianBlur(mask_full, (5, 5), 0)
        rgba = np.dstack([img_bgr, alpha])
        return rgba

    def _fallback_mask(self, img_bgr: np.ndarray) -> np.ndarray:
        """Masque alternatif basé sur la différence avec les coins + saturation."""
        h, w = img_bgr.shape[:2]
        corners = np.concatenate([
            img_bgr[: max(3, h // 12), : max(3, w // 12)].reshape(-1, 3),
            img_bgr[: max(3, h // 12), -max(3, w // 12):].reshape(-1, 3),
            img_bgr[-max(3, h // 12):, : max(3, w // 12)].reshape(-1, 3),
            img_bgr[-max(3, h // 12):, -max(3, w // 12):].reshape(-1, 3),
        ], axis=0).astype(np.float32)
        bg = np.median(corners, axis=0)
        dist = np.linalg.norm(img_bgr.astype(np.float32) - bg.reshape(1, 1, 3), axis=2)

        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        sat = hsv[:, :, 1]
        val = hsv[:, :, 2]
        mask = ((dist > 35) | ((sat > 55) & (val > 40))).astype(np.uint8) * 255

        # Éviter de prendre les bords de l'image comme objet.
        border = max(2, min(h, w) // 60)
        mask[:border, :] = 0
        mask[-border:, :] = 0
        mask[:, :border] = 0
        mask[:, -border:] = 0
        return mask

    def _clean_mask(self, mask: np.ndarray) -> np.ndarray:
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        return mask

    def _largest_component(self, mask: np.ndarray) -> np.ndarray:
        num, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
        if num <= 1:
            return mask
        # Ignorer le fond, garder le plus grand composant.
        areas = stats[1:, cv2.CC_STAT_AREA]
        idx = int(np.argmax(areas)) + 1
        out = np.zeros_like(mask)
        out[labels == idx] = 255
        return out

    def _crop_rgba_to_alpha(self, rgba: np.ndarray) -> Optional[np.ndarray]:
        alpha = rgba[:, :, 3]
        coords = cv2.findNonZero((alpha > 20).astype(np.uint8))
        if coords is None:
            return None
        x, y, w, h = cv2.boundingRect(coords)
        margin = 8
        x1 = max(0, x - margin)
        y1 = max(0, y - margin)
        x2 = min(rgba.shape[1], x + w + margin)
        y2 = min(rgba.shape[0], y + h + margin)
        return rgba[y1:y2, x1:x2].copy()

    def _fit_object_to_workspace(self) -> None:
        if self.object_rgba is None:
            return
        ih, iw = self.object_rgba.shape[:2]
        max_w = int(self.width * 0.62)
        max_h = int(self.height * 0.62)
        scale = min(max_w / max(iw, 1), max_h / max(ih, 1), 1.0)
        self.object_w = max(45, int(iw * scale))
        self.object_h = max(45, int(ih * scale))
        self.object_x = (self.width - self.object_w) // 2
        self.object_y = (self.height - self.object_h) // 2
        self._clamp_object()

    def has_object(self) -> bool:
        return self.object_rgba is not None and self.object_w > 0 and self.object_h > 0

    def delete_object(self) -> None:
        self.object_rgba = None
        self.object_name = None
        self.object_x = self.object_y = self.object_w = self.object_h = 0

    def object_rect(self) -> Tuple[int, int, int, int]:
        return self.object_x, self.object_y, self.object_x + self.object_w, self.object_y + self.object_h

    def object_contains(self, point: Point) -> bool:
        if not self.has_object():
            return False
        x, y = point
        x1, y1, x2, y2 = self.object_rect()
        return x1 <= x <= x2 and y1 <= y <= y2

    def object_drag_offset(self, point: Point) -> Point:
        x, y = point
        return x - self.object_x, y - self.object_y

    def move_object_to_index(self, point: Point, offset: Point = (0, 0)) -> None:
        if not self.has_object():
            return
        x, y = point
        ox, oy = offset
        self.object_x = int(x - ox)
        self.object_y = int(y - oy)
        self._clamp_object()

    def resize_object(self, factor: float, center: Optional[Point] = None) -> None:
        if not self.has_object():
            return
        factor = float(max(0.70, min(1.35, factor)))
        old_w, old_h = self.object_w, self.object_h
        new_w = int(max(35, min(self.width - 10, old_w * factor)))
        new_h = int(max(35, min(self.height - 10, old_h * factor)))

        if center is None:
            center = (self.object_x + old_w // 2, self.object_y + old_h // 2)
        cx, cy = center
        rel_x = (cx - self.object_x) / max(old_w, 1)
        rel_y = (cy - self.object_y) / max(old_h, 1)
        self.object_w, self.object_h = new_w, new_h
        self.object_x = int(cx - rel_x * new_w)
        self.object_y = int(cy - rel_y * new_h)
        self._clamp_object()

    def _clamp_object(self) -> None:
        if not self.has_object():
            return
        self.object_x = max(0, min(self.width - self.object_w, int(self.object_x)))
        self.object_y = max(0, min(self.height - self.object_h, int(self.object_y)))

    # ------------------------------------------------------------------
    # Rendu et sauvegarde
    # ------------------------------------------------------------------
    def _draw_object_on(self, base: np.ndarray) -> None:
        if not self.has_object():
            return
        x1, y1, x2, y2 = self.object_rect()
        obj = cv2.resize(self.object_rgba, (self.object_w, self.object_h), interpolation=cv2.INTER_AREA)
        bgr = obj[:, :, :3]
        alpha = (obj[:, :, 3].astype(np.float32) / 255.0)[:, :, None]
        roi = base[y1:y2, x1:x2]
        roi[:] = (alpha * bgr + (1.0 - alpha) * roi).astype(np.uint8)

    def composed_canvas(self) -> np.ndarray:
        base = np.full((self.height, self.width, 3), self.background, dtype=np.uint8)
        self._draw_object_on(base)

        gray = cv2.cvtColor(self.canvas, cv2.COLOR_BGR2GRAY)
        mask = gray < 245
        base[mask] = self.canvas[mask]
        return base

    def render_workspace(self, active_object: bool = False, cursor: Optional[Point] = None) -> np.ndarray:
        img = self.composed_canvas()
        # Bordure objet + nom.
        if self.has_object():
            x1, y1, x2, y2 = self.object_rect()
            color = (0, 150, 255) if active_object else (50, 180, 80)
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            label = "OBJET MOBILE"
            cv2.putText(img, label, (x1 + 6, max(24, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.58, color, 2)
        else:
            cv2.putText(img, "Appuyez sur i pour importer une photo", (35, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (90, 90, 90), 2)
            cv2.putText(img, "L'objet sera decoupe automatiquement", (35, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (120, 120, 120), 2)

        if cursor is not None:
            cursor = self._clamp_point(cursor)
            cv2.circle(img, cursor, 10, (0, 120, 255), -1)
            cv2.circle(img, cursor, 18, (255, 255, 255), 2)
        return img

    def save(self, output_dir: Path) -> Path:
        output_dir.mkdir(exist_ok=True, parents=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = output_dir / f"airboard_resultat_{stamp}.png"
        cv2.imwrite(str(path), self.composed_canvas())
        return path

    # Compatibilité avec les anciennes versions de main.py.
    def overlay_on(self, frame_bgr, alpha: float = 0.85):
        gray = cv2.cvtColor(self.canvas, cv2.COLOR_BGR2GRAY)
        mask = gray < 245
        overlay = frame_bgr.copy()
        mixed = cv2.addWeighted(frame_bgr, 1 - alpha, self.canvas, alpha, 0)
        overlay[mask] = mixed[mask]
        return overlay

    def _clamp_point(self, point: Point) -> Point:
        x, y = point
        return int(max(0, min(self.width - 1, x))), int(max(0, min(self.height - 1, y)))
