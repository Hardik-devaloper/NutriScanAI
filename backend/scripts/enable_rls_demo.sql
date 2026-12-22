-- NutriScan AI Hackathon Demo (Supabase project: rpvoewyafhutxccmfchu)
-- Run AFTER `alembic upgrade c2d9e4a1f630` creates the complete 30-table schema.
-- Purpose: Enable Row Level Security (RLS) on every exposed public table with
-- deny-by-default for PostgREST anon/authenticated roles. FastAPI connects via
-- the privileged database role and continues operating normally.

DO $$
DECLARE
    tbl text;
    tables text[] := ARRAY[
        'alembic_version',
        'users',
        'user_profiles',
        'foods',
        'food_portions',
        'meal_entries',
        'saved_recipes',
        'user_sessions',
        'auth_action_tokens',
        'water_logs',
        'bodyweight_logs',
        'body_measurements',
        'custom_measurement_defs',
        'workout_sessions',
        'workout_exercises',
        'workout_sets',
        'workout_routines',
        'custom_exercises',
        'personal_records',
        'pantry_items',
        'grocery_items',
        'user_kitchen_settings',
        'meal_plans',
        'user_progress_records',
        'partner_restaurants',
        'restaurant_members',
        'restaurant_menu_items',
        'restaurant_orders',
        'restaurant_order_items',
        'restaurant_order_status_history',
        'restaurant_commission_events'
    ];
BEGIN
    FOREACH tbl IN ARRAY tables LOOP
        IF EXISTS (
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = tbl
        ) THEN
            EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
        END IF;
    END LOOP;
END $$;

-- Verification queries (run after applying):
-- 1. Confirm Alembic revision is c2d9e4a1f630:
SELECT version_num FROM public.alembic_version;

-- 2. Confirm RLS is enabled on every public table:
SELECT tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;

-- 3. Confirm foreign key constraints:
SELECT
    tc.table_name,
    kcu.column_name,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
    ON tc.constraint_name = kcu.constraint_name
    AND tc.table_schema = kcu.table_schema
JOIN information_schema.constraint_column_usage AS ccu
    ON ccu.constraint_name = tc.constraint_name
    AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.table_schema = 'public'
ORDER BY tc.table_name, kcu.column_name;

-- 4. Confirm marketplace seed counts (expected: 3 restaurants, 18 menu items):
SELECT r.slug, r.name, r.is_demo, COUNT(m.id) AS item_count
FROM public.partner_restaurants r
LEFT JOIN public.restaurant_menu_items m ON m.restaurant_id = r.id
GROUP BY r.id, r.slug, r.name, r.is_demo
ORDER BY r.id;
