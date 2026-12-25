/**
 * Lanza a su hora las tareas de GitHub Actions.
 *
 * Por qué: GitHub no garantiza sus tareas programadas. Del 24 al 25-12-2026
 * ejecutó la vigilancia 3 veces en 15 horas, cuando tocaban dos por hora, y 2
 * de los 6 intentos del horario de Cercanías. Lanzadas a mano sí salen al
 * momento, y eso es lo que hace esto. Las horas están en `schedules`, en
 * vercel.json; el nombre de cada una es el del archivo de .github/workflows/.
 * Los `cron` de esos archivos se quedan, de reserva.
 *
 * No tiene dirección pública: el disparador `schedule/v1beta` hace que solo
 * pueda llamarla el programador de Vercel.
 *
 * TOKEN_LANZAR_TAREAS (Vercel, solo Production) es un token de GitHub limitado
 * a este repositorio y al permiso «Actions: write». Caduca: si pasa, lo dice
 * la reserva de vigilancia.yml.
 */

const TAREAS = ["vigilancia", "horario-cercanias"];

export async function POST(peticion) {
  const tarea = peticion.headers.get("ce-vssschedulename");
  if (!TAREAS.includes(tarea)) return new Response("Tarea desconocida", { status: 400 });

  const respuesta = await fetch(
    `https://api.github.com/repos/abrilespinosa/moom/actions/workflows/${tarea}.yml/dispatches`,
    {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${process.env.TOKEN_LANZAR_TAREAS}`,
        "User-Agent": "moom",
      },
      body: JSON.stringify({ ref: "main" }),
      signal: AbortSignal.timeout(10_000),
    },
  );
  if (!respuesta.ok) {
    console.error(`GitHub no ha lanzado ${tarea}: HTTP ${respuesta.status}`);
    return new Response(null, { status: 502 });
  }
  return new Response(null, { status: 200 });
}
