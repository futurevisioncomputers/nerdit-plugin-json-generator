"""The cloud writer's calls to articleAction with the drafts-only writer key (design 2026-12-01 §6.2).

The key comes from NERDIT_WRITER_KEY (a GitHub secret in the nightly job; the admin makes it under Articles ->
Schedule -> Cloud writer). It is sent as the X-Nerdit-Writer-Key header and never printed. The server lets it do two
things only: import-pack (a new claude draft, or one it imported itself) and writer-report.
"""
import json
import os
import urllib.error
import urllib.request

DEFAULT_FUNCTIONS = "https://us-central1-future-vision-skill-learning.cloudfunctions.net"
KEY_HEADER = "X-Nerdit-Writer-Key"


class WriterError(Exception):
    pass


def post(action: str, body: dict) -> dict:
    key = os.environ.get("NERDIT_WRITER_KEY", "").strip()
    if not key:
        raise WriterError("NERDIT_WRITER_KEY is not set")
    url = os.environ.get("NERDIT_FUNCTIONS_URL", "").strip().rstrip("/") or DEFAULT_FUNCTIONS
    req = urllib.request.Request(f"{url}/articleAction", data=json.dumps({"action": action, **body}, ensure_ascii=False).encode("utf-8"),
                                 method="POST", headers={"Content-Type": "application/json", KEY_HEADER: key})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8", "replace") or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(raw).get("error") or raw
        except ValueError:
            msg = raw
        raise WriterError(f"articleAction {e.code}: {str(msg)[:300]}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise WriterError(f"articleAction unreachable: {getattr(e, 'reason', e)}") from None
    except ValueError:
        raise WriterError("articleAction: the reply is not JSON") from None
