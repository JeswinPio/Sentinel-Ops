"""Optional Langfuse tracing of each incident's LangGraph run (TRACING=langfuse plus LANGFUSE_* keys).

Off by default: traces carry alert text, which is untrusted and may be sensitive, to the Langfuse host.
"""

from functools import lru_cache

from app.config import get_settings


@lru_cache
def callbacks() -> tuple:
    s = get_settings()
    if s.tracing != "langfuse" or not (s.langfuse_public_key and s.langfuse_secret_key):
        return ()
    from langfuse import Langfuse
    from langfuse.langchain import CallbackHandler

    Langfuse(public_key=s.langfuse_public_key.get_secret_value(), secret_key=s.langfuse_secret_key.get_secret_value(),
             host=s.langfuse_host)
    return (CallbackHandler(),)
