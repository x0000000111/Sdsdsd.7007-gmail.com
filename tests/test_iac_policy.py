from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
GCP = ROOT / "infra" / "gcp"


def read(name: str) -> str:
    return (GCP / name).read_text(encoding="utf-8")


def test_vpc_is_custom_and_default_route_is_removed():
    main = read("main.tf")
    assert re.search(r"auto_create_subnetworks\s*=\s*false", main)
    assert re.search(r"delete_default_routes_on_create\s*=\s*true", main)


def test_subnet_does_not_enable_private_google_access():
    assert re.search(
        r"private_ip_google_access\s*=\s*false",
        read("main.tf"),
    )


def test_ingress_and_egress_are_explicitly_denied():
    main = read("main.tf")
    assert 'direction = "INGRESS"' in main
    assert 'direction = "EGRESS"' in main
    assert main.count('protocol = "all"') >= 2
    assert "deny_all_ingress" in main
    assert "deny_all_egress" in main


def test_project_id_has_no_implicit_default():
    variables = read("variables.tf")
    project_block = re.search(
        r'variable\s+"project_id"\s*\{(.*?)\n\}',
        variables,
        flags=re.DOTALL,
    )
    assert project_block, "project_id variable must exist"
    assert not re.search(r"^\s*default\s*=", project_block.group(1), re.MULTILINE)


def test_module_does_not_define_public_compute_or_network_egress_services():
    main = read("main.tf")
    forbidden = (
        "google_compute_instance",
        "google_compute_address",
        "google_compute_router",
        "google_compute_router_nat",
        "google_compute_forwarding_rule",
        "google_compute_vpn_tunnel",
        "google_compute_network_peering",
    )
    for resource_type in forbidden:
        assert not re.search(
            rf'resource\s+"{re.escape(resource_type)}"\s+"',
            main,
        ), f"Forbidden resource declared: {resource_type}"


def test_network_and_subnet_have_destroy_protection():
    main = read("main.tf")
    assert main.count("prevent_destroy = true") >= 2
