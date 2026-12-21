UPSERT_PERSONA = """
INSERT INTO personas (id, name, category, system_prompt, is_active, created_at, updated_at)
VALUES (%(id)s, %(name)s, %(category)s, %(system_prompt)s, true, NOW(), NOW())
ON CONFLICT (id) DO NOTHING
"""

INSERT_USER = """
INSERT INTO users (id, email, is_premium, created_at, updated_at)
VALUES (%(id)s, %(email)s, %(is_premium)s, %(created_at)s, %(updated_at)s)
ON CONFLICT (email) DO NOTHING
RETURNING id
"""

UPSERT_GENERATED_TASK = """
INSERT INTO generated_tasks (persona_id, day_number, title, description, created_at)
VALUES (%(persona_id)s, %(day_number)s, %(title)s, %(description)s, %(created_at)s)
ON CONFLICT (persona_id, day_number) DO NOTHING
"""

INSERT_ACTIVITY = """
INSERT INTO user_activity (user_id, persona_id, day_number, completed_at)
VALUES (%(user_id)s, %(persona_id)s, %(day_number)s, %(completed_at)s)
"""
