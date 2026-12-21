// BeMe — PostgreSQL source schema.
// Apply with: atlas schema apply --env local

schema "public" {}

table "users" {
  schema = schema.public

  column "id" {
    type = text
  }
  column "email" {
    type = text
  }
  column "is_premium" {
    type    = boolean
    default = false
  }
  column "created_at" {
    type    = timestamptz
    default = sql("NOW()")
  }
  column "updated_at" {
    type    = timestamptz
    default = sql("NOW()")
  }

  primary_key {
    columns = [column.id]
  }
  unique "uq_users_email" {
    columns = [column.email]
  }
  index "idx_users_updated_at" {
    columns = [column.updated_at]
  }
}

table "personas" {
  schema = schema.public

  column "id" {
    type = text
  }
  column "name" {
    type = text
  }
  column "category" {
    type = text
  }
  column "system_prompt" {
    type = text
  }
  column "base_template_modifiers" {
    type = text
    null = true
  }
  column "is_active" {
    type    = boolean
    default = true
  }
  column "created_at" {
    type    = timestamptz
    default = sql("NOW()")
  }
  column "updated_at" {
    type    = timestamptz
    default = sql("NOW()")
  }

  primary_key {
    columns = [column.id]
  }
  index "idx_personas_updated_at" {
    columns = [column.updated_at]
  }
}

table "generated_tasks" {
  schema = schema.public

  column "id" {
    type = int
    default = sql("nextval('generated_tasks_id_seq')")
  }
  column "persona_id" {
    type = text
  }
  column "day_number" {
    type = int
  }
  column "title" {
    type = text
  }
  column "description" {
    type = text
  }
  column "created_at" {
    type    = timestamptz
    default = sql("NOW()")
  }

  primary_key {
    columns = [column.id]
  }
  unique "uq_generated_tasks_persona_day" {
    columns = [column.persona_id, column.day_number]
  }
  foreign_key "fk_generated_tasks_persona" {
    columns     = [column.persona_id]
    ref_columns = [table.personas.column.id]
    on_delete   = CASCADE
  }
  index "idx_generated_tasks_created_at" {
    columns = [column.created_at]
  }
}

table "user_activity" {
  schema = schema.public

  column "id" {
    type = int
    default = sql("nextval('user_activity_id_seq')")
  }
  column "user_id" {
    type = text
  }
  column "persona_id" {
    type = text
  }
  column "day_number" {
    type = int
  }
  column "completed_at" {
    type    = timestamptz
    default = sql("NOW()")
  }

  primary_key {
    columns = [column.id]
  }
  foreign_key "fk_user_activity_user" {
    columns     = [column.user_id]
    ref_columns = [table.users.column.id]
    on_delete   = CASCADE
  }
  foreign_key "fk_user_activity_persona" {
    columns     = [column.persona_id]
    ref_columns = [table.personas.column.id]
    on_delete   = CASCADE
  }
  index "idx_user_activity_completed_at" {
    columns = [column.completed_at]
  }
  index "idx_user_activity_user_id" {
    columns = [column.user_id]
  }
}

// Tracks the high-watermark for each table's incremental bronze extraction.
table "_elt_watermarks" {
  schema = schema.public

  column "table_name" {
    type = text
  }
  column "last_extracted_at" {
    type    = timestamptz
    default = sql("'1970-01-01 00:00:00+00'::timestamptz")
  }

  primary_key {
    columns = [column.table_name]
  }
}
