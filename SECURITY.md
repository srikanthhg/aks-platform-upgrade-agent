# Security policy

Do not open public issues containing credentials, tenant IDs, subscription IDs, cluster names, kubeconfig content, or exploit details. Report sensitive findings privately to the repository owner.

## Production requirements

- Microsoft Entra ID authentication and application-role authorization.
- Private API ingress where possible.
- Key Vault references for database secrets.
- TLS-enforced PostgreSQL connectivity.
- Least-privilege managed identity.
- `ALLOW_REAL_UPGRADES=false` until change approval and validation gates pass.
- Branch protection, dependency scanning, image scanning, and signed releases.

## Container supply-chain workflow

The `Container Supply Chain Security` workflow builds the backend, frontend, and worker images locally for pull requests and pushes to `main`. It does not push images or deploy workloads.

- Trivy scans each built image for OS and application-library vulnerabilities.
- Unfixed findings are excluded from the blocking gate; remaining HIGH and CRITICAL findings fail the workflow.
- A CycloneDX SBOM is generated for each image and uploaded as a 30-day workflow artifact.
- The worker image is built from the exact backend image produced in the same workflow run, matching the repository's runtime design.

Review scan findings before merging. Do not suppress a vulnerability solely to make CI green; document the rationale and compensating controls. Keep base images and pinned tool versions updated. Third-party GitHub Actions should be pinned to verified full commit SHAs as a repository hardening follow-up.

## Scope and safety

This workflow is build-and-scan only. It does not authenticate to Docker Hub or Azure, publish images, modify infrastructure, or deploy. Terraform remains the source of truth for Azure resources. Real AKS upgrades must remain disabled until disposable-cluster end-to-end validation and explicit operational approval are complete.
