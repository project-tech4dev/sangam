-- The funder pool worker's own user, so its automatic saves record who made them. Not staff in RLS; its
-- auth_user_id is its own id, which no Supabase sign-up can be given, and .invalid mail cannot be verified.
INSERT INTO users (id, email, display_name, auth_user_id)
VALUES ('00000000-0000-0000-0000-000000000002', 'funder-pool-worker@sangam.invalid', 'Funder pool worker',
        '00000000-0000-0000-0000-000000000002')
ON CONFLICT (id) DO NOTHING;
