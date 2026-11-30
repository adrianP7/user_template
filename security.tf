# Wzorzec sufiksu dla globalnie unikalnych nazw (storage account, Key Vault) w ćwiczeniach.
resource "random_string" "suffix" {
  length  = 6
  upper   = false
  special = false
}
