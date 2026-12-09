const jwt = require('jsonwebtoken');

function authenticate(req, res, next) {
  const header = req.headers.authorization || '';
  const token = req.cookies?.token || (header.startsWith('Bearer ') ? header.slice(7) : null);
  if (!token) return res.status(401).json({ message: 'Please log in to continue.', code: 'NO_TOKEN' });
  try {
    const p = jwt.verify(token, process.env.JWT_SECRET);
    req.auth = { id: p.sub, role: p.role };
    next();
  } catch (e) {
    const expired = e.name === 'TokenExpiredError';
    res.status(401).json({
      message: expired ? 'Your session has expired. Please log in again.' : 'Invalid session. Please log in again.',
      code: expired ? 'TOKEN_EXPIRED' : 'TOKEN_INVALID',
    });
  }
}

const authorize = (...roles) => (req, res, next) =>
  roles.includes(req.auth?.role) ? next() : res.status(403).json({ message: 'You do not have permission to do that.' });

module.exports = { authenticate, authorize };
