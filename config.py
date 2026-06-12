"""Configuration générale du projet AirBoard AI.
Modifiez ici les paramètres au lieu de modifier les modules.
"""
from pathlib import Path

# Dossiers
ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

# Caméra
CAMERA_INDEX = 0
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
FPS_TARGET = 30
MIRROR_CAMERA = True

# Interface
WINDOW_NAME = "AirBoard AI - Ecriture par doigt et controle gestuel"
TOOLBAR_HEIGHT = 90
FONT_SCALE = 0.7

# Dessin
DEFAULT_COLOR = (0, 0, 255)  # BGR = rouge
DEFAULT_THICKNESS = 6
ERASER_RADIUS = 45
MIN_DRAW_DISTANCE = 1
SMOOTHING = 0.25  # 0 = lent, 1 = direct

# OCR
# Sous Windows, adaptez si Tesseract est installé ailleurs.
# Exemple : r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
OCR_LANG = "eng"  # ajouter "ara" si le pack arabe est installé : "eng+fra+ara"
OCR_PSM = 7  # 8=un seul mot, 7=une ligne, 6=bloc de texte

# Voix
VOICE_LANGUAGE = "fr-FR"
VOICE_ENABLED_BY_DEFAULT = False  # lancer avec --voice pour activer

# Souris virtuelle
MOUSE_FRAME_MARGIN = 70
MOUSE_SMOOTHING = 0.70
CLICK_DISTANCE = 65
HAND_ERASER_RADIUS = 90
DRAW_SMOOTHING = 0.18       # plus bas = plus lisse (etait 0.55)
DRAW_MAX_JUMP = 120         # rejette les grands sauts parasites (etait 170)
DRAW_MIN_DISTANCE = 4       # ignore les micro-mouvements < 4px (etait 1)
TOOLBAR_HOLD_SECONDS = 0.65
GESTURE_COMMAND_COOLDOWN = 1.0
CLICK_COOLDOWN_SEC = 0.35

# Volume
VOLUME_MIN_DISTANCE = 35
VOLUME_MAX_DISTANCE = 220