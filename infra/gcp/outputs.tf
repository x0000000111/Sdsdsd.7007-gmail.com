output "network_name" {
  description = "Created VPC name."
  value       = google_compute_network.saada.name
}

output "subnetwork_name" {
  description = "Created private subnet name."
  value       = google_compute_subnetwork.saada.name
}

output "region" {
  description = "Region hosting the subnet."
  value       = google_compute_subnetwork.saada.region
}

output "internet_egress" {
  description = "Internet egress posture."
  value       = "DENY_ALL"
}
