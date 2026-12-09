require('dotenv').config();
const path = require('path');
const express = require('express');
const cors = require('cors');
const cookieParser = require('cookie-parser');
const { pool } = require('./db');

if (!process.env.JWT_SECRET) {
  console.error('JWT_SECRET is missing in .env');
  process.exit(1);
}

const app = express();
const origins = (process.env.CLIENT_ORIGIN || 'http://localhost:5000').split(',').map((s) => s.trim());

app.use(cors({ origin: origins, credentials: true }));
app.use(express.json({ limit: '10kb' }));
app.use(cookieParser());

app.get('/api/health', (req, res) => res.json({ ok: true }));
app.use('/api/auth', require('./routes/auth'));
app.use('/api', require('./routes/roles')); // add future feature routers here

app.use('/api', (req, res) => res.status(404).json({ message: 'Endpoint not found.' }));
app.use(express.static(path.join(__dirname, 'public'))); // serves the React frontend

app.use((err, req, res, next) => {
  console.error(err);
  res.status(500).json({ message: 'Something went wrong on the server.' });
});

const PORT = process.env.PORT || 5000;
pool.query('SELECT 1')
  .then(() => app.listen(PORT, () => console.log(`IELTS Odyssey running at http://localhost:${PORT}`)))
  .catch((e) => { console.error('MySQL connection failed:', e.message); process.exit(1); });
