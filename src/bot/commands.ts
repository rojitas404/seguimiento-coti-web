export interface ParsedCommand {
  command: string;
  args: string[];
}

export function parseCommand(body: string): ParsedCommand | null {
  if (!body.startsWith('!')) return null;
  const parts = body.slice(1).trim().split(/\s+/);
  return {
    command: parts[0].toLowerCase(),
    args: parts.slice(1),
  };
}

export const HELP_MESSAGE = `*Bot de Seguimiento de Cotizaciones* 🤖

*📋 Cotizaciones:*
• \`!coti nueva <nombre> <numero> <descripcion> [monto] [DD/MM/AAAA]\`
• \`!coti lista [pendiente|aceptada|rechazada|vencida]\`
• \`!coti ver <id>\`
• \`!coti estado <id> <pendiente|aceptada|rechazada>\`

*⏰ Recordatorios:*
• \`!rec nuevo <numero> <DD/MM/AAAA> <HH:MM> <mensaje>\`
• \`!rec lista\`
• \`!rec coti <id_coti> <mensaje>\` — enviar mensaje a cliente de una cotización

*❓ Ayuda:*
• \`!ayuda\` — ver este mensaje

_Los recordatorios automáticos se envían a diario: vencimientos a las 9hs, seguimientos a las 10hs._`;
