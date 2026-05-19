import db from '../db';

export interface Cotizacion {
  id: number;
  cliente_nombre: string;
  cliente_numero: string;
  descripcion: string;
  monto: number | null;
  estado: 'pendiente' | 'aceptada' | 'rechazada' | 'vencida';
  fecha_creacion: string;
  fecha_vencimiento: string | null;
  ultimo_recordatorio: string | null;
}

export function crearCotizacion(
  data: Omit<Cotizacion, 'id' | 'estado' | 'fecha_creacion' | 'ultimo_recordatorio'>
): number {
  const result = db
    .prepare(
      `INSERT INTO cotizaciones (cliente_nombre, cliente_numero, descripcion, monto, fecha_vencimiento)
       VALUES (@cliente_nombre, @cliente_numero, @descripcion, @monto, @fecha_vencimiento)`
    )
    .run(data);
  return result.lastInsertRowid as number;
}

export function actualizarEstado(id: number, estado: Cotizacion['estado']): void {
  db.prepare('UPDATE cotizaciones SET estado = ? WHERE id = ?').run(estado, id);
}

export function listarCotizaciones(estado?: string): Cotizacion[] {
  if (estado) {
    return db
      .prepare('SELECT * FROM cotizaciones WHERE estado = ? ORDER BY fecha_creacion DESC')
      .all(estado) as Cotizacion[];
  }
  return db
    .prepare('SELECT * FROM cotizaciones ORDER BY fecha_creacion DESC')
    .all() as Cotizacion[];
}

export function obtenerCotizacion(id: number): Cotizacion | undefined {
  return db.prepare('SELECT * FROM cotizaciones WHERE id = ?').get(id) as Cotizacion | undefined;
}

export function cotizacionesPorVencer(diasAntes = 1): Cotizacion[] {
  return db
    .prepare(
      `SELECT * FROM cotizaciones
       WHERE estado = 'pendiente'
         AND fecha_vencimiento IS NOT NULL
         AND date(fecha_vencimiento) = date('now', '+' || ? || ' days', 'localtime')`
    )
    .all(diasAntes) as Cotizacion[];
}

export function cotizacionesSinSeguimiento(diasSinContacto = 3): Cotizacion[] {
  return db
    .prepare(
      `SELECT * FROM cotizaciones
       WHERE estado = 'pendiente'
         AND (
           (ultimo_recordatorio IS NULL AND date(fecha_creacion) <= date('now', '-' || ? || ' days', 'localtime'))
           OR date(ultimo_recordatorio) <= date('now', '-' || ? || ' days', 'localtime')
         )`
    )
    .all(diasSinContacto, diasSinContacto) as Cotizacion[];
}

export function marcarUltimoRecordatorio(id: number): void {
  db.prepare(
    "UPDATE cotizaciones SET ultimo_recordatorio = datetime('now', 'localtime') WHERE id = ?"
  ).run(id);
}

export function marcarVencidas(): void {
  db.prepare(
    `UPDATE cotizaciones
     SET estado = 'vencida'
     WHERE estado = 'pendiente'
       AND fecha_vencimiento IS NOT NULL
       AND date(fecha_vencimiento) < date('now', 'localtime')`
  ).run();
}
