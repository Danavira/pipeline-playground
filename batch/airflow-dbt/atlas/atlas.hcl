env "local" {
  src = "file://schema.hcl"
  url = getenv("ATLAS_PG_URL")
  dev = getenv("ATLAS_DEV_URL")
}
