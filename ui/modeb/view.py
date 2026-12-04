"""Reconoce la vista de la foto: S (superficie, cenital) o C (canto, de perfil).

/predict recibe solo la imagen, así que la vista se infiere. Descriptor global:
histograma de orientaciones del gradiente en una rejilla de 16x9 celdas sobre la
imagen reducida a 128x72. Una hoja vista de canto es una línea delgada; vista de
superficie es una banda ancha con textura.
"""
import cv2
import numpy as np

SIZE = (128, 72)
CELL = 8
BINS = 8
VIEW_VERSION = 'pc08-view-0.1'


def view_features(rgb):
    g = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.hypot(gx, gy)
    b = np.minimum(((np.arctan2(gy, gx) % np.pi) / np.pi * BINS).astype(int), BINS - 1)
    h, w = SIZE[1] // CELL, SIZE[0] // CELL
    out = [np.where(b == k, mag, 0).reshape(h, CELL, w, CELL).sum((1, 3)).ravel() for k in range(BINS)]
    f = np.concatenate(out)
    return np.sqrt(f / (f.sum() + 1e-6))
