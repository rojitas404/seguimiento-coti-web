import Database from 'better-sqlite3';
import path from 'path';
import fs from 'fs';
import dotenv from 'dotenv';

dotenv.config();

const dbPath = process.env.DB_PATH || path.join(process.cwd(), 'data', 'bot.db');

const dataDir = path.dirname(dbPath);
if (!fs.existsSync(dataDir)) {
  fs.mkdirSync(dataDir, { recursive: true });
}

const db = new Database(dbPath);
db.pragma('journal_mode = WAL');

db.exec(`
  CREATE TABLE IF NOT EXISTS cotizaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_nombre TEXT NOT NULL,
    cliente_numero TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    monto REAL,
    estado TEXT DEFAULT 'pendiente',
    fecha_creacion TEXT DEFAULT (datetime('now', 'localtime')),
    fecha_vencimiento TEXT,
    ultimo_recordatorio TEXT
  );

  CREATE TABLE IF NOT EXISTS recordatorios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_destino TEXT NOT NULL,
    mensaje TEXT NOT NULL,
    fecha_programada TEXT NOT NULL,
    enviado INTEGER DEFAULT 0,
    cotizacion_id INTEGER REFERENCES cotizaciones(id),
    tipo TEXT DEFAULT 'personalizado'
  );
`);

export default db;
