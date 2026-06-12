"""AirBoard AI - Version améliorée.

Changements principaux :
- La caméra occupe tout l'écran quand on dessine ; on superpose le dessin directement.
- Quand une image est importée, un panneau latéral anime un sticker chat.
- Couleurs stables : geste doit tenir N frames avant d'être confirmé.
- Signe OK correctement détecté pour le rouge.
- Volume : barre visuelle sur la caméra (pycaw si dispo, sinon virtuel).
- Barre d'outils propre, sans texte mélangé.
"""
from __future__ import annotations

import argparse
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import Optional, Tuple

import cv2
import numpy as np

import config
from modules.canvas import DrawingCanvas
from modules.gestures import (
    StableGestureSelector,
    distance,
    fingers_up,
    is_drawing_gesture,
    is_open_hand,
    palm_center,
)
from modules.hand_tracker import HandTracker
from modules.ocr_engine import configure_tesseract, recognize_text
from modules.ui import UIManager, COLOR_MAP
from modules.virtual_mouse import VirtualMouse
from modules.volume_control import VolumeController
from modules.voice import VoiceController

Point = Tuple[int, int]

HAND_ERASER_RADIUS     = getattr(config, "HAND_ERASER_RADIUS",     90)
DRAW_SMOOTHING         = getattr(config, "DRAW_SMOOTHING",          0.55)
DRAW_MAX_JUMP          = getattr(config, "DRAW_MAX_JUMP",           170)
CLICK_DISTANCE         = getattr(config, "CLICK_DISTANCE",          65)


