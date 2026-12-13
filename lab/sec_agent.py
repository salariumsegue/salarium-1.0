"""SEC fair-access identity.

SEC EDGAR rejects automated requests (HTTP 403) unless the User-Agent names the
requester and a contact email. A URL-only agent was the cause of the "provider
paused" status from September to December 2026. A repository secret named
SEC_USER_AGENT overrides the project contact already declared in
scripts/fetch_ai_buildout_data.py.
"""
import os
import re

PROJECT_CONTACT = "Salarium-1.0 research project ngillen@iu.edu"
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}")


def valid(agent: str) -> bool:
    return bool(_EMAIL.search(agent or ""))


def user_agent(env: str | None = None) -> str:
    agent = (os.getenv("SEC_USER_AGENT", "") if env is None else env).strip()
    return agent if valid(agent) else PROJECT_CONTACT
