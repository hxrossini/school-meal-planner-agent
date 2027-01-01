# School Meal Planner Agent

A synthetic, multi-agent **ADK-Python** concierge that automates weekly Monday–Friday school lunchbox meal planning (ages 10–15) from what is already in your fridge and pantry, enforces school condiment guardrails, and produces a deterministic missing-ingredients grocery list.

## Architecture and Model Routing

- **`coordinator_agent`** (`gemini-4-hydrogen`) — Orchestrates the workflow and HITL pauses.
- **`pantry_inventory_agent`** (`gemini-4-hydrogen`) — Normalizes messy pantry input and deterministically diffs missing ingredients.
- **`kids_agent`** (`gemini-4-hydrogen`) — Reads and asynchronously updates anonymized kid profiles (`kid_profile_1`).
- **`weekly_meal_planner_agent`** (`gemini-helium`) — Solves the 5-day planning constraints (variety, expiring items, no repeats from last week).
- **`validator_agent`** (`gemini-4-hydrogen`) — Enforces school safety rules (blocks mayonnaise, mayo, mustard, ketchup, allergens, and repeats).

## Key Capabilities

- **Human-in-the-Loop (HITL):** Pauses on empty pantry confirmation and pauses before saving any finalized weekly plan.
- **Persistent State and Async Memory:** Stores anonymized kid profiles and past weekly plans in SQLite (with conversation history compaction and non-blocking async preference updates).
- **Observability and PII Redaction:** Structured JSON logs with Intent vs. Outcome capture, OpenTelemetry tracing, and automatic scrubbing of child names, school names, and street addresses.
- **Infrastructure and CI/CD:** Golden-dataset eval suite, Terraform IaC (Secret Manager, Firestore, Artifact Registry, least-privilege IAM), and GitHub Actions CI with `gitleaks` secret scanning.

## Quick Start

1. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   make install
   ```
2. Copy `.env.example` to `.env` and add your `GOOGLE_API_KEY`:
   ```bash
   cp .env.example .env
   ```
3. Run the agent with ADK:
   ```bash
   make run
   ```
   Or launch the ADK web UI:
   ```bash
   make web
   ```

## Testing, Evals, and Validation

```bash
make lint
make test
make eval
make tf-validate
```

## Infrastructure as Code (Terraform)

Provision the GCP resources (APIs, Service Account, Secret Manager, and Cloud Run):

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```