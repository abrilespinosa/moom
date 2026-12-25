"""Lo justo de protobuf para leer los GTFS-RT de la EMT y de Fuenlabrada."""

import struct


def leer_protobuf(cuerpo):
    """
    [(número de campo, valor)] de un mensaje: enteros, flotantes o bytes (que
    pueden ser texto u otro mensaje). Son veinte líneas y ahorra la
    dependencia de Google para leer unos mensajes.
    """
    campos, i = [], 0

    def entero():
        nonlocal i
        valor = desplazamiento = 0
        while True:
            byte = cuerpo[i]
            i += 1
            valor |= (byte & 127) << desplazamiento
            desplazamiento += 7
            if byte < 128:
                return valor
            if desplazamiento > 63:
                raise ValueError("entero demasiado largo")

    while i < len(cuerpo):
        clave = entero()
        tipo = clave & 7
        if tipo == 0:
            valor = entero()
            # Los negativos van en complemento a dos de 64 bits.
            valor = valor - (1 << 64) if valor >= 1 << 63 else valor
        elif tipo in (1, 5):
            largo, forma = (8, "<d") if tipo == 1 else (4, "<f")
            valor = struct.unpack(forma, cuerpo[i:i + largo])[0]
            i += largo
        elif tipo == 2:
            largo = entero()
            valor = cuerpo[i:i + largo]
            i += largo
            if len(valor) != largo:
                raise ValueError("mensaje cortado")
        else:
            raise ValueError(f"tipo {tipo} desconocido")
        campos.append((clave >> 3, valor))
    return campos
