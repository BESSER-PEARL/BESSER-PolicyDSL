"""Web app generator package.

Important: keep imports here lightweight.

Tests and tooling frequently import submodules such as
``besser.generators.web_app.policy_validator``. Importing heavyweight generator
modules at package import time can accidentally pull optional dependencies that
aren't needed for validation (e.g., web editor integrations).
"""

from __future__ import annotations

from .llm_policy_adapter import LLMPolicyAdapter, OpenAICompatibleChatClient, load_openai_client_from_env
from .policy_validator import validate_policy, print_validation_report

__all__ = [
	"validate_policy",
	"print_validation_report",
	"LLMPolicyAdapter",
	"OpenAICompatibleChatClient",
	"load_openai_client_from_env",
	"WebAppGenerator",
]


try:
	from .web_app_generator import WebAppGenerator
except Exception:  # pragma: no cover
	# Optional dependencies for full web app generation may be missing in some
	# environments (e.g., minimal test venv). Keep the package importable.
	WebAppGenerator = None  # type: ignore[assignment]
