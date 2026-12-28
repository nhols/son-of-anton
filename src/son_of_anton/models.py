"""Builds the models the agents run on, with retries for the provider's passing failures."""

from google.genai.types import HttpRetryOptions
from pydantic_ai.models import Model, infer_model
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

# Rate limits, timeouts and server errors are retried by Google's own client: four tries in all,
# waiting about 1, 2 then 4 seconds. A clip is fetched once, so giving up loses it.
RETRIES = HttpRetryOptions(attempts=4, initial_delay=1.0, max_delay=8.0)


def build(name: str, *, base_url: str | None = None) -> Model:
    """A model from a name such as `google:gemini-3.1-flash-lite`."""
    provider, _, model = name.partition(":")
    if provider != "google":
        return infer_model(name)
    return GoogleModel(model, provider=GoogleProvider(retry_options=RETRIES, base_url=base_url))