# ------------------------------------------------------------------
# Cat sticker : généré en mémoire (formes simples)
# ------------------------------------------------------------------
def _make_cat_sticker(size: int = 220) -> np.ndarray:
    """Dessine un petit chat vectoriel en OpenCV (pas de fichier externe requis)."""
    img = np.zeros((size, size, 4), dtype=np.uint8)
    cx, cy = size // 2, int(size * 0.55)
    r = int(size * 0.30)

    # Corps
    cv2.ellipse(img, (cx, cy), (r, int(r * 0.85)), 0, 0, 360, (255, 180, 40, 230), -1, cv2.LINE_AA)

    # Tête
    hr = int(size * 0.24)
    hx, hy = cx, int(size * 0.30)
    cv2.circle(img, (hx, hy), hr, (255, 200, 60, 240), -1, cv2.LINE_AA)

    # Oreilles
    ear_pts_l = np.array([[hx - hr + 4, hy - hr + 10],
                           [hx - hr - 16, hy - hr - 28],
                           [hx - hr + 26, hy - hr - 10]], np.int32)
    ear_pts_r = np.array([[hx + hr - 4, hy - hr + 10],
                           [hx + hr + 16, hy - hr - 28],
                           [hx + hr - 26, hy - hr - 10]], np.int32)
    cv2.fillPoly(img, [ear_pts_l], (255, 200, 60, 240))
    cv2.fillPoly(img, [ear_pts_r], (255, 200, 60, 240))
    # Intérieur oreilles
    inner_l = (ear_pts_l * 0.55 + np.array([[hx - hr + 10, hy - hr]]) * 0.45).astype(np.int32)
    inner_r = (ear_pts_r * 0.55 + np.array([[hx + hr - 10, hy - hr]]) * 0.45).astype(np.int32)
    cv2.fillPoly(img, [inner_l], (255, 140, 160, 200))
    cv2.fillPoly(img, [inner_r], (255, 140, 160, 200))

    # Yeux
    ey = hy - int(hr * 0.15)
    ex_l, ex_r = hx - int(hr * 0.38), hx + int(hr * 0.38)
    cv2.ellipse(img, (ex_l, ey), (int(hr * 0.28), int(hr * 0.22)), 0, 0, 360, (50, 40, 30, 255), -1, cv2.LINE_AA)
    cv2.ellipse(img, (ex_r, ey), (int(hr * 0.28), int(hr * 0.22)), 0, 0, 360, (50, 40, 30, 255), -1, cv2.LINE_AA)
    # Reflet
    cv2.circle(img, (ex_l - 4, ey - 4), 4, (255, 255, 255, 255), -1, cv2.LINE_AA)
    cv2.circle(img, (ex_r - 4, ey - 4), 4, (255, 255, 255, 255), -1, cv2.LINE_AA)

    # Nez
    nose = np.array([[hx, hy + 6], [hx - 5, hy + 12], [hx + 5, hy + 12]], np.int32)
    cv2.fillPoly(img, [nose], (220, 80, 100, 240))

    # Moustaches
    for sign in (-1, 1):
        for dy in (-4, 0, 4):
            x0 = hx + sign * 8
            x1 = hx + sign * int(hr * 0.85)
            yy = hy + 10 + dy
            cv2.line(img, (x0, yy), (x1, yy + dy // 2), (80, 60, 40, 200), 1, cv2.LINE_AA)

    # Queue
    tail_pts = np.array([[cx + r - 5, cy + int(r * 0.6)],
                          [cx + r + 30, cy + int(r * 0.2)],
                          [cx + r + 40, cy - int(r * 0.1)],
                          [cx + r + 25, cy - int(r * 0.3)]], np.int32)
    cv2.polylines(img, [tail_pts.reshape(-1, 1, 2)], False, (220, 150, 30, 220), 8, cv2.LINE_AA)

    # Pattes avant (deux ellipses)
    paw_y = cy + int(r * 0.72)
    cv2.ellipse(img, (cx - int(r * 0.4), paw_y), (int(r * 0.25), int(r * 0.15)), 0, 0, 360, (245, 185, 45, 220), -1)
    cv2.ellipse(img, (cx + int(r * 0.4), paw_y), (int(r * 0.25), int(r * 0.15)), 0, 0, 360, (245, 185, 45, 220), -1)

    return img


CAT_STICKER = _make_cat_sticker(200)


def _make_cat_paw(size: int = 60) -> np.ndarray:
    """Petite patte de chat pour le curseur."""
    img = np.zeros((size, size, 4), dtype=np.uint8)
    cx, cy = size // 2, int(size * 0.62)
    r = int(size * 0.28)
    cv2.ellipse(img, (cx, cy), (r, int(r * 0.75)), 0, 0, 360, (255, 195, 55, 240), -1, cv2.LINE_AA)
    for dx, eo in [(-int(r * 0.7), 0), (0, -int(r * 0.25)), (int(r * 0.7), 0)]:
        cv2.circle(img, (cx + dx, cy - int(r * 0.65) + eo), int(r * 0.30), (255, 195, 55, 240), -1, cv2.LINE_AA)
    cv2.ellipse(img, (cx, cy), (r, int(r * 0.75)), 0, 0, 360, (180, 110, 20, 120), 2, cv2.LINE_AA)
    return img


CAT_PAW = _make_cat_paw(56)


# ------------------------------------------------------------------
def parse_args():
    parser = argparse.ArgumentParser(description="AirBoard AI")
    parser.add_argument("--voice",  action="store_true")
    parser.add_argument("--camera", type=int, default=getattr(config, "CAMERA_INDEX", 0))
    return parser.parse_args()


def choose_image_file() -> Optional[str]:
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title="Choisir une image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.webp"), ("Tous", "*.*")],
        )
        root.destroy()
        return path or None
    except Exception:
        return None


DRAW_MIN_DISTANCE = getattr(config, "DRAW_MIN_DISTANCE", 4)

# Buffer de lissage : garde les N derniers points et fait la moyenne
_SMOOTH_BUFFER_SIZE = 7

def smooth_pt(state, point: Point) -> Point:
    """Lissage par moyenne glissante sur un buffer de N points."""
    x, y = point
    buf = state.get("smooth_buffer")
    if buf is None:
        buf = []
        state["smooth_buffer"] = buf

    buf.append((float(x), float(y)))
    if len(buf) > _SMOOTH_BUFFER_SIZE:
        buf.pop(0)

    # Moyenne ponderee : les points recents comptent plus
    weights = list(range(1, len(buf) + 1))
    total_w = sum(weights)
    sx = sum(w * p[0] for w, p in zip(weights, buf)) / total_w
    sy = sum(w * p[1] for w, p in zip(weights, buf)) / total_w

    # Lissage exponentiel supplementaire par-dessus
    prev = state.get("smooth_point")
    s = DRAW_SMOOTHING
    if prev is not None:
        px, py = prev
        sx = px + (sx - px) * s
        sy = py + (sy - py) * s

    state["smooth_point"] = (sx, sy)
    return int(sx), int(sy)


