const router = require('express').Router();
const c = require('../controllers/authController');
const { authenticate, authorize } = require('../middleware/authMiddleware');

router.post('/register', c.register);                                    // public: always creates a student
router.post('/login', c.login);
router.post('/logout', c.logout);
router.get('/me', authenticate, c.me);
router.post('/users', authenticate, authorize('admin'), c.createUser);   // admin only: create teacher/admin/student

module.exports = router;
