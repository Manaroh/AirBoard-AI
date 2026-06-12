"""Outil optionnel : calibrer une couleur HSV si vous utilisez un marqueur coloré.
Lancez : python calibrate_hsv.py
Bougez les curseurs jusqu'à isoler l'objet. Recopiez ensuite les valeurs lower/upper.
"""
import cv2
import numpy as np


def nothing(_):
    pass

cap = cv2.VideoCapture(0)
cv2.namedWindow("Calibration HSV")
for name, maxval, default in [
    ("H min", 179, 100), ("S min", 255, 80), ("V min", 255, 50),
    ("H max", 179, 130), ("S max", 255, 255), ("V max", 255, 255),
]:
    cv2.createTrackbar(name, "Calibration HSV", default, maxval, nothing)

while True:
    ok, frame = cap.read()
    if not ok:
        break
    frame = cv2.flip(frame, 1)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hmin = cv2.getTrackbarPos("H min", "Calibration HSV")
    smin = cv2.getTrackbarPos("S min", "Calibration HSV")
    vmin = cv2.getTrackbarPos("V min", "Calibration HSV")
    hmax = cv2.getTrackbarPos("H max", "Calibration HSV")
    smax = cv2.getTrackbarPos("S max", "Calibration HSV")
    vmax = cv2.getTrackbarPos("V max", "Calibration HSV")
    lower = np.array([hmin, smin, vmin])
    upper = np.array([hmax, smax, vmax])
    mask = cv2.inRange(hsv, lower, upper)
    res = cv2.bitwise_and(frame, frame, mask=mask)
    cv2.putText(frame, f"lower={lower.tolist()} upper={upper.tolist()}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
    cv2.imshow("Frame", frame)
    cv2.imshow("Mask", mask)
    cv2.imshow("Calibration HSV", res)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("lower=", lower.tolist(), "upper=", upper.tolist())
        break
cap.release()
cv2.destroyAllWindows()
