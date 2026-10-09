# Security policy

## Supported versions

Until ELEA has its first versioned public release, security fixes are applied to the current development branch only. After versioned releases begin, this file should be updated with the supported release lines.

## Reporting a vulnerability

Please do **not** open a public GitHub issue for a suspected vulnerability, exposed credential, private dataset, or deployment secret.

If GitHub private vulnerability reporting is enabled for the repository, use **Security → Report a vulnerability**. Otherwise, contact the repository maintainers privately through the project/institutional contact channel published with the repository.

A useful report includes the affected component, reproducible steps, likely impact, and a minimal proof of concept with all real credentials and personal/private data removed.

## Deployment scope

The included Docker Compose stack is a **development/reference deployment**, not a hardened production topology. Production operators should additionally provide TLS, network isolation, a secrets manager, authenticated GraphDB administration, database backup/restore procedures, logging/monitoring, and deployment-specific authorization controls.

Never reuse the placeholder values from `.env.example` as real secrets.
