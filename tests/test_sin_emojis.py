"""
Ningún emoji en la interfaz, ni en ordenador ni en iPad ni en el móvil
(decisión de Abril, 2026-12-20; antes ya se había quitado el 📍).

Hay dos clases de peligro:

- Los pictogramas (U+1F000 en adelante): son emoji siempre.
- Caracteres de texto que el sistema PUEDE pintar como emoji, como ↗ o ©.
  La Inter autoalojada solo trae los subconjuntos latin y latin-ext, que no
  incluyen ↗: el navegador busca otra fuente, y en iOS puede ser la de
  emoji. Detrás de cada uno tiene que ir U+FE0E, el selector que obliga a la
  presentación de texto.

La lista sale de emoji-data.txt de Unicode (los de presentación de texto por
defecto del plano básico). ★ ☆ ✕ ▾ ← → no están: no son emoji.
"""

import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent / "frontend"
TEXTO = "︎"

PUEDEN_SER_EMOJI = set(
    "©®‼⁉™ℹ↔↕↖↗↘↙↩↪⌚⌛⌨⏏⏩⏪⏫⏬⏭⏮⏯⏰⏱⏲⏳⏸⏹⏺Ⓜ▪▫▶◀◻◼◽◾"
    "☀☁☂☃☄☎☑☔☕☘☝☠☢☣☦☪☮☯☸☹☺♀♂♈♉♊♋♌♍♎♏♐♑♒♓♟♠♣♥♦♨♻♾♿"
    "⚒⚓⚔⚕⚖⚗⚙⚛⚜⚠⚡⚧⚪⚫⚰⚱⚽⚾⛄⛅⛈⛎⛏⛑⛓⛔⛩⛪⛰⛱⛲⛳⛴⛵⛷⛸⛹⛺⛽"
    "✂✅✈✉✊✋✌✍✏✒✔✖✝✡✨✳✴❄❇❌❎❓❔❕❗❣❤➕➖➗➡➰➿⤴⤵⬅⬆⬇⬛⬜⭐⭕〰〽㊗㊙"
)


def _archivos():
    for ruta in RAIZ.rglob("*"):
        # Leaflet es de terceros y no pinta texto; datos/ son JSON de calles.
        if ruta.suffix in {".js", ".css", ".html", ".json"} and not {"leaflet", "datos"} & set(ruta.parts):
            yield ruta


def test_ningun_emoji_en_el_frontend():
    problemas = []
    for ruta in _archivos():
        for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            for i, c in enumerate(linea):
                if ord(c) >= 0x1F000:
                    problemas.append(f"{ruta.relative_to(RAIZ)}:{n} {c!r} es un emoji")
                elif c in PUEDEN_SER_EMOJI and linea[i + 1:i + 2] != TEXTO:
                    problemas.append(f"{ruta.relative_to(RAIZ)}:{n} {c!r} sin U+FE0E detrás")
    assert not problemas, "\n".join(problemas[:20]) + f"\n({len(problemas)} en total)"
