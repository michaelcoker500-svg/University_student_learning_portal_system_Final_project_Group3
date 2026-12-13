CREATE TABLE uslp.qr_windows (
 class_session_id bigint PRIMARY KEY REFERENCES uslp.class_sessions,
 token_hash text UNIQUE NOT NULL, present_until timestamptz NOT NULL,
 expires_at timestamptz NOT NULL, closed_at timestamptz
);
CREATE TABLE uslp.qr_checkins (
 attendance_id bigint PRIMARY KEY REFERENCES uslp.attendance,
 checked_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
