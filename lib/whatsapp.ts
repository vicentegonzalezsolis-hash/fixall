// Links de WhatsApp (wa.me): abren WhatsApp con el mensaje ya escrito.
// El mecánico solo aprieta "Enviar". Sin Twilio, sin costo.

export function waLink(numero: string, texto: string): string {
  const digits = numero.replace(/[^0-9]/g, "");
  // Números chilenos guardados sin código de país: 9XXXXXXXX → 569XXXXXXXX
  const conPais = digits.length === 9 && digits.startsWith("9") ? `56${digits}` : digits;
  return `https://wa.me/${conPais}?text=${encodeURIComponent(texto)}`;
}

export function mensajePresupuesto(taller: string, patente: string, numeroOT: number, url: string): string {
  return (
    `🔧 *${taller}*, OT #${numeroOT}\n\n` +
    `Hola! Ya tenemos el diagnóstico de tu vehículo *${patente}*.\n\n` +
    `Revisa el presupuesto con fotos y apruébalo aquí:\n${url}\n\n` +
    `Cualquier duda, responde este mensaje.`
  );
}

export function mensajeListo(taller: string, patente: string, numeroOT: number, direccion: string): string {
  return (
    `✅ *${taller}*, OT #${numeroOT}\n\n` +
    `¡Tu vehículo *${patente}* está listo para retirar!\n\n` +
    (direccion ? `📍 ${direccion}\n\n` : "") +
    `Cualquier duda, responde este mensaje.`
  );
}
