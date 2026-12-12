"""GitHub Gist 기반 Study Tracker 모바일 ↔ PC 클라우드 동기화."""
import datetime
import json
import os
import urllib.error
import urllib.request

GIST_FILENAME = "study_sync.json"
API_BASE = "https://api.github.com/gists"


def load_sync_config(path: str) -> dict:
    if not os.path.exists(path):
        return {"github_token": "", "gist_id": ""}
    try:
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return {
            "github_token": str(cfg.get("github_token", "")).strip(),
            "gist_id": str(cfg.get("gist_id", "")).strip(),
        }
    except Exception:
        return {"github_token": "", "gist_id": ""}


def save_sync_config(path: str, token: str, gist_id: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"github_token": token.strip(), "gist_id": gist_id.strip()}, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _gist_request(method: str, url: str, token: str, body: dict = None, timeout: float = 8.0) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token.strip()}",
        "User-Agent": "StudyTrackerSync/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    raw = None
    if body is not None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=raw, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="ignore")[:200]
        except Exception:
            pass
        raise RuntimeError(f"GitHub API {e.code}: {detail or e.reason}") from e


def create_gist(token: str, payload: dict) -> str:
    res = _gist_request("POST", API_BASE, token, {
        "description": "Study Tracker Cloud Sync Data",
        "public": False,
        "files": {GIST_FILENAME: {"content": json.dumps(payload, ensure_ascii=False, indent=2)}},
    })
    gid = str(res.get("id", "")).strip()
    if not gid:
        raise RuntimeError("Gist ID를 받지 못했습니다.")
    return gid


def fetch_gist(token: str, gist_id: str, timeout: float = 8.0) -> dict:
    res = _gist_request("GET", f"{API_BASE}/{gist_id.strip()}", token, timeout=timeout)
    files = res.get("files") or {}
    fobj = files.get(GIST_FILENAME)
    if not fobj:
        return {}
    content = fobj.get("content") or "{}"
    return json.loads(content)


def push_gist(token: str, gist_id: str, payload: dict, timeout: float = 8.0) -> None:
    _gist_request("PATCH", f"{API_BASE}/{gist_id.strip()}", token, {
        "files": {GIST_FILENAME: {"content": json.dumps(payload, ensure_ascii=False, indent=2)}},
    }, timeout=timeout)


def build_sync_payload(data: dict, summary: dict) -> dict:
    edits = dict(data.get("record_edits") or {})
    records_sec = {}
    for ds, rec in (data.get("records") or {}).items():
        if isinstance(rec, dict):
            sec = max(0, int(rec.get("seconds", 0)))
            if sec > 0:
                records_sec[str(ds)] = sec
    for ds in edits:  # 0으로 줄인 날짜도 보내야 상대가 따라 줄인다
        records_sec.setdefault(str(ds), 0)
    return {
        "version": 1,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "records": records_sec,
        "edits": edits,
        "summary": summary,
    }


def edit_stamp(edits, ds: str) -> int:
    """해당 날짜를 마지막으로 직접 수정한 시각(epoch ms). 없거나 깨졌으면 0."""
    try:
        return int(edits.get(ds, 0))
    except (AttributeError, TypeError, ValueError):
        return 0


def compute_record_diffs(local_records: dict, remote_payload: dict, local_edits: dict = None) -> list[tuple[str, int]]:
    """로컬에 반영할 (date_str, diff_seconds) 목록. 더 최근에 직접 수정한 쪽이 이기고(감소 가능), 같으면 큰 값."""
    remote_recs = remote_payload.get("records") if isinstance(remote_payload, dict) else None
    if not isinstance(remote_recs, dict):
        return []
    diffs = []
    for ds, r_val in remote_recs.items():
        try:
            r_sec = max(0, int(r_val))
        except (TypeError, ValueError):
            continue
        l_sec = max(0, int((local_records.get(ds) or {}).get("seconds", 0)))
        r_at, l_at = edit_stamp(remote_payload.get("edits"), ds), edit_stamp(local_edits, ds)
        if r_at > l_at or (r_at == l_at and r_sec > l_sec):
            diffs.append((str(ds), r_sec - l_sec))
    diffs.sort(key=lambda x: x[0])
    return diffs
