-- ==========================================
-- 1. PEMBUATAN TABEL (DDL)
-- ==========================================

-- Tabel Paket Membership
CREATE TABLE membership_plans (
    plan_id SERIAL PRIMARY KEY,
    plan_name VARCHAR(50) NOT NULL,
    duration_months INT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    description TEXT
);

-- Tabel Personal Trainer
CREATE TABLE trainers (
    trainer_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    specialty VARCHAR(100),
    phone VARCHAR(20) UNIQUE,
    hire_date DATE DEFAULT CURRENT_DATE
);

-- Tabel Member Gym
CREATE TABLE members (
    member_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    phone VARCHAR(20),
    join_date DATE DEFAULT CURRENT_DATE,
    trainer_id INT REFERENCES trainers(trainer_id) ON DELETE SET NULL
);

-- Tabel Langganan / Pembayaran
CREATE TABLE subscriptions (
    subscription_id SERIAL PRIMARY KEY,
    member_id INT NOT NULL REFERENCES members(member_id) ON DELETE CASCADE,
    plan_id INT NOT NULL REFERENCES membership_plans(plan_id),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status VARCHAR(20) CHECK (status IN ('Active', 'Expired', 'Cancelled')) DEFAULT 'Active'
);

-- Tabel Kehadiran / Check-in
CREATE TABLE attendance (
    attendance_id SERIAL PRIMARY KEY,
    member_id INT NOT NULL REFERENCES members(member_id) ON DELETE CASCADE,
    check_in TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    check_out TIMESTAMP
);

-- ==========================================
-- 2. PENGISIAN SAMPLE DATA (DML)
-- ==========================================

-- Insert Paket Membership
INSERT INTO membership_plans (plan_name, duration_months, price, description) VALUES
('Bulanan Reguler', 1, 350000.00, 'Akses penuh alat gym selama 1 bulan'),
('Triwulan Hemat', 3, 950000.00, 'Akses penuh alat gym + gratis 1x sesi konsultasi PT'),
('Tahunan VIP', 12, 3200000.00, 'Akses penuh 24 jam + loker pribadi + handuk');

-- Insert Personal Trainers
INSERT INTO trainers (full_name, specialty, phone, hire_date) VALUES
('Rizky Pratama', 'Bodybuilding & Hypertrophy', '081234567890', '2024-01-15'),
('Sinta Maharani', 'Weight Loss & Cardio', '081298765432', '2024-06-01'),
('Dimas Anggara', 'Powerlifting & Strength', '081311223344', '2025-02-10');

-- Insert Members
INSERT INTO members (full_name, email, phone, join_date, trainer_id) VALUES
('Andi Wijaya', 'andi.w@email.com', '085611112222', '2026-01-10', 1),
('Budi Santoso', 'budi.s@email.com', '085633334444', '2026-02-05', NULL), -- Tanpa PT
('Citra Lestari', 'citra.l@email.com', '085655556666', '2026-03-01', 2),
('Dewi Kusuma', 'dewi.k@email.com', '085677778888', '2026-03-15', 3);

-- Insert Subscriptions
INSERT INTO subscriptions (member_id, plan_id, start_date, end_date, status) VALUES
(1, 3, '2026-01-10', '2027-01-10', 'Active'),
(2, 1, '2026-02-05', '2026-03-05', 'Expired'),
(2, 2, '2026-03-06', '2026-06-06', 'Active'),
(3, 2, '2026-03-01', '2026-06-01', 'Active'),
(4, 1, '2026-03-15', '2026-04-15', 'Active');

-- Insert Attendance
INSERT INTO attendance (member_id, check_in, check_out) VALUES
(1, '2026-04-10 07:30:00', '2026-04-10 09:00:00'),
(3, '2026-04-10 08:15:00', '2026-04-10 09:45:00'),
(2, '2026-04-10 17:00:00', '2026-04-10 18:30:00'),
(4, '2026-04-11 18:00:00', NULL); -- Masih di dalam gym