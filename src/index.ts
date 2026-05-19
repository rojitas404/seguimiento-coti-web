import { Client, LocalAuth } from 'whatsapp-web.js';
import qrcode from 'qrcode-terminal';
import dotenv from 'dotenv';
import { handleMessage } from './bot/handlers';
import { iniciarScheduler } from './scheduler';

dotenv.config();

const client = new Client({
  authStrategy: new LocalAuth({
    dataPath: process.env.SESSION_PATH || './.session',
  }),
  puppeteer: {
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  },
});

client.on('qr', (qr) => {
  console.log('\n📱 Escaneá el código QR con tu WhatsApp:\n');
  qrcode.generate(qr, { small: true });
});

client.on('ready', () => {
  console.log('✅ Bot conectado y listo!');
  iniciarScheduler(client);
});

client.on('auth_failure', (msg) => {
  console.error('❌ Error de autenticación:', msg);
  process.exit(1);
});

client.on('disconnected', (reason) => {
  console.warn('⚠️  Bot desconectado:', reason);
  process.exit(1);
});

client.on('message', async (msg) => {
  if (msg.fromMe) return;
  await handleMessage(msg, client);
});

console.log('🚀 Iniciando bot...');
client.initialize();
