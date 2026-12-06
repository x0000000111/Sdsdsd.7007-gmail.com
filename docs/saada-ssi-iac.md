# SAADA SSI Infrastructure as Code governance

## Desired state

The GCP network module under `infra/gcp` is a restrictive starting point, not a claim that a cloud environment already exists or is secure.

## Automation boundaries

Permitted to automate after local validation:
- Formatting and static configuration checks.
- Detection of drift by generating and reviewing plans.
- Repeated validation of the declared network baseline.

Not automated:
- Applying infrastructure plans.
- Creating or changing IAM bindings.
- Enabling APIs or billing.
- Creating workloads, external addresses, NAT, peering, tunnels, or public endpoints.
- Sending local user data to cloud services.
- Enabling synchronization or background agents.

## Drift handling

A detected difference must produce a report and a proposed plan. The system must not automatically "correct" drift by applying changes, because the difference may represent a legitimate emergency or a change made by an authorized operator.

## State and secrets

Terraform/OpenTofu state can contain sensitive infrastructure metadata. Keep it out of the public repository, encrypt it at rest, restrict access, and back it up. Never commit credentials, ADC files, private keys, state, plan output, or user datasets.

## Validation status

A successful static review of these files is not equivalent to provider validation, a cloud plan, a deployment, or a penetration test. No cloud resources have been created by adding these files to Git.
