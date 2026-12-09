// Example role-protected API areas. Add real student/teacher/admin features here later.
const router = require('express').Router();
const { authenticate, authorize } = require('../middleware/authMiddleware');

['student', 'teacher', 'admin'].forEach((role) => {
  router.get(`/${role}/overview`, authenticate, authorize(role), (req, res) =>
    res.json({ message: `${role} area`, userId: req.auth.id })
  );
});

module.exports = router;