def reset_cursor(state, canvas):
    canvas.reset_point()
    state["smooth_point"] = None
    state["smooth_buffer"] = []


def blend_rgba_onto(base: np.ndarray, rgba: np.ndarray, x: int, y: int) -> None:
    """Colle une image RGBA sur base BGR à la position (x, y)."""
    h, w = rgba.shape[:2]
    bh, bw = base.shape[:2]
    x1, y1 = max(x, 0), max(y, 0)
    x2, y2 = min(x + w, bw), min(y + h, bh)
    if x2 <= x1 or y2 <= y1:
        return
    rx1, ry1 = x1 - x, y1 - y
    rx2, ry2 = rx1 + (x2 - x1), ry1 + (y2 - y1)
    patch = rgba[ry1:ry2, rx1:rx2]
    alpha = patch[:, :, 3:4].astype(np.float32) / 255.0
    bgr   = patch[:, :, :3]
    roi   = base[y1:y2, x1:x2]
    roi[:] = (alpha * bgr + (1.0 - alpha) * roi).astype(np.uint8)


def apply_command(command, state, canvas, ui, msg) -> bool:
    if not command:
        return False
    if command.startswith("color:"):
        color = ui.color_from_button(command)
        if color is not None:
            state["color"] = color
            state["mode"]  = "draw"
            name = command.split(":", 1)[1]
            msg["text"] = f"Couleur: {name}"
            state["color_flash"] = (name, color, time.time())
    elif command == "draw":
        state["mode"] = "draw"
        msg["text"]   = "Dessin : index levé pour tracer."
    elif command == "eraser":
        state["mode"] = "draw_eraser"
        msg["text"]   = "Gomme : index = petite, main ouverte = grosse."
    elif command == "mouse":
        state["mode"] = "mouse"
        msg["text"]   = "Souris : index = déplacer, pincement = clic."
    elif command == "volume":
        state["mode"] = "volume"
        msg["text"]   = "Volume : écartez pouce et index pour ajuster."
    elif command == "import_image":
        path = choose_image_file()
        if path:
            ok = canvas.import_object_from_image(path)
            msg["text"] = "Image importée ! Index sur objet = déplacer." if ok else "Image non lisible."
            if ok:
                state["mode"] = "draw"
        else:
            msg["text"] = "Import annulé."
    elif command == "delete_object":
        canvas.delete_object()
        msg["text"] = "Objet supprimé."
    elif command == "clear":
        canvas.clear()
        msg["text"] = "Dessin effacé."
    elif command == "save":
        path = canvas.save(getattr(config, "OUTPUT_DIR", Path("outputs")))
        msg["text"] = f"Sauvegardé : {path.name}"
    elif command == "ocr":
        try:
            lang = getattr(config, "OCR_LANG", "eng")
            psm  = getattr(config, "OCR_PSM",  7)
            text, _, tpath = recognize_text(
                canvas.canvas,
                getattr(config, "OUTPUT_DIR", Path("outputs")),
                lang, psm,
            )
            msg["text"] = f"OCR: {text[:80] if text else 'aucun texte'}"
        except Exception as e:
            msg["text"] = f"Erreur OCR: {e}"
    elif command == "quit":
        return True
    return False


