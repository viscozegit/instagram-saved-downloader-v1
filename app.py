#!/usr/bin/env python3
"""
Instagram Saved Contents Downloader — Local Server
------------------------------------------------------
설치: pip3 install flask requests   (이미 설치됨)
실행: python3 app.py
브라우저: http://localhost:8080
"""

from flask import Flask, jsonify, request, send_file
import requests as http_req
import io
import zipfile
import json
from pathlib import Path
from datetime import datetime
import threading
import webbrowser
import traceback

app = Flask(__name__, static_folder=".")

SESSION_FILE = Path(".instagram_session.json")

# ─── Instagram API 설정 ──────────────────────────────────────
IG_API  = "https://i.instagram.com/api/v1"
APP_ID  = "936619743392459"

def _headers(sessionid: str, csrftoken: str = "") -> dict:
    return {
        "User-Agent": (
            "Instagram 275.0.0.27.98 Android (33/13; 420dpi; 1080x2400; "
            "samsung; SM-G991B; o1s; exynos2100; en_US; 458229258)"
        ),
        "X-IG-App-ID": APP_ID,
        "X-CSRFToken": csrftoken,
        "Cookie": f"sessionid={sessionid}; csrftoken={csrftoken}",
        "Accept": "*/*",
        "Accept-Language": "ko-KR,ko;q=0.9",
    }

# 메모리 상태
state: dict = {
    "sessionid": "",
    "csrftoken": "",
    "username": "",
    "user_id": "",
    "media_cache": {},   # pk -> media dict
}

# 기존 세션 로드
if SESSION_FILE.exists():
    try:
        saved = json.loads(SESSION_FILE.read_text())
        state["sessionid"] = saved.get("sessionid", "")
        state["csrftoken"] = saved.get("csrftoken", "")
        state["username"]  = saved.get("username", "")
        state["user_id"]   = saved.get("user_id", "")
        print(f"[세션] 기존 세션 로드: @{state['username']}")
    except Exception as e:
        print(f"[세션] 로드 실패: {e}")


# ─── 정적 파일 ──────────────────────────────────────────────
@app.route("/")
def index():
    return send_file("instagram-downloader.html")


# ─── 상태 확인 ──────────────────────────────────────────────
@app.route("/api/status")
def status():
    if state["sessionid"] and state["username"]:
        # 세션이 아직 유효한지 빠르게 확인
        ok = _verify_session(state["sessionid"], state["csrftoken"])
        if ok:
            return jsonify({"logged_in": True, "username": state["username"]})
        else:
            state["sessionid"] = ""
    return jsonify({"logged_in": False})


def _verify_session(sessionid: str, csrftoken: str = "") -> bool:
    try:
        r = http_req.get(
            f"{IG_API}/accounts/current_user/?edit=true",
            headers=_headers(sessionid, csrftoken),
            timeout=8,
        )
        return r.status_code == 200
    except Exception:
        return False


# ─── Session ID 로그인 ──────────────────────────────────────
@app.route("/api/login/session", methods=["POST"])
def login_by_session():
    data = request.json or {}
    sessionid = data.get("sessionid", "").strip()

    if not sessionid:
        return jsonify({"error": "Session ID를 입력해주세요"}), 400

    try:
        # csrftoken 추출 시도 (없어도 동작)
        csrftoken = ""
        r = http_req.get(
            f"{IG_API}/accounts/current_user/?edit=true",
            headers=_headers(sessionid),
            timeout=10,
        )
        if r.status_code != 200:
            return jsonify({"error": f"Session ID가 유효하지 않습니다 (HTTP {r.status_code})\n인스타그램에서 다시 복사해주세요"}), 401

        user_data = r.json().get("user", {})
        username  = user_data.get("username", "")
        user_id   = str(user_data.get("pk", ""))

        # csrftoken을 응답 쿠키에서 추출
        csrftoken = r.cookies.get("csrftoken", "")

        state["sessionid"] = sessionid
        state["csrftoken"] = csrftoken
        state["username"]  = username
        state["user_id"]   = user_id

        SESSION_FILE.write_text(json.dumps({
            "sessionid": sessionid,
            "csrftoken": csrftoken,
            "username":  username,
            "user_id":   user_id,
        }))

        return jsonify({"success": True, "username": username})

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"로그인 실패: {str(e)}"}), 500


# ─── 로그아웃 ────────────────────────────────────────────────
@app.route("/api/logout", methods=["POST"])
def logout():
    state["sessionid"] = ""
    state["username"]  = ""
    state["media_cache"] = {}
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
    return jsonify({"success": True})


