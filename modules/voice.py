"""Commandes vocales optionnelles avec SpeechRecognition.
La voix est lancée dans un thread pour ne pas bloquer la caméra.
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Optional

try:
    import speech_recognition as sr
except Exception:
    sr = None


class VoiceController:
    def __init__(self, language: str = "fr-FR"):
        self.language = language
        self.commands = queue.Queue()
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.available = sr is not None

    def start(self):
        if not self.available or self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def get_command(self) -> Optional[str]:
        try:
            return self.commands.get_nowait()
        except queue.Empty:
            return None

    def _loop(self):
        recognizer = sr.Recognizer()
        try:
            mic = sr.Microphone()
        except Exception:
            self.available = False
            self.running = False
            return

        with mic as source:
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.8)
            except Exception:
                pass

        while self.running:
            try:
                with mic as source:
                    audio = recognizer.listen(source, timeout=3, phrase_time_limit=3)
                text = recognizer.recognize_google(audio, language=self.language).lower()
                cmd = self._map_text_to_command(text)
                if cmd:
                    self.commands.put(cmd)
            except Exception:
                time.sleep(0.1)

    @staticmethod
    def _map_text_to_command(text: str) -> Optional[str]:
        replacements = {
            "rouge": "color:rouge",
            "bleu": "color:bleu",
            "verte": "color:vert",
            "vert": "color:vert",
            "noir": "color:noir",
            "jaune": "color:jaune",
            "dessin": "draw",
            "stylo": "draw",
            "gomme": "eraser",
            "effacer": "clear",
            "vider": "clear",
            "sauvegarder": "save",
            "enregistrer": "save",
            "ocr": "ocr",
            "reconnaissance": "ocr",
            "souris": "mouse",
            "volume": "volume",
            "quitter": "quit",
        }
        for key, value in replacements.items():
            if key in text:
                return value
        return None
