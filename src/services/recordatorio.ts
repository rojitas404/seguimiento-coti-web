import db from '../db';

export interface Recordatorio {
  id: number;
  numero_destino: string;
  mensaje: string;
  fecha_programada: string;
  enviado: number;
  cotizacion_id: number | null;
  tipo: 'personalizado' | 'vencimiento' | 'seguimiento' | 'estado';
}

export function crearRecordatorio(data: Omit<Recordatorio, 'id' | 'enviado'>): number {
  const result = db
    .prepare(
      `INSERT INTO recordatorios (numero_destino, mensaje, fecha_programada, cotizacion_id, tipo)
       VALUES (@numero_destino, @mensaje, @fecha_programada, @cotizacion_id, @tipo)`
    )
    .run(data);
  return result.lastInsertRowid as number;
}

export function recordatoriosPendientes(): Recordatorio[] {
  return db
    .prepare(
      `SELECT * FROM recordatorios
       WHERE enviado = 0 AND datetime(fecha_programada) <= datetime('now', 'localtime')
       ORDER BY fecha_programada ASC`
    )
    .all() as Recordatorio[];
}

export function marcarEnviado(id: number): void {
  db.prepare('UPDATE recordatorios SET enviado = 1 WHERE id = ?').run(id);
}

export function listarRecordatorios(soloActivos = false): Recordatorio[] {
  if (soloActivos) {
    return db
      .prepare('SELECT * FROM recordatorios WHERE enviado = 0 ORDER BY fecha_programada ASC')
      .all() as Recordatorio[];
  }
  return db
    .prepare('SELECT * FROM recordatorios ORDER BY fecha_programada DESC')
    .all() as Recordatorio[];
}