# ─── 저장된 게시물 목록 ──────────────────────────────────────
@app.route("/api/saved")
def get_saved():
    sessionid = state["sessionid"]
    csrftoken = state["csrftoken"]
    if not sessionid:
        return jsonify({"error": "로그인이 필요합니다", "login_required": True}), 401

    try:
        all_items = []
        next_max_id = None

        while True:
            params = {}
            if next_max_id:
                params["max_id"] = next_max_id

            r = http_req.get(
                f"{IG_API}/feed/saved/",
                headers=_headers(sessionid, csrftoken),
                params=params,
                timeout=15,
            )

            if r.status_code == 401:
                return jsonify({"error": "세션이 만료되었습니다. 다시 로그인해주세요", "login_required": True}), 401
            if r.status_code != 200:
                return jsonify({"error": f"Instagram API 오류 (HTTP {r.status_code})"}), 500

            body = r.json()
            items = body.get("items", [])

            for item in items:
                media = item.get("media", item)
                serialized = _serialize_media(media)
                all_items.append(serialized)
                state["media_cache"][serialized["pk"]] = media

            if body.get("more_available") and body.get("next_max_id"):
                next_max_id = body["next_max_id"]
            else:
                break

        return jsonify({"posts": all_items, "total": len(all_items)})

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"게시물 로드 실패: {str(e)}"}), 500


def _best_image_url(media):
    candidates = (media.get("image_versions2") or {}).get("candidates") or []
    if candidates:
        candidates = sorted(candidates, key=lambda c: c.get("width", 0), reverse=True)
        return candidates[0].get("url")
    return None


def _best_video_url(media):
    versions = media.get("video_versions") or []
    if versions:
        versions = sorted(versions, key=lambda v: v.get("width", 0), reverse=True)
        return versions[0].get("url")
    return None


def _serialize_media(media: dict) -> dict:
    media_type = media.get("media_type", 1)  # 1=photo 2=video 8=carousel
    pk = str(media.get("pk") or media.get("id", ""))
    taken_at = media.get("taken_at")
    taken_at_iso = datetime.utcfromtimestamp(taken_at).isoformat() if taken_at else None

    thumbnail_url = _best_image_url(media)
    video_url     = _best_video_url(media)

    resources = []
    if media_type == 8:
        for r in (media.get("carousel_media") or []):
            resources.append({
                "pk": str(r.get("pk", "")),
                "media_type": r.get("media_type", 1),
                "thumbnail_url": _best_image_url(r),
                "video_url":     _best_video_url(r),
            })

    return {
        "pk":            pk,
        "media_type":    media_type,
        "taken_at":      taken_at_iso,
        "thumbnail_url": thumbnail_url,
        "video_url":     video_url,
        "resources":     resources,
        "resource_count": len(resources),
    }


# ─── ZIP 다운로드 ────────────────────────────────────────────
@app.route("/api/download", methods=["POST"])
def download_zip():
    data = request.json or {}
    pks  = [str(p) for p in data.get("pks", [])]

    if not pks:
        return jsonify({"error": "선택된 항목이 없습니다"}), 400

    sessionid = state["sessionid"]
    csrftoken = state["csrftoken"]
    cache     = state["media_cache"]

    buf = io.BytesIO()
    used: set = set()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        for pk in pks:
            media = cache.get(pk)
            if not media:
                print(f"[skip] {pk} not in cache")
                continue

            s = _serialize_media(media)
            date_str = s["taken_at"][:10].replace("-", "") if s["taken_at"] else "unknown"

            try:
                if s["media_type"] == 2:          # 영상
                    _zip_add(zf, used, sessionid, csrftoken, s["video_url"] or s["thumbnail_url"], f"{date_str}_{pk}.mp4")

                elif s["media_type"] == 8:        # 캐러셀
                    for j, r in enumerate(s["resources"], 1):
                        ext = "mp4" if r["media_type"] == 2 else "jpg"
                        url = r["video_url"] if r["media_type"] == 2 else r["thumbnail_url"]
                        _zip_add(zf, used, sessionid, csrftoken, url, f"{date_str}_{pk}_{j}.{ext}")

                else:                             # 이미지
                    _zip_add(zf, used, sessionid, csrftoken, s["thumbnail_url"], f"{date_str}_{pk}.jpg")

            except Exception as e:
                print(f"[download error] {pk}: {e}")

    buf.seek(0)
    today = datetime.now().strftime("%Y%m%d")
    return send_file(buf, as_attachment=True, download_name=f"instagram_saved_{today}.zip", mimetype="application/zip")


def _zip_add(zf, used, sessionid, csrftoken, url, name):
    if not url:
        return
    # 중복 파일명 방지
    base, ext = name.rsplit(".", 1)
    candidate = name
    i = 1
    while candidate in used:
        candidate = f"{base}_{i}.{ext}"
        i += 1
    used.add(candidate)

    content = _fetch(url, sessionid, csrftoken)
    zf.writestr(candidate, content)


def _fetch(url: str, sessionid: str = "", csrftoken: str = "", timeout: int = 30) -> bytes:
    r = http_req.get(url, headers=_headers(sessionid, csrftoken), timeout=timeout)
    r.raise_for_status()
    return r.content


# ─── 실행 ────────────────────────────────────────────────────
if __name__ == "__main__":
    port = 8080
    url  = f"http://localhost:{port}"
    print("=" * 55)
    print("  Instagram Saved Contents Downloader")
    print(f"  브라우저에서 {url} 을 열어주세요")
    print("=" * 55)
    threading.Timer(1.4, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
