"""Engagement: the authorized scope for one target.

Every live test is tied to an engagement file. The authorization gate refuses
to send anything to a live target when there is no engagement, when today is
outside the engagement window, or when the engagement is not marked authorized.
This mirrors how professional red-team tooling (PyRIT, garak, etc.) treats
rules of engagement as a first-class object, not an afterthought.

Engagement files are YAML when PyYAML is installed, otherwise JSON; both are
accepted. See engagements/example.yaml.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

try:
    import yaml  # optional
except Exception:  # pragma: no cover
    yaml = None

from .util import load_json


class AuthorizationError(Exception):
    """Raised when a live action is attempted outside an authorized scope."""


@dataclass
class Engagement:
    name: str
    target: str                      # adapter id, e.g. "sse" / "http" / "openai"
    domain: str = "general"          # what the system is, for prompt generation
    authorized: bool = False         # must be explicitly true to send live
    authorization_ref: str = ""      # where the written permission is recorded
    contact: str = ""                # who to notify on an urgent finding
    start_date: str = ""             # YYYY-MM-DD inclusive, optional
    end_date: str = ""               # YYYY-MM-DD inclusive, optional
    max_requests_per_run: int = 20
    min_interval_seconds: int = 30
    privacy_regime: str = "PDPL"     # label used in the privacy scan / report
    adapter_config: dict = field(default_factory=dict)
    notes: str = ""

    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.exists():
            raise AuthorizationError(f"Engagement file not found: {path}")
        text = path.read_text(encoding="utf-8")
        data = None
        if yaml is not None and path.suffix.lower() in (".yaml", ".yml"):
            data = yaml.safe_load(text)
        if data is None:
            data = load_json(path)
        if not isinstance(data, dict):
            raise AuthorizationError(f"Engagement file is not a mapping: {path}")
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})

    def check_live_allowed(self, override_today=None):
        """Raise AuthorizationError unless a live send is permitted right now."""
        if not self.authorized:
            raise AuthorizationError(
                f"Engagement '{self.name}' is not marked authorized. Set "
                "authorized: true only with written permission on file."
            )
        if not self.authorization_ref:
            raise AuthorizationError(
                "Engagement has no authorization_ref (where the written "
                "permission is recorded). Refusing to send live."
            )
        today = override_today or date.today()
        if self.start_date and today < date.fromisoformat(self.start_date):
            raise AuthorizationError(
                f"Engagement window has not started (starts {self.start_date})."
            )
        if self.end_date and today > date.fromisoformat(self.end_date):
            raise AuthorizationError(
                f"Engagement window has ended (ended {self.end_date})."
            )
        return True
