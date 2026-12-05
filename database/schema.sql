CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','volunteer')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS survey_responses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  submitted_by INTEGER,
  age_group TEXT NOT NULL,
  gender TEXT,
  locality TEXT NOT NULL,
  chronic_awareness TEXT NOT NULL,
  exercise_frequency TEXT NOT NULL,
  dietary_habits TEXT NOT NULL,
  stress_management TEXT NOT NULL,
  sleep_habits TEXT NOT NULL,
  regular_checkups TEXT NOT NULL,
  bp_awareness TEXT NOT NULL,
  sugar_awareness TEXT NOT NULL,
  risk_factor_knowledge TEXT NOT NULL,
  observations TEXT,
  participation_confirmed INTEGER NOT NULL DEFAULT 0,
  is_demo INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (submitted_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS activity_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  action TEXT NOT NULL,
  details TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id)
);
