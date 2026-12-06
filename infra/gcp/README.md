# SAADA SSI — Google Cloud network baseline

This is an **unapplied infrastructure template**. It does not create or modify cloud resources until an operator initializes the provider, reviews a plan, and explicitly applies it.

## Security baseline

- Custom-mode VPC; no automatically created subnets.
- Remove the default internet route when the VPC is created.
- One private IPv4 subnet; Private Google Access is disabled.
- Explicit deny-all ingress and egress firewall rules.
- No VM instances, external IP addresses, Cloud NAT, VPN, peering, load balancers, DNS forwarding, or service accounts are provisioned.
- No IAM, billing, organization policy, or data-sync configuration is changed.
- Network and subnet have Terraform lifecycle protection against accidental destruction.

## Important operational consequences

This is an intentionally restrictive baseline. Deny-all egress also blocks private service-to-service traffic and ordinary access to Google APIs. Do not add exceptions casually. Any later exception should name exact source, destination, protocol, port, owner, purpose, and expiry, and should be tested separately.

A VPC firewall does not by itself prove that the whole cloud project is isolated. Before any workload is added, separately review project-level routes, Shared VPC, peering, VPN/Interconnect, Private Service Connect, DNS, organization policies, IAM, and any pre-existing resources.

No public IP is created by this template because it creates no compute instances. Enforce the no-external-IP rule again at the organization/folder/project policy layer before creating workloads.

## Zero-cost guardrail

The template creates no resources now. If applied later, VPC networks, subnets, and firewall rules generally have no direct hourly charge, but workloads, logging, storage, IP addresses, data processing, and other services may incur charges. A zero-cost guarantee cannot be inferred from this template. Check the current pricing and project billing state before applying anything.

## Safe review sequence

Run locally in a trusted environment after installing a reviewed, pinned OpenTofu release and Google provider:

```sh
tofu fmt -check
tofu init -backend=false
tofu validate
tofu plan -out=saada-network.plan
tofu show -no-color saada-network.plan
```

Do not apply as part of CI. Do not upload state, plan files, credentials, ADC files, or service-account keys to Git. Keep state encrypted and access-restricted. Do not run init/plan while offline if provider binaries are not already available.

## Required manual review before any apply

1. Confirm the exact project ID and region.
2. Inspect existing routes and network resources to avoid collisions or unintended impact.
3. Verify the plan contains only the intended VPC, subnet, and two deny rules.
4. Verify no IAM, billing, compute, NAT, public IP, or data movement changes appear.
5. Estimate all possible costs and confirm the project billing configuration.
6. Apply only after a separate, specific authorization for that exact plan.

The root module deliberately has no default project ID. It cannot target a project accidentally through a hard-coded identifier.
