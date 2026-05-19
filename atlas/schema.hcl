// BIS Locational Banking Statistics — PostgreSQL source schema.
// Apply with: atlas schema apply --env local

schema "public" {}

table "bis_series" {
  schema = schema.public

  column "id" {
    type    = uuid
    default = sql("gen_random_uuid()")
  }
  column "series_key" {
    type = varchar(200)
  }
  column "freq" {
    type = char(1)
  }
  column "freq_label" {
    type = text
  }
  column "measure" {
    type = varchar(5)
  }
  column "measure_label" {
    type = text
  }
  column "position" {
    type = varchar(5)
  }
  column "position_label" {
    type = text
  }
  column "instrument" {
    type = text
  }
  column "instrument_label" {
    type = text
  }
  column "denomination" {
    type = text
  }
  column "denomination_label" {
    type = text
  }
  column "currency_type" {
    type = varchar(5)
  }
  column "currency_type_label" {
    type = text
  }
  column "parent_country" {
    type = varchar(10)
  }
  column "parent_country_label" {
    type = text
  }
  column "rep_bank_type" {
    type = varchar(5)
  }
  column "rep_bank_type_label" {
    type = text
  }
  column "rep_country" {
    type = varchar(10)
  }
  column "rep_country_label" {
    type = text
  }
  column "cp_sector" {
    type = varchar(5)
  }
  column "cp_sector_label" {
    type = text
  }
  column "cp_country" {
    type = varchar(10)
  }
  column "cp_country_label" {
    type = text
  }
  column "pos_type" {
    type = varchar(5)
  }
  column "pos_type_label" {
    type = text
  }
  column "time_format" {
    type = varchar(10)
    null = true
  }
  column "time_format_label" {
    type = text
    null = true
  }
  column "collection" {
    type = varchar(5)
    null = true
  }
  column "collection_label" {
    type = text
    null = true
  }
  column "org_visibility" {
    type = varchar(5)
    null = true
  }
  column "org_visibility_label" {
    type = text
    null = true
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
  unique "uq_bis_series_key" {
    columns = [column.series_key]
  }
  index "idx_bis_series_rep_country" {
    columns = [column.rep_country]
  }
  index "idx_bis_series_updated_at" {
    columns = [column.updated_at]
  }
}

table "bis_observations" {
  schema = schema.public

  column "id" {
    type    = uuid
    default = sql("gen_random_uuid()")
  }
  column "series_id" {
    type = uuid
  }
  column "series_key" {
    type = text
  }
  column "period" {
    type = varchar(10)
  }
  column "period_year" {
    type = smallint
  }
  column "period_quarter" {
    type = smallint
  }
  column "period_date" {
    type = date
  }
  column "value" {
    type = numeric
    null = true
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
  unique "uq_bis_obs_series_period" {
    columns = [column.series_key, column.period]
  }
  foreign_key "fk_bis_obs_series" {
    columns     = [column.series_id]
    ref_columns = [table.bis_series.column.id]
    on_delete   = CASCADE
  }
  index "idx_bis_obs_series_id" {
    columns = [column.series_id]
  }
  index "idx_bis_obs_period_date" {
    columns = [column.period_date]
  }
  index "idx_bis_obs_updated_at" {
    columns = [column.updated_at]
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
