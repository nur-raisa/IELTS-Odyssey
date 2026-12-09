CREATE DATABASE IF NOT EXISTS ielts_odyssey CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ielts_odyssey;

CREATE TABLE IF NOT EXISTS users (
  user_id    INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  full_name  VARCHAR(100) NOT NULL,
  email      VARCHAR(255) NOT NULL UNIQUE,
  password   VARCHAR(255) NOT NULL,            -- bcrypt hash, never plain text
  role       ENUM('student','teacher','admin') NOT NULL DEFAULT 'student',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
