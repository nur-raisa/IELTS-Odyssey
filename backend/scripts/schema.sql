CREATE DATABASE IF NOT EXISTS ielts_odyssey
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ielts_odyssey;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL,
    username VARCHAR(80) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'teacher', 'admin') NOT NULL DEFAULT 'student',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email),
    UNIQUE KEY uq_users_username (username),
    INDEX idx_users_role_active (role, is_active)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS student_profiles (
    user_id INT PRIMARY KEY,
    previous_attempt BOOLEAN NOT NULL DEFAULT FALSE,
    prev_listening DECIMAL(2,1) NULL,
    prev_reading DECIMAL(2,1) NULL,
    prev_writing DECIMAL(2,1) NULL,
    prev_speaking DECIMAL(2,1) NULL,
    target_overall_band DECIMAL(2,1) NOT NULL DEFAULT 7.0,
    target_listening DECIMAL(2,1) NOT NULL DEFAULT 7.0,
    target_reading DECIMAL(2,1) NOT NULL DEFAULT 7.0,
    target_writing DECIMAL(2,1) NOT NULL DEFAULT 6.5,
    target_speaking DECIMAL(2,1) NOT NULL DEFAULT 7.0,
    expected_test_date DATE NULL,
    current_proficiency ENUM('Beginner', 'Elementary', 'Intermediate', 'Upper-Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    daily_study_hours DECIMAL(3,1) NOT NULL DEFAULT 2.0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_student_profiles_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS teacher_profiles (
    user_id INT PRIMARY KEY,
    specialization VARCHAR(120) NOT NULL DEFAULT 'General IELTS',
    bio TEXT NULL,
    experience_years INT NOT NULL DEFAULT 3,
    CONSTRAINT fk_teacher_profiles_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS resources (
    resource_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    category ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    topic VARCHAR(120) NOT NULL,
    description TEXT NOT NULL,
    difficulty_level ENUM('Beginner', 'Intermediate', 'Upper-Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    resource_type ENUM('Video', 'PDF', 'Article', 'Exercise') NOT NULL DEFAULT 'Article',
    resource_url VARCHAR(500) NOT NULL,
    estimated_duration INT NOT NULL DEFAULT 20,
    created_at DATE NOT NULL,
    INDEX idx_resources_cat_diff (category, difficulty_level),
    INDEX idx_resources_type (resource_type)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS resource_bookmarks (
    bookmark_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    resource_id INT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_user_resource_bookmark (user_id, resource_id),
    INDEX idx_bookmarks_resource (resource_id),
    CONSTRAINT fk_bookmarks_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_bookmarks_resource FOREIGN KEY (resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS practice_questions (
    question_id INT AUTO_INCREMENT PRIMARY KEY,
    section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    topic VARCHAR(120) NOT NULL,
    question_type VARCHAR(80) NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(300) NULL,
    option_b VARCHAR(300) NULL,
    option_c VARCHAR(300) NULL,
    option_d VARCHAR(300) NULL,
    correct_answer VARCHAR(10) NULL,
    difficulty_level ENUM('Beginner', 'Intermediate', 'Upper-Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    explanation TEXT NOT NULL,
    INDEX idx_questions_section_type (section, question_type),
    INDEX idx_questions_difficulty (difficulty_level)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS practice_attempts (
    attempt_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    question_id INT NULL,
    section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    submitted_answer TEXT NOT NULL,
    is_correct BOOLEAN NULL,
    score_label VARCHAR(20) NULL,
    attempted_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_attempts_user_date (user_id, attempted_at),
    INDEX idx_attempts_question (question_id),
    CONSTRAINT fk_attempts_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_attempts_question FOREIGN KEY (question_id) REFERENCES practice_questions(question_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mock_test_sessions (
    session_id INT AUTO_INCREMENT PRIMARY KEY,
    test_name VARCHAR(180) NOT NULL,
    test_type VARCHAR(60) NOT NULL,
    test_date DATE NOT NULL,
    start_time VARCHAR(16) NOT NULL,
    duration INT NOT NULL DEFAULT 165,
    total_seats INT NOT NULL DEFAULT 20,
    available_seats INT NOT NULL DEFAULT 20,
    instructor VARCHAR(120) NOT NULL,
    status ENUM('Scheduled', 'Full', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Scheduled',
    INDEX idx_mock_sessions_date_status (test_date, status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mock_test_bookings (
    booking_id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    user_id INT NOT NULL,
    booking_status ENUM('Confirmed', 'Cancelled', 'Completed') NOT NULL DEFAULT 'Confirmed',
    booked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at DATETIME NULL,
    UNIQUE KEY uq_booking_session_user (session_id, user_id),
    INDEX idx_bookings_user_status (user_id, booking_status),
    CONSTRAINT fk_bookings_session FOREIGN KEY (session_id) REFERENCES mock_test_sessions(session_id) ON DELETE CASCADE,
    CONSTRAINT fk_bookings_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS student_performance (
    record_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    candidate_id VARCHAR(40) NOT NULL,
    listening_score DECIMAL(2,1) NOT NULL,
    reading_score DECIMAL(2,1) NOT NULL,
    writing_score DECIMAL(2,1) NOT NULL,
    speaking_score DECIMAL(2,1) NOT NULL,
    overall_band DECIMAL(2,1) NOT NULL,
    test_date DATE NOT NULL,
    attempt_number INT NOT NULL DEFAULT 1,
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    INDEX idx_perf_user_date (user_id, test_date),
    INDEX idx_perf_candidate (candidate_id),
    CONSTRAINT fk_perf_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS mistake_journal (
    mistake_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    question_id INT NULL,
    question_text VARCHAR(400) NOT NULL,
    section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    submitted_answer VARCHAR(300) NOT NULL,
    correct_answer VARCHAR(300) NOT NULL,
    category VARCHAR(100) NOT NULL,
    status ENUM('Unresolved', 'Reviewed') NOT NULL DEFAULT 'Unresolved',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_mistakes_user_status (user_id, status),
    CONSTRAINT fk_mistakes_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_mistakes_question FOREIGN KEY (question_id) REFERENCES practice_questions(question_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS study_plan_activities (
    activity_id INT AUTO_INCREMENT PRIMARY KEY,
    section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    activity_title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    difficulty_level ENUM('Beginner', 'Intermediate', 'Upper-Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    estimated_duration INT NOT NULL DEFAULT 30,
    recommended_band_level DECIMAL(2,1) NOT NULL DEFAULT 6.5,
    learning_resource_id INT NULL,
    INDEX idx_activities_section_diff (section, difficulty_level),
    CONSTRAINT fk_activities_resource FOREIGN KEY (learning_resource_id) REFERENCES resources(resource_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS study_plans (
    plan_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    target_band DECIMAL(2,1) NOT NULL,
    weakest_section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    proficiency_level VARCHAR(40) NOT NULL,
    daily_study_hours DECIMAL(3,1) NOT NULL,
    exam_date DATE NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_plans_user_active (user_id, is_active),
    CONSTRAINT fk_plans_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS study_plan_tasks (
    task_id INT AUTO_INCREMENT PRIMARY KEY,
    plan_id INT NULL,
    user_id INT NOT NULL,
    activity_id INT NULL,
    section ENUM('Listening', 'Reading', 'Writing', 'Speaking') NOT NULL,
    title VARCHAR(220) NOT NULL,
    description TEXT NULL,
    estimated_duration INT NOT NULL DEFAULT 30,
    due_date DATE NULL,
    is_completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at DATETIME NULL,
    INDEX idx_tasks_user_completed (user_id, is_completed),
    CONSTRAINT fk_tasks_plan FOREIGN KEY (plan_id) REFERENCES study_plans(plan_id) ON DELETE CASCADE,
    CONSTRAINT fk_tasks_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_tasks_activity FOREIGN KEY (activity_id) REFERENCES study_plan_activities(activity_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS vocabulary (
    vocabulary_id INT AUTO_INCREMENT PRIMARY KEY,
    word VARCHAR(100) NOT NULL,
    meaning TEXT NOT NULL,
    example_sentence TEXT NOT NULL,
    synonym VARCHAR(120) NOT NULL,
    topic VARCHAR(100) NOT NULL,
    difficulty_level ENUM('Beginner', 'Intermediate', 'Upper-Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    UNIQUE KEY uq_vocabulary_word (word),
    INDEX idx_vocab_topic_diff (topic, difficulty_level)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS vocabulary_bookmarks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    vocabulary_id INT NOT NULL,
    mastery_status ENUM('Learning', 'Mastered') NOT NULL DEFAULT 'Learning',
    saved_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_user_vocab (user_id, vocabulary_id),
    CONSTRAINT fk_vocab_bm_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_vocab_bm_word FOREIGN KEY (vocabulary_id) REFERENCES vocabulary(vocabulary_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS retention_reminders (
    reminder_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    admin_id INT NULL,
    message VARCHAR(300) NOT NULL,
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE,
    sent_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_reminders_student_resolved (student_id, is_resolved),
    CONSTRAINT fk_reminders_student FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_reminders_admin FOREIGN KEY (admin_id) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS student_progress (
    progress_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    section VARCHAR(30) NULL,
    summary VARCHAR(300) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_progress_user_date (user_id, created_at),
    CONSTRAINT fk_progress_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS site_settings (
    setting_key VARCHAR(80) PRIMARY KEY,
    setting_value VARCHAR(255) NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE OR REPLACE VIEW trending_resources_view AS
SELECT
    r.resource_id,
    r.title,
    r.category,
    r.topic,
    r.difficulty_level,
    r.resource_type,
    r.resource_url,
    r.estimated_duration,
    COUNT(b.bookmark_id) AS bookmark_count
FROM resources r
LEFT JOIN resource_bookmarks b ON r.resource_id = b.resource_id
GROUP BY
    r.resource_id, r.title, r.category, r.topic,
    r.difficulty_level, r.resource_type, r.resource_url, r.estimated_duration
ORDER BY bookmark_count DESC, r.resource_id ASC;

CREATE OR REPLACE VIEW stumble_rate_view AS
SELECT
    q.question_type,
    q.section,
    COUNT(pa.attempt_id) AS total_attempts,
    SUM(CASE WHEN pa.is_correct = 0 THEN 1 ELSE 0 END) AS incorrect_count,
    ROUND(
        CASE WHEN COUNT(pa.attempt_id) > 0
             THEN (SUM(CASE WHEN pa.is_correct = 0 THEN 1 ELSE 0 END) * 100.0) / COUNT(pa.attempt_id)
             ELSE 0
        END,
        1
    ) AS stumble_rate
FROM practice_questions q
JOIN practice_attempts pa ON q.question_id = pa.question_id
WHERE pa.is_correct IS NOT NULL
GROUP BY q.question_type, q.section
ORDER BY stumble_rate DESC;
