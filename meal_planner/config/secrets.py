"""Secure secret loading via Google Cloud Secret Manager with local .env fallback."""

import os

from dotenv import load_dotenv

load_dotenv()


def get_secret(secret_id: str, env_fallback: str | None = None) -> str:
    """Fetch a secret from GCP Secret Manager or fall back to an environment variable.

    Args:
        secret_id: Secret Manager secret name (e.g. "gemini-api-key").
        env_fallback: Environment variable name used when Secret Manager is disabled.

    Returns:
        The secret string value.

    Raises:
        RuntimeError: If neither Secret Manager nor the fallback env var provides a value.
    """
    use_sm = os.getenv("USE_SECRET_MANAGER", "false").lower() == "true"
    if use_sm:
        project_id = os.getenv("GCP_PROJECT_ID", "").strip()
        if not project_id:
            raise RuntimeError(
                "GCP_PROJECT_ID must be set when USE_SECRET_MANAGER=true."
            )
        from google.cloud import secretmanager

        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8").strip()

    if env_fallback:
        value = os.getenv(env_fallback, "").strip()
        if value:
            return value

    raise RuntimeError(
        f"Secret '{secret_id}' not configured. Set '{env_fallback}' in .env "
        "or enable USE_SECRET_MANAGER=true."
    )


def configure_runtime_credentials() -> None:
    """Ensure GOOGLE_API_KEY is populated when running without Vertex AI."""
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "FALSE").upper() == "TRUE"
    if not use_vertex and not os.getenv("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = get_secret(
            secret_id="gemini-api-key",
            env_fallback="GOOGLE_API_KEY",
        )
