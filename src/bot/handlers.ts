import { Client, Message } from 'whatsapp-web.js';
import { parseCommand, HELP_MESSAGE } from './commands';
import {
  crearCotizacion,
  actualizarEstado,
  listarCotizaciones,
  obtenerCotizacion,
  Cotizacion,
} from '../services/cotizacion';
import { crearRecordatorio, listarRecordatorios } from '../services/recordatorio';

function parseFecha(ddmmaaaa: string): string | null {
  const m = ddmmaaaa.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (!m) return null;
  return `${m[3]}-${m[2]}-${m[1]}`;
}

function parseFechaHora(ddmmaaaa: string, hhmm: string): string | null {
  const fecha = parseFecha(ddmmaaaa);
  if (!fecha || !/^\d{2}:\d{2}$/.test(hhmm)) return null;
  return `${fecha} ${hhmm}:00`;
}

function estadoEmoji(estado: string): string {
  const map: Record<string, string> = {
    pendiente: '🟡',
    aceptada: '🟢',
    rechazada: '🔴',
    vencida: '⚫',
  };
  return `${map[estado] ?? '⚪'} ${estado}`;
}

function formatCotizacion(c: Cotizacion): string {
  return [
    `*#${c.id}* — ${c.cliente_nombre} (${c.cliente_numero})`,
    `📝 ${c.descripcion}`,
    c.monto != null ? `💰 $${c.monto.toLocaleString('es-AR')}` : null,
    `Estado: ${estadoEmoji(c.estado)}`,
    c.fecha_vencimiento ? `📅 Vence: ${c.fecha_vencimiento}` : null,
    `Creada: ${c.fecha_creacion}`,
  ]
    .filter(Boolean)
    .join('\n');
}

export async function handleMessage(msg: Message, client: Client): Promise<void> {
  const parsed = parseCommand(msg.body);
  if (!parsed) return;

  const { command, args } = parsed;
  const chat = await msg.getChat();

  const reply = (text: string) => chat.sendMessage(text);

  try {
    switch (command) {
      case 'ayuda':
      case 'help': {
        await reply(HELP_MESSAGE);
        break;
      }

      case 'coti': {
        const [sub, ...rest] = args;

        if (sub === 'nueva') {
          // !coti nueva <nombre> <numero> <descripcion> [monto] [DD/MM/AAAA]
          if (rest.length < 3) {
            await reply('❌ Uso: `!coti nueva <nombre> <numero> <descripcion> [monto] [DD/MM/AAAA]`');
            break;
          }
          const [nombre, numero, descripcion, montoStr, fechaStr] = rest;
          const monto = montoStr ? parseFloat(montoStr) : null;
          const fecha_vencimiento = fechaStr ? parseFecha(fechaStr) : null;

          if (fechaStr && !fecha_vencimiento) {
            await reply('❌ Formato de fecha inválido. Usá DD/MM/AAAA');
            break;
          }

          const id = crearCotizacion({ cliente_nombre: nombre, cliente_numero: numero, descripcion, monto, fecha_vencimiento });
          await reply(`✅ Cotización *#${id}* creada para ${nombre} (${numero})`);
          break;
        }

        if (sub === 'lista') {
          const estado = rest[0];
          const lista = listarCotizaciones(estado);
          if (!lista.length) {
            await reply(`📋 No hay cotizaciones${estado ? ` con estado "${estado}"` : ''}`);
            break;
          }
          const texto = lista.map(formatCotizacion).join('\n\n---\n\n');
          await reply(`📋 *Cotizaciones${estado ? ` (${estado})` : ''}:*\n\n${texto}`);
          break;
        }

        if (sub === 'ver') {
          const id = parseInt(rest[0]);
          if (isNaN(id)) { await reply('❌ ID inválido'); break; }
          const c = obtenerCotizacion(id);
          if (!c) { await reply(`❌ Cotización #${id} no encontrada`); break; }
          await reply(formatCotizacion(c));
          break;
        }

        if (sub === 'estado') {
          const id = parseInt(rest[0]);
          const nuevoEstado = rest[1] as Cotizacion['estado'];
          const validos: Cotizacion['estado'][] = ['pendiente', 'aceptada', 'rechazada'];
          if (isNaN(id) || !validos.includes(nuevoEstado)) {
            await reply('❌ Uso: `!coti estado <id> <pendiente|aceptada|rechazada>`');
            break;
          }
          const c = obtenerCotizacion(id);
          if (!c) { await reply(`❌ Cotización #${id} no encontrada`); break; }

          actualizarEstado(id, nuevoEstado);
          await reply(`✅ Cotización *#${id}* actualizada a "${nuevoEstado}"`);

          // Notificar al cliente
          const msgCliente =
            `Hola ${c.cliente_nombre}! 👋\n\nTu cotización por "${c.descripcion}" fue actualizada.\n` +
            `Estado: ${estadoEmoji(nuevoEstado)}`;
          await client.sendMessage(`${c.cliente_numero}@c.us`, msgCliente);
          break;
        }

        await reply('❌ Subcomando desconocido. Usá `!ayuda` para ver los comandos.');
        break;
      }

      case 'rec': {
        const [sub, ...rest] = args;

        if (sub === 'nuevo') {
          // !rec nuevo <numero> <DD/MM/AAAA> <HH:MM> <mensaje...>
          if (rest.length < 4) {
            await reply('❌ Uso: `!rec nuevo <numero> <DD/MM/AAAA> <HH:MM> <mensaje>`');
            break;
          }
          const [numero, fechaStr, horaStr, ...msgParts] = rest;
          const fecha_programada = parseFechaHora(fechaStr, horaStr);
          if (!fecha_programada) {
            await reply('❌ Formato inválido. Usá DD/MM/AAAA HH:MM');
            break;
          }
          const mensaje = msgParts.join(' ');
          const id = crearRecordatorio({ numero_destino: numero, mensaje, fecha_programada, cotizacion_id: null, tipo: 'personalizado' });
          await reply(`✅ Recordatorio *#${id}* programado para ${fechaStr} ${horaStr} → ${numero}`);
          break;
        }

        if (sub === 'lista') {
          const lista = listarRecordatorios(true);
          if (!lista.length) { await reply('⏰ No hay recordatorios pendientes'); break; }
          const texto = lista
            .map(r => `• *#${r.id}* → ${r.numero_destino}\n  📅 ${r.fecha_programada}\n  💬 ${r.mensaje}`)
            .join('\n\n');
          await reply(`⏰ *Recordatorios pendientes:*\n\n${texto}`);
          break;
        }

        if (sub === 'coti') {
          // !rec coti <id_coti> <mensaje...>
          const id = parseInt(rest[0]);
          if (isNaN(id) || rest.length < 2) {
            await reply('❌ Uso: `!rec coti <id_coti> <mensaje>`');
            break;
          }
          const c = obtenerCotizacion(id);
          if (!c) { await reply(`❌ Cotización #${id} no encontrada`); break; }

          const mensaje = rest.slice(1).join(' ');
          await client.sendMessage(`${c.cliente_numero}@c.us`, mensaje);
          await reply(`✅ Mensaje enviado a ${c.cliente_nombre} (${c.cliente_numero})`);
          break;
        }

        await reply('❌ Subcomando desconocido. Usá `!ayuda` para ver los comandos.');
        break;
      }

      default:
        break;
    }
  } catch (err) {
    console.error('[handlers] Error:', err);
    await reply('❌ Ocurrió un error al procesar el comando.');
  }
}
