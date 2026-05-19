import cron from 'node-cron';
import { Client } from 'whatsapp-web.js';
import {
  cotizacionesPorVencer,
  cotizacionesSinSeguimiento,
  marcarUltimoRecordatorio,
  marcarVencidas,
} from '../services/cotizacion';
import { recordatoriosPendientes, marcarEnviado } from '../services/recordatorio';

export function iniciarScheduler(client: Client): void {
  // Cada minuto: despachar recordatorios manuales programados
  cron.schedule('* * * * *', async () => {
    const pendientes = recordatoriosPendientes();
    for (const rec of pendientes) {
      try {
        await client.sendMessage(`${rec.numero_destino}@c.us`, rec.mensaje);
        marcarEnviado(rec.id);
        console.log(`[scheduler] Recordatorio #${rec.id} enviado a ${rec.numero_destino}`);
      } catch (err) {
        console.error(`[scheduler] Error enviando recordatorio #${rec.id}:`, err);
      }
    }
  });

  // Diario 9:00 — aviso de cotizaciones que vencen mañana
  cron.schedule('0 9 * * *', async () => {
    const porVencer = cotizacionesPorVencer(1);
    for (const c of porVencer) {
      try {
        const msg =
          `Hola ${c.cliente_nombre}! 👋\n\n` +
          `Te recordamos que tu cotización por _"${c.descripcion}"_ vence *mañana*.\n\n` +
          `¿Querés avanzar? ¡Estamos a tu disposición!`;
        await client.sendMessage(`${c.cliente_numero}@c.us`, msg);
        marcarUltimoRecordatorio(c.id);
        console.log(`[scheduler] Aviso de vencimiento enviado → ${c.cliente_nombre}`);
      } catch (err) {
        console.error(`[scheduler] Error en aviso de vencimiento:`, err);
      }
    }
  });

  // Diario 10:00 — seguimiento de cotizaciones sin respuesta (3 días)
  cron.schedule('0 10 * * *', async () => {
    const sinSeguimiento = cotizacionesSinSeguimiento(3);
    for (const c of sinSeguimiento) {
      try {
        const msg =
          `Hola ${c.cliente_nombre}! 👋\n\n` +
          `Queríamos consultarte sobre la cotización que te enviamos por _"${c.descripcion}"_.\n\n` +
          `¿Pudiste revisarla? ¿Tenés alguna consulta? ¡Estamos para ayudarte!`;
        await client.sendMessage(`${c.cliente_numero}@c.us`, msg);
        marcarUltimoRecordatorio(c.id);
        console.log(`[scheduler] Seguimiento enviado → ${c.cliente_nombre}`);
      } catch (err) {
        console.error(`[scheduler] Error en seguimiento:`, err);
      }
    }
  });

  // Medianoche — marcar cotizaciones vencidas
  cron.schedule('0 0 * * *', () => {
    marcarVencidas();
    console.log('[scheduler] Cotizaciones vencidas actualizadas');
  });

  console.log('[scheduler] Scheduler iniciado ✅');
}
