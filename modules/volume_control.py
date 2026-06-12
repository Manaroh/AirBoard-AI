"""Controle du volume systeme Windows via pycaw."""
from __future__ import annotations

_HAS_PYCAW = False

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    _HAS_PYCAW = True
except Exception as e:
    print(f"[Volume] pycaw import echoue : {e}")


class VolumeController:
    def __init__(self):
        self.enabled = False
        self.volume = None
        self._virtual_level = 50
        if not _HAS_PYCAW:
            return
        try:
            devices = AudioUtilities.GetSpeakers()
            # pycaw recent : utiliser _dev.Activate au lieu de devices.Activate
            interface = devices._dev.Activate(
                IAudioEndpointVolume._iid_, CLSCTX_ALL, None
            )
            self.volume = cast(interface, POINTER(IAudioEndpointVolume))
            _ = self.volume.GetMasterVolumeLevelScalar()
            self.enabled = True
            print("[Volume] Volume systeme actif")
        except Exception as e:
            print(f"[Volume] Initialisation echouee : {e}")
            self.enabled = False

    def set_percent(self, percent: float):
        percent = max(0.0, min(100.0, float(percent)))
        self._virtual_level = int(percent)
        if self.enabled and self.volume is not None:
            try:
                self.volume.SetMasterVolumeLevelScalar(percent / 100.0, None)
            except Exception:
                pass

    def get_percent(self) -> int:
        if self.enabled and self.volume is not None:
            try:
                return int(self.volume.GetMasterVolumeLevelScalar() * 100)
            except Exception:
                pass
        return self._virtual_level

    @property
    def hardware_available(self) -> bool:
        return self.enabled