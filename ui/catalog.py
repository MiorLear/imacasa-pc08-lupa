"""Catalogo unico de defectos para las tres estaciones.

Un mismo codigo de defecto puede aparecer en varias estaciones (DESFACE_CACHA en PC10 y PC12):
el historial guarda (estacion, defecto) por separado, asi el filtro por defecto muestra ambas
estaciones y el filtro por estacion separa donde se origino.
"""

STATIONS = {
    "PC08": {"nombre": "Enderezado", "implementada": True},
    "PC10": {"nombre": "Montaje", "implementada": False},
    "PC12": {"nombre": "Inyectado", "implementada": False},
}

# codigo -> (nombre visible, vista de captura que lo detecta, tipo de salida)
DEFECTS = {
    # PC08 Enderezado (estacion del equipo Lupa)
    "GOLPE": ("Golpe", "superior-rasante", "caja"),
    "HUELLA": ("Huella", "superior-difusa", "caja"),
    "PORO": ("Poro", "superior-rasante", "caja"),
    "ONDULADO_LOMO": ("Ondulado del lomo", "perfil-contraluz", "medicion"),
    "ENCONCHADO": ("Enconchado", "canto-contraluz", "medicion"),
    "TORCIDO": ("Torcido", "perfil-contraluz", "medicion"),
    "MAL_PULIDO": ("Mal pulido", "superior-difusa", "region"),
    "QUEMADA": ("Hoja quemada", "superior-difusa", "region"),
    "AMPOLLADA": ("Hoja ampollada", "superior-rasante", "caja"),
    # PC10 Montaje (otros equipos)
    "LARGO_FT": ("Largo fuera de tolerancia", "superior-escala", "medicion"),
    "ANCHO_FT": ("Ancho fuera de tolerancia", "superior-escala", "medicion"),
    "ESPESOR_FM": ("Espesor fuera de medida", "instrumento", "medicion"),
    "MAL_ACABADO": ("Mal acabado", "superior-difusa", "region"),
    "MAL_AJUSTE": ("Mal ajuste", "superior-difusa", "caja"),
    "MAL_REMACHADO": ("Mal remachado", "superior-difusa", "caja"),
    "REMACHE_OXIDO": ("Remaches con oxido", "superior-difusa", "caja"),
    "DESFACE_CACHA": ("Desface de cacha", "superior-difusa", "caja"),
    # PC12 Inyectado (otros equipos)
    "DIM_FUERA": ("Dimensiones fuera de especificacion", "superior-escala", "medicion"),
    "MAL_INYECTADO": ("Mal inyectado", "superior-difusa", "region"),
    "POLLERA_TAPADA": ("Pollera tapada", "superior-difusa", "caja"),
    "OXIDO_HOJA": ("Oxido en hoja", "superior-difusa", "region"),
    "MAL_DESBARBADO": ("Mal desbarbado", "superior-difusa", "caja"),
}

STATION_DEFECTS = {
    "PC08": ["GOLPE", "HUELLA", "PORO", "ONDULADO_LOMO", "ENCONCHADO", "TORCIDO",
             "MAL_PULIDO", "QUEMADA", "AMPOLLADA"],
    "PC10": ["LARGO_FT", "ANCHO_FT", "ESPESOR_FM", "MAL_ACABADO", "MAL_AJUSTE", "MAL_REMACHADO",
             "REMACHE_OXIDO", "DESFACE_CACHA"],
    "PC12": ["DESFACE_CACHA", "DIM_FUERA", "MAL_INYECTADO", "POLLERA_TAPADA",
             "OXIDO_HOJA", "MAL_DESBARBADO"],
}


def stations_of(defect: str) -> list[str]:
    return [s for s, ds in STATION_DEFECTS.items() if defect in ds]
