"""OCR amélioré : preprocessing multi-étapes + vote entre plusieurs configs Tesseract."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np
import pytesseract


def configure_tesseract(tesseract_cmd):
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def preprocess_for_ocr(canvas_bgr) -> Tuple[np.ndarray, np.ndarray]:
    gray = cv2.cvtColor(canvas_bgr, cv2.COLOR_BGR2GRAY)
    ink_mask = (gray < 245).astype(np.uint8) * 255

    coords = cv2.findNonZero(ink_mask)
    if coords is None:
        return gray, np.full_like(gray, 255)

    x, y, w, h = cv2.boundingRect(coords)
    margin = 40
    x1 = max(x - margin, 0)
    y1 = max(y - margin, 0)
    x2 = min(x + w + margin, ink_mask.shape[1])
    y2 = min(y + h + margin, ink_mask.shape[0])
    cropped = ink_mask[y1:y2, x1:x2]

    # Agrandissement agressif pour aider Tesseract
    scale = max(4.0, 600 / max(cropped.shape[0], cropped.shape[1], 1))
    scale = min(scale, 6.0)
    enlarged = cv2.resize(cropped, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # Seuillage adaptatif
    _, thresh = cv2.threshold(enlarged, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # Fermeture morphologique pour reconnecter les traits coupés
    k_close = np.ones((3, 3), np.uint8)
    closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, k_close, iterations=2)

    # Légère dilatation pour épaissir les lettres fines
    k_dilate = np.ones((2, 2), np.uint8)
    dilated = cv2.dilate(closed, k_dilate, iterations=1)

    # Inverser : Tesseract veut texte NOIR sur fond BLANC
    binary = 255 - dilated
    binary = cv2.copyMakeBorder(binary, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    return gray, binary


def _score_text(text: str) -> int:
    """Score de qualité : favorise lettres et chiffres reconnus correctement."""
    if not text:
        return 0
    alpha = sum(ch.isalpha() for ch in text)
    digit = sum(ch.isdigit() for ch in text)
    # Pénaliser les textes très courts ou avec trop de symboles
    total = len(text)
    noise = total - alpha - digit - text.count(" ")
    return alpha * 2 + digit * 3 - noise * 4


def _clean_text(text: str) -> str:
    return " ".join(text.replace("\n", " ").split()).strip()


def recognize_text(canvas_bgr, output_dir: Path, lang: str = "eng", psm: int = 7) -> Tuple[str, Path, Path]:
    output_dir.mkdir(exist_ok=True, parents=True)
    gray, binary = preprocess_for_ocr(canvas_bgr)

    # Plusieurs configurations Tesseract : on vote pour le meilleur résultat
    configs = [
        f"--oem 3 --psm 7",            # une ligne
        f"--oem 3 --psm 6",            # bloc de texte
        f"--oem 3 --psm 8",            # un mot
        f"--oem 3 --psm 13",           # ligne brute
        f"--oem 3 --psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ",
    ]

    results = []
    for cfg in configs:
        try:
            raw = pytesseract.image_to_string(binary, lang=lang, config=cfg)
            text = _clean_text(raw)
            if text:
                results.append((_score_text(text), text))
        except Exception:
            pass

    text = ""
    if results:
        results.sort(key=lambda x: x[0], reverse=True)
        text = results[0][1]

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_path = output_dir / f"ocr_preprocessed_{stamp}.png"
    text_path  = output_dir / f"ocr_result_{stamp}.txt"
    cv2.imwrite(str(image_path), binary)
    text_path.write_text(text if text else "(Aucun texte reconnu)", encoding="utf-8")
    return text, image_path, text_path
