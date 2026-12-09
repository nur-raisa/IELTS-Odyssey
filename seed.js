// Creates the first admin and a teacher (passwords come from .env). Safe to run more than once.
require('dotenv').config();
const bcrypt = require('bcrypt');
const { pool } = require('../db');

const accounts = [
  ['Site Admin', process.env.SEED_ADMIN_EMAIL, process.env.SEED_ADMIN_PASSWORD, 'admin'],
  ['Demo Teacher', process.env.SEED_TEACHER_EMAIL, process.env.SEED_TEACHER_PASSWORD, 'teacher'],
];

(async () => {
  for (const [name, email, pw, role] of accounts) {
    if (!email || !pw) { console.log(`Skipped ${role}: missing email or password in .env`); continue; }
    const [found] = await pool.execute('SELECT user_id FROM users WHERE email = ?', [email.toLowerCase()]);
    if (found.length) { console.log(`${role} already exists: ${email}`); continue; }
    await pool.execute('INSERT INTO users (full_name, email, password, role) VALUES (?, ?, ?, ?)', [name, email.toLowerCase(), await bcrypt.hash(pw, 12), role]);
    console.log(`Created ${role}: ${email}`);
  }
  await pool.end();
})().catch((e) => { console.error(e.message); process.exit(1); });
