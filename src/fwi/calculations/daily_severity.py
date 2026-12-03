"""Calcule l'indice quotidien de sévérité (DSR).

Convertit la valeur du FWI en un indice représentant la sévérité
potentielle des conditions de feu. Le DSR est calculé à partir
d'une transformation exponentielle du FWI.

Args:
    fwi (float): Indice global de danger météorologique d'incendie.

Returns:
    float: Valeur quotidienne du DSR.
"""

def daily_severity_rating(fwi: float) -> float:
    return 0.0272 * fwi**1.77