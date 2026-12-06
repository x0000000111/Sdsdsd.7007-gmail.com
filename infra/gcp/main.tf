provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_compute_network" "saada" {
  name                            = var.network_name
  project                         = var.project_id
  auto_create_subnetworks         = false
  routing_mode                    = "REGIONAL"
  delete_default_routes_on_create = true
  description                     = "SAADA SSI private network; default internet route removed at creation."

  lifecycle {
    prevent_destroy = true
  }
}

resource "google_compute_subnetwork" "saada" {
  name                     = var.subnet_name
  project                  = var.project_id
  region                   = var.region
  network                  = google_compute_network.saada.id
  ip_cidr_range            = var.subnet_cidr
  private_ip_google_access = false
  description              = "Private SAADA subnet. No public IP assignment is configured."

  lifecycle {
    prevent_destroy = true
  }
}

# Explicit deny rules override the implied allow-egress rule.
# These rules intentionally block ALL ingress and egress, including private
# east-west traffic. Add narrowly scoped exceptions only after a threat review.
resource "google_compute_firewall" "deny_all_ingress" {
  name      = "${var.network_name}-deny-all-ingress"
  project   = var.project_id
  network   = google_compute_network.saada.name
  direction = "INGRESS"
  priority  = 1000

  source_ranges = ["0.0.0.0/0", "::/0"]

  deny {
    protocol = "all"
  }

  description = "SAADA baseline: deny all inbound traffic."
}

resource "google_compute_firewall" "deny_all_egress" {
  name      = "${var.network_name}-deny-all-egress"
  project   = var.project_id
  network   = google_compute_network.saada.name
  direction = "EGRESS"
  priority  = 1000

  destination_ranges = ["0.0.0.0/0", "::/0"]

  deny {
    protocol = "all"
  }

  description = "SAADA baseline: deny all outbound traffic."
}
