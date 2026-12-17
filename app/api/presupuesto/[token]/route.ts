import { NextResponse } from "next/server";
import { createServiceClient } from "@/lib/supabase/service";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Ruta pública: el cliente aprueba o rechaza el presupuesto con el token del link.
// Corre en el servidor con service role y solo toca la OT de ese token.
export async function POST(req: Request, { params }: { params: { token: string } }) {
  const { token } = params;
  if (!UUID_RE.test(token)) {
    return NextResponse.json({ error: "Link inválido" }, { status: 404 });
  }

  const body = await req.json().catch(() => null);
  const accion = body?.accion;
  if (accion !== "aprobar" && accion !== "rechazar") {
    return NextResponse.json({ error: "Acción inválida" }, { status: 400 });
  }

  const supabase = createServiceClient();

  const { data: ot, error: findError } = await supabase
    .from("ordenes_trabajo")
    .select("id, aprobado_por_cliente, rechazado_at")
    .eq("link_token", token)
    .single();

  if (findError || !ot) {
    return NextResponse.json({ error: "Presupuesto no encontrado" }, { status: 404 });
  }

  if (ot.aprobado_por_cliente || ot.rechazado_at) {
    return NextResponse.json({ error: "Este presupuesto ya fue respondido" }, { status: 409 });
  }

  const ahora = new Date().toISOString();
  const cambios =
    accion === "aprobar"
      ? { aprobado_por_cliente: true, aprobado_at: ahora }
      : { aprobado_por_cliente: false, rechazado_at: ahora };

  const { error: updateError } = await supabase
    .from("ordenes_trabajo")
    .update(cambios)
    .eq("id", ot.id);

  if (updateError) {
    console.error("Error guardando respuesta del presupuesto:", updateError);
    return NextResponse.json({ error: "No se pudo guardar tu respuesta" }, { status: 500 });
  }

  return NextResponse.json({ ok: true, estado: accion === "aprobar" ? "aprobado" : "rechazado" });
}
