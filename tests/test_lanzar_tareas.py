"""Las tareas que Vercel lanza en GitHub: vercel.json, la función y los workflows."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
TAREAS = json.loads((RAIZ / "vercel.json").read_text())["schedules"]

GUION = """
import { POST } from %s;
process.env.TOKEN_LANZAR_TAREAS = "secreto";
let pedido = null;
let estado = 200;
globalThis.fetch = async (url, o) => ((pedido = [url, o.headers.Authorization, o.body]), new Response(null, { status: estado }));
const lanzar = async (n) => (await POST(new Request("https://x", { method: "POST", headers: { "ce-vssschedulename": n } }))).status;
const r = {};
for (const n of %s) { pedido = null; r[n] = [await lanzar(n), pedido]; }
pedido = null; r.otra = [await lanzar("tests"), pedido];
estado = 401; r.caducado = await lanzar("vigilancia");
console.log(JSON.stringify(r));
"""


def test_cada_tarea_tiene_un_workflow_que_se_deja_lanzar():
    for nombre in TAREAS:
        assert "workflow_dispatch:" in (RAIZ / f".github/workflows/{nombre}.yml").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="hace falta Node")
def test_lanza_la_tarea_de_su_nombre_y_ninguna_otra():
    guion = GUION % (json.dumps((RAIZ / "api/lanzar.mjs").as_uri()), json.dumps(list(TAREAS)))
    salida = subprocess.run(["node", "--input-type=module", "-e", guion], capture_output=True, text=True, check=True)
    r = json.loads(salida.stdout)
    for nombre in TAREAS:
        estado, (url, clave, cuerpo) = r[nombre]
        assert estado == 200
        assert url.endswith(f"/repos/abrilespinosa/moom/actions/workflows/{nombre}.yml/dispatches")
        assert clave == "Bearer secreto" and json.loads(cuerpo) == {"ref": "main"}
    assert r["otra"] == [400, None]
    # Si GitHub no acepta, que se vea en Vercel como fallo y no como hecho.
    assert r["caducado"] == 502
