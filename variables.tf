variable "resource_group_name" {
  description = "Istniejąca RG kursanta (ustawiana przez TF_VAR_resource_group_name)."
  type        = string
}

# Nieużywana w aktywnych plikach, ale wymagana przez ćwiczenia (vm.tf.disabled, storage.tf.disabled).
variable "location" {
  description = "Region demo (ustawiany przez TF_VAR_location)."
  type        = string
  default     = "westeurope"
}
