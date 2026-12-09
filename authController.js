const bcrypt = require('bcrypt');
const jwt = require('jsonwebtoken');
const { pool } = require('../db');

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const ROLES = ['student', 'teacher', 'admin'];
const SESSION_MS = 2 * 60 * 60 * 1000;
const DUMMY_HASH = bcrypt.hashSync('not-a-real-password', 12); // keeps login timing similar for unknown emails

const publicUser = (r) => ({ id: r.user_id, name: r.full_name, email: r.email, role: r.role });
const cookieOpts = () => ({ httpOnly: true, sameSite: 'lax', secure: process.env.NODE_ENV === 'production', maxAge: SESSION_MS });

function validateNew({ fullName, email, password, confirmPassword }, needConfirm) {
  const errors = {};
  if (typeof fullName !== 'string' || !fullName.trim()) errors.fullName = 'Full name is required.';
  else if (fullName.trim().length > 100) errors.fullName = 'Name is too long.';
  if (typeof email !== 'string' || !EMAIL_RE.test(email.trim()) || email.length > 255) errors.email = 'Enter a valid email address.';
  if (typeof password !== 'string' || password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password))
    errors.password = 'Use at least 8 characters with a letter and a number.';
  else if (password.length > 72) errors.password = 'Password is too long (max 72 characters).';
  if (needConfirm && password !== confirmPassword) errors.confirmPassword = 'Passwords do not match.';
  return errors;
}

async function insertUser({ fullName, email, password }, role) {
  const hash = await bcrypt.hash(password, 12);
  const [r] = await pool.execute('INSERT INTO users (full_name, email, password, role) VALUES (?, ?, ?, ?)', [
    fullName.trim(), email.trim().toLowerCase(), hash, role,
  ]);
  return r.insertId;
}

async function create(req, res, next, role, needConfirm) {
  const errors = validateNew(req.body || {}, needConfirm);
  if (Object.keys(errors).length) return res.status(400).json({ message: 'Please fix the highlighted fields.', errors });
  try {
    const email = req.body.email.trim().toLowerCase();
    const [dupe] = await pool.execute('SELECT user_id FROM users WHERE email = ?', [email]);
    if (dupe.length) return res.status(409).json({ message: 'An account with this email already exists.', errors: { email: 'Email already registered.' } });
    await insertUser(req.body, role);
    res.status(201).json({ message: 'Account created successfully.' });
  } catch (e) {
    if (e.code === 'ER_DUP_ENTRY') return res.status(409).json({ message: 'An account with this email already exists.', errors: { email: 'Email already registered.' } });
    next(e);
  }
}

// Public sign up: the role is fixed to "student" and any role sent by the client is ignored.
exports.register = (req, res, next) => create(req, res, next, 'student', true);

// Admin only: create teacher/admin/student accounts.
exports.createUser = (req, res, next) => {
  const role = req.body?.role;
  if (!ROLES.includes(role)) return res.status(400).json({ message: 'Role must be student, teacher or admin.' });
  return create(req, res, next, role, false);
};

exports.login = async (req, res, next) => {
  const { email, password } = req.body || {};
  if (typeof email !== 'string' || typeof password !== 'string' || !email.trim() || !password)
    return res.status(400).json({ message: 'Email and password are required.' });
  try {
    const [rows] = await pool.execute('SELECT * FROM users WHERE email = ?', [email.trim().toLowerCase()]);
    const user = rows[0];
    const ok = await bcrypt.compare(password, user ? user.password : DUMMY_HASH);
    if (!user || !ok) return res.status(401).json({ message: 'Incorrect email or password.' });
    const token = jwt.sign({ sub: user.user_id, role: user.role }, process.env.JWT_SECRET, { expiresIn: process.env.JWT_EXPIRES_IN || '2h' });
    res.cookie('token', token, cookieOpts()).json({ message: 'Logged in.', user: publicUser(user) });
  } catch (e) { next(e); }
};

exports.logout = (req, res) => {
  res.clearCookie('token', { httpOnly: true, sameSite: 'lax', secure: process.env.NODE_ENV === 'production' });
  res.json({ message: 'Logged out.' });
};

exports.me = async (req, res, next) => {
  try {
    const [rows] = await pool.execute('SELECT user_id, full_name, email, role FROM users WHERE user_id = ?', [req.auth.id]);
    if (!rows.length) return res.status(401).json({ message: 'Account no longer exists.', code: 'TOKEN_INVALID' });
    res.json({ user: publicUser(rows[0]) });
  } catch (e) { next(e); }
};
