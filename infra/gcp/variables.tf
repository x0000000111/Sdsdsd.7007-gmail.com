variable "project_id" {
  description = "Existing, explicitly selected Google Cloud project ID. No default is intentional."
  type        = string
  nullable    = false

  validation {
    condition     = length(trimspace(var.project_id)) > 5
    error_message = "project_id must be an explicitly supplied Google Cloud project ID."
  }
}

variable "region" {
  description = "Region for the private subnet."
  type        = string
  default     = "us-central1"
}

variable "network_name" {
  description = "Name of the isolated SAADA VPC."
  type        = string
  default     = "saada-ssi-private"
}

variable "subnet_name" {
  description = "Name of the isolated SAADA subnet."
  type        = string
  default     = "saada-ssi-private-subnet"
}

variable "subnet_cidr" {
  description = "Private IPv4 range reserved for SAADA."
  type        = string
  default     = "10.240.0.0/20"
}