# ------------------------------------------------------------------
def main():
    args = parse_args()
    configure_tesseract(getattr(config, "TESSERACT_CMD", None))

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cap.set(cv2.CAP_PROP_FPS, 30)
    try:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    except Exception:
        pass

    if not cap.isOpened():
        print("Caméra introuvable. Essayez --camera 1")
        return

    ok, frame = cap.read()
    if not ok:
        print("Impossible de lire la caméra.")
        return

    frame = cv2.flip(frame, 1)
    cam_h, cam_w = frame.shape[:2]

    # Fenêtre = taille de la caméra + barre outil
    toolbar_h = 68
    side_w    = 220   # panneau latéral chat (visible seulement si objet importé)
    app_w     = cam_w
    app_h     = cam_h + toolbar_h

    # Canvas de la même taille que la caméra
    canvas = DrawingCanvas(cam_w, cam_h)

    ui = UIManager(app_w, toolbar_h, split_x=cam_w - side_w)

    tracker = HandTracker(max_hands=1, detection_conf=0.65, tracking_conf=0.65)
    vmouse  = VirtualMouse((cam_w, cam_h),
                           margin=getattr(config, "MOUSE_FRAME_MARGIN", 70),
                           smoothing=0.70,
                           click_cooldown=0.35)
    volume = VolumeController()
    voice  = VoiceController(getattr(config, "VOICE_LANGUAGE", "fr-FR"))
    if args.voice:
        voice.start()

    gesture_sel = StableGestureSelector()

    state = {
        "mode":      "draw",
        "color":     getattr(config, "DEFAULT_COLOR", (0, 0, 255)),
        "thickness": getattr(config, "DEFAULT_THICKNESS", 7),
        "selected_index": 0,
        "smooth_point": None,
        "smooth_buffer": [],
        "drag_object": False,
        "object_drag_offset": (0, 0),
        "last_object_pinch_dist": None,
        "color_flash": None,
    }
    msg = {"text": "Index seul=dessiner | OK=rouge  2doigts=bleu  3doigts=vert  poing=noir  tel=jaune"}
    pending_cmd = {"cmd": None}

    WIN = getattr(config, "WINDOW_NAME", "AirBoard AI")
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, app_w, app_h)

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and y < toolbar_h:
            btn = ui.hit_test((x, y))
            if btn:
                pending_cmd["cmd"] = btn
                idx = ui.index_of(btn)
                if idx >= 0:
                    state["selected_index"] = idx

    cv2.setMouseCallback(WIN, on_mouse)

    fps       = 0.0
    last_time = time.time()

    # Pré-redimensionner le sticker chat pour le panneau
    cat_panel_h = cam_h
    cat_img_resized = cv2.resize(
        CAT_STICKER, (side_w - 10, side_w - 10), interpolation=cv2.INTER_AREA
    )

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        cam_h, cam_w = frame.shape[:2]

        # Recalc si la caméra change de résolution
        canvas_draw_w = cam_w - side_w if canvas.has_object() else cam_w

        hand  = tracker.process(frame)
        mode  = state["mode"]
        now   = time.time()
        active_object = False
        gesture_label = ""

        if pending_cmd["cmd"]:
            if apply_command(pending_cmd["cmd"], state, canvas, ui, msg):
                break
            pending_cmd["cmd"] = None

        vcmd = voice.get_command()
        if vcmd:
            if apply_command(vcmd, state, canvas, ui, msg):
                break

        if hand:
            lms     = hand.landmarks
            fingers = fingers_up(lms, hand.handedness)
            idx_cam = (lms[8].x, lms[8].y)
            palm    = palm_center(lms)
            thumb_d = distance(lms, 4, 8)

            # Objet importé : gestion drag/zoom dans la zone droite caméra seulement
            object_handled = False
            if canvas.has_object() and mode in ("draw", "draw_eraser"):
                # Coordonnées sur le canevas (zone gauche = canvas_draw_w)
                ix_c = int(idx_cam[0] / cam_w * canvas_draw_w)
                iy_c = int(idx_cam[1] / cam_h * cam_h)
                if fingers.get("index", False) and (canvas.object_contains((ix_c, iy_c)) or state["drag_object"]):
                    if not state["drag_object"]:
                        state["drag_object"] = True
                        state["object_drag_offset"] = canvas.object_drag_offset((ix_c, iy_c))
                    canvas.move_object_to_index((ix_c, iy_c), state["object_drag_offset"])
                    active_object = True
                    object_handled = True
                    if fingers.get("thumb", False):
                        prev = state.get("last_object_pinch_dist")
                        if prev and prev > 5:
                            canvas.resize_object(thumb_d / prev, (ix_c, iy_c))
                        state["last_object_pinch_dist"] = thumb_d
                    else:
                        state["last_object_pinch_dist"] = None
                else:
                    state["drag_object"] = False
                    state["last_object_pinch_dist"] = None

            if not object_handled:
                if mode in ("draw", "draw_eraser"):
                    # Couleur stable par geste
                    gcmd = gesture_sel.update(fingers, lms)
                    if gcmd:
                        apply_command(gcmd, state, canvas, ui, msg)
                        gesture_label = gcmd.split(":")[-1] if ":" in gcmd else gcmd
                    elif is_open_hand(fingers):
                        px_c = int(palm[0] / cam_w * canvas_draw_w)
                        py_c = int(palm[1] / cam_h * cam_h)
                        canvas.erase_at((px_c, py_c), HAND_ERASER_RADIUS)
                        gesture_label = "gomme"
                        reset_cursor(state, canvas)
                    elif mode == "draw" and is_drawing_gesture(fingers):
                        ix_c = int(idx_cam[0] / cam_w * canvas_draw_w)
                        iy_c = int(idx_cam[1] / cam_h * cam_h)
                        pt = smooth_pt(state, (ix_c, iy_c))
                        canvas.draw_to(pt, state["color"], state["thickness"],
                                       min_distance=DRAW_MIN_DISTANCE,
                                       max_jump=DRAW_MAX_JUMP)
                    elif mode == "draw_eraser" and is_drawing_gesture(fingers):
                        ix_c = int(idx_cam[0] / cam_w * canvas_draw_w)
                        iy_c = int(idx_cam[1] / cam_h * cam_h)
                        pt = smooth_pt(state, (ix_c, iy_c))
                        canvas.erase_at(pt, getattr(config, "ERASER_RADIUS", 45))
                    else:
                        gesture_label = gesture_sel.candidate_name
                        reset_cursor(state, canvas)

                elif mode == "mouse":
                    if fingers.get("index", False):
                        vmouse.move(*idx_cam)
                    if fingers.get("index", False) and thumb_d < CLICK_DISTANCE:
                        vmouse.click()
                        msg["text"] = "Clic !"
                    reset_cursor(state, canvas)

                elif mode == "volume":
                    vol_pct = int(np.interp(thumb_d,
                        [getattr(config, "VOLUME_MIN_DISTANCE", 25),
                         getattr(config, "VOLUME_MAX_DISTANCE", 210)],
                        [0, 100]))
                    vol_pct = max(0, min(100, vol_pct))
                    # Appliquer en continu (plus besoin de baisser l'auriculaire)
                    volume.set_percent(vol_pct)
                    cur = volume.get_percent()
                    msg["text"] = f"Volume : {cur}%  — ecartez pouce et index"
                    reset_cursor(state, canvas)
        else:
            state["drag_object"] = False
            state["last_object_pinch_dist"] = None
            reset_cursor(state, canvas)
            gesture_sel._reset_candidate()

        # ------------------------------------------------------------------
        # Rendu
        # ------------------------------------------------------------------
        screen = np.zeros((app_h, app_w, 3), dtype=np.uint8)
        # Fond barre outil
        screen[:toolbar_h, :] = (30, 34, 40)

        # --- Zone caméra ---
        cam_display = frame.copy()
        tracker.draw(cam_display)

        # Superposition du dessin (alpha 0.82)
        gray_c   = cv2.cvtColor(canvas.canvas, cv2.COLOR_BGR2GRAY)
        ink_mask = gray_c < 245
        mixed = cv2.addWeighted(cam_display, 0.18, canvas.canvas, 0.82, 0)
        cam_display[ink_mask] = mixed[ink_mask]

        # Curseur patte de chat sur la main
        if hand:
            cx_idx = hand.landmarks[8].x
            cy_idx = hand.landmarks[8].y
            pw, ph = CAT_PAW.shape[1], CAT_PAW.shape[0]
            blend_rgba_onto(cam_display, CAT_PAW, cx_idx - pw // 2, cy_idx - ph // 2)

        # Objet importé (côté gauche du frame, géré par canvas)
        if canvas.has_object():
            # Dessiner l'objet mobile sur cam_display
            x1, y1, x2, y2 = canvas.object_rect()
            obj = cv2.resize(canvas.object_rgba, (canvas.object_w, canvas.object_h), interpolation=cv2.INTER_AREA)
            bgr_o  = obj[:, :, :3]
            alpha_o = obj[:, :, 3:4].astype(np.float32) / 255.0
            ry1, ry2 = max(y1, 0), min(y2, cam_h)
            rx1, rx2 = max(x1, 0), min(x2, cam_w)
            if ry2 > ry1 and rx2 > rx1:
                dy1 = ry1 - y1; dy2 = dy1 + (ry2 - ry1)
                dx1 = rx1 - x1; dx2 = dx1 + (rx2 - rx1)
                roi = cam_display[ry1:ry2, rx1:rx2]
                a_p = alpha_o[dy1:dy2, dx1:dx2]
                b_p = bgr_o[dy1:dy2, dx1:dx2]
                roi[:] = (a_p * b_p + (1.0 - a_p) * roi).astype(np.uint8)
            border_col = (0, 160, 255) if active_object else (60, 200, 80)
            cv2.rectangle(cam_display, (x1, y1), (x2, y2), border_col, 2)

        # Panel latéral chat (seulement si objet importé)
        if canvas.has_object():
            panel_x = cam_w - side_w
            cv2.rectangle(cam_display, (panel_x, 0), (cam_w, cam_h), (22, 26, 32), -1)
            cv2.line(cam_display, (panel_x, 0), (panel_x, cam_h), (55, 62, 72), 2)
            # Sticker chat centré verticalement + légère animation (oscillation)
            bob = int(8 * np.sin(now * 1.8))
            sticker_y = (cam_h - cat_img_resized.shape[0]) // 2 + bob
            blend_rgba_onto(cam_display, cat_img_resized, panel_x + 5, sticker_y)
            cv2.putText(cam_display, "AirBoard", (panel_x + 22, cam_h - 44),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (180, 190, 210), 1, cv2.LINE_AA)
            cv2.putText(cam_display, "i=image x=suppr", (panel_x + 8, cam_h - 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, (110, 120, 140), 1, cv2.LINE_AA)

        # Volume bar (mode volume)
        if mode == "volume":
            ui.draw_volume_bar(cam_display, volume.get_percent(), volume.hardware_available)

        # HUD bas caméra
        ui.draw_hud(cam_display, mode, state["color"],
                    gesture_label, msg["text"],
                    gesture_sel.progress, gesture_sel.REQUIRED_FRAMES)

        # Flash de confirmation couleur
        cf = state.get("color_flash")
        if cf and now - cf[2] < 0.8:
            ui.draw_color_confirm(cam_display, cf[0], cf[1])

        screen[toolbar_h:, :cam_w] = cam_display

        # Barre outil
        ui.draw_toolbar(screen, state["mode"], state["color"],
                        state["thickness"], state["selected_index"])

        # FPS
        now2 = time.time()
        fps  = 0.9 * fps + 0.1 / max(now2 - last_time, 1e-6)
        last_time = now2
        cv2.putText(screen, f"FPS {int(fps)}", (app_w - 82, toolbar_h - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.44, (100, 108, 120), 1)

        cv2.imshow(WIN, screen)

        key = cv2.waitKeyEx(1)
        if key == -1:
            continue
        if key == ord("q"):
            break
        elif key == ord("d"): apply_command("draw",         state, canvas, ui, msg)
        elif key == ord("e"): apply_command("eraser",       state, canvas, ui, msg)
        elif key == ord("m"): apply_command("mouse",        state, canvas, ui, msg)
        elif key == ord("v"): apply_command("volume",       state, canvas, ui, msg)
        elif key in (ord("i"), ord("I")): apply_command("import_image",  state, canvas, ui, msg)
        elif key in (ord("x"), ord("X")): apply_command("delete_object", state, canvas, ui, msg)
        elif key == ord("c"): apply_command("clear",  state, canvas, ui, msg)
        elif key == ord("s"): apply_command("save",   state, canvas, ui, msg)
        elif key == ord("o"): apply_command("ocr",    state, canvas, ui, msg)
        elif key in (ord("1"), ord("r")): apply_command("color:rouge", state, canvas, ui, msg)
        elif key in (ord("2"), ord("b")): apply_command("color:bleu",  state, canvas, ui, msg)
        elif key in (ord("4"), ord("n")): apply_command("color:noir",  state, canvas, ui, msg)
        elif key in (ord("5"), ord("j")): apply_command("color:jaune", state, canvas, ui, msg)
        elif key in (ord("+"), ord("=")):
            state["thickness"] = min(32, state["thickness"] + 1)
        elif key == ord("-"):
            state["thickness"] = max(1, state["thickness"] - 1)
        elif key == ord("["):
            canvas.resize_object(0.90)
        elif key == ord("]"):
            canvas.resize_object(1.10)
        elif key in (ord("<"), 2424832, 81):
            state["selected_index"] = (state["selected_index"] - 1) % len(ui.buttons)
        elif key in (ord(">"), 2555904, 83, 9):
            state["selected_index"] = (state["selected_index"] + 1) % len(ui.buttons)
        elif key in (13, 10, 32):
            btn = ui.buttons[state["selected_index"]].name
            if apply_command(btn, state, canvas, ui, msg):
                break

    voice.stop()
    tracker.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()