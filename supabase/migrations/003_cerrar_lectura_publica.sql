-- ============================================================
-- SEGURIDAD: cerrar lectura pública y registrar rechazo
-- ============================================================
-- Antes, cualquiera con la anon key podía leer las OTs, ítems y fotos
-- de TODOS los talleres (policies "using (true)").
-- La página pública /p/[token] ya lee con service role en el servidor
-- y filtra por link_token, así que estas policies sobran.

drop policy if exists "OT: public read by token" on public.ordenes_trabajo;
drop policy if exists "Items: public read" on public.items_ot;
drop policy if exists "Fotos: public read" on public.fotos_ot;

-- Respuesta del cliente al presupuesto: además de aprobado_at, guardamos el rechazo.
alter table public.ordenes_trabajo
  add column if not exists rechazado_at timestamptz default null;
