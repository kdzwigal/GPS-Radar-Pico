require('dotenv').config();

const crypto = require('crypto');
const express = require('express');
const { Pool } = require('pg');
const cors = require('cors');

const app = express();
const port = Number(process.env.PORT) || 3000;
const apiKey = (process.env.API_KEY || '').trim();

app.use(cors());
app.use(express.json());

const pool = new Pool({
  user: process.env.DB_USER || 'traccar',
  host: process.env.DB_HOST || '127.0.0.1',
  database: process.env.DB_NAME || 'traccar',
  password: process.env.DB_PASSWORD,
  port: Number(process.env.DB_PORT) || 5432,
});

if (!apiKey) {
  console.warn(
    'WARNING: API_KEY is not set. Endpoints are publicly accessible. Set API_KEY in .env to require X-API-Key authentication.'
  );
}

function timingSafeEquals(a, b) {
  const bufA = Buffer.from(a, 'utf8');
  const bufB = Buffer.from(b, 'utf8');
  if (bufA.length !== bufB.length) {
    return false;
  }
  return crypto.timingSafeEqual(bufA, bufB);
}

function requireApiKey(req, res, next) {
  if (!apiKey) {
    return next();
  }
  const provided = String(req.get('X-API-Key') || '');
  if (!provided || !timingSafeEquals(provided, apiKey)) {
    return res.status(401).json({ error: 'Unauthorized' });
  }
  return next();
}

function validateDeviceId(req, res, next) {
  if (!/^\d+$/.test(req.params.deviceId)) {
    return res.status(400).json({ error: 'Invalid deviceId (must be a positive integer)' });
  }
  return next();
}

app.get('/health', (_req, res) => {
  res.json({ status: 'ok' });
});

app.get('/api/pozycja/:deviceId', requireApiKey, validateDeviceId, async (req, res) => {
  try {
    const result = await pool.query(
      `SELECT latitude, longitude, speed, fixtime
       FROM tc_positions
       WHERE deviceid = $1
       ORDER BY fixtime DESC LIMIT 1`,
      [Number(req.params.deviceId)]
    );
    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'No position data found' });
    }
    return res.json(result.rows[0]);
  } catch (error) {
    console.error('Database query failed (/api/pozycja):', error.message);
    return res.status(500).json({ error: 'Database error' });
  }
});

app.get('/api/trasa/:deviceId', requireApiKey, validateDeviceId, async (req, res) => {
  try {
    const result = await pool.query(
      `SELECT latitude, longitude, speed, fixtime
       FROM tc_positions
       WHERE deviceid = $1
       AND fixtime >= NOW() - INTERVAL '24 HOURS'
       ORDER BY fixtime ASC`,
      [Number(req.params.deviceId)]
    );
    return res.json(result.rows);
  } catch (error) {
    console.error('Database query failed (/api/trasa):', error.message);
    return res.status(500).json({ error: 'Database error' });
  }
});

const server = app.listen(port, () => {
  console.log(`GPS Radar API listening on port ${port}`);
});

async function shutdown(signal) {
  console.log(`Received ${signal}, shutting down gracefully...`);
  server.close(async () => {
    try {
      await pool.end();
    } finally {
      process.exit(0);
    }
  });
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
