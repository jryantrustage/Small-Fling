from pathlib import Path
from fastapi.testclient import TestClient

import db
import main
from routers import frames_document as fd
from services import state


def test_purge_frames_is_strictly_scoped_to_active_project(tmp_path, monkeypatch):
    """
    Regression test: POST /api/frames/purge MUST ONLY delete PNGs and thumbnails
    belonging to the currently active project, and MUST NEVER wipe PNGs, thumbnails,
    or p0_map_*.png files belonging to other projects.
    """
    frames_dir = tmp_path / "frames"
    thumbs_dir = tmp_path / "thumbnails"
    frames_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "STORAGE_FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(db, "ALL_FRAMES_DIRS", [frames_dir, thumbs_dir])
    monkeypatch.setattr(fd, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(fd.config, "FRAMES_DIR", frames_dir)

    proj_a = db.create_project("Protected_Project_A", target_total_lines=100)
    proj_b = db.create_project("Disposable_Project_B", target_total_lines=100)
    pid_a, pid_b = proj_a["id"], proj_b["id"]

    # Create frame PNGs + thumbnails for Project A, Project B, and a shared map capture
    fid_a = "frame_00001_00020_protected_a"
    fid_b = "frame_00001_00020_disposable_b"
    png_a = frames_dir / f"{fid_a}.png"
    png_b = frames_dir / f"{fid_b}.png"
    map_png = frames_dir / "p0_map_insuranceapp_impact_map_md_pg1.png"
    thumb_a = thumbs_dir / f"{fid_a}_384x216.webp"
    thumb_b = thumbs_dir / f"{fid_b}_384x216.webp"

    for p in (png_a, png_b, map_png, thumb_a, thumb_b):
        p.write_bytes(b"fake-image-bytes")

    db.save_frame(pid_a, fid_a, png_a.name, 1, 20, 1, status="captured")
    db.save_frame(pid_b, fid_b, png_b.name, 1, 20, 1, status="captured")

    # Make Project B active and call POST /api/frames/purge
    db.activate_project(pid_b)
    state.current_project_id = pid_b
    state.captured_frames.clear()
    state.captured_frames[fid_b] = {"frame_id": fid_b, "project_id": pid_b, "filename": png_b.name}

    client = TestClient(main.app)
    res = client.post("/api/frames/purge")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "success"
    assert body["purged_count"] == 1

    # Project B's PNG, thumbnail, and DB rows MUST be purged
    assert not png_b.exists(), "Active project B frame PNG should be deleted"
    assert not thumb_b.exists(), "Active project B thumbnail should be deleted"
    assert db.get_frames(pid_b) == []

    # Project A's PNG, thumbnail, DB rows, and p0_map PNG MUST survive intact!
    assert png_a.exists(), "Other project A frame PNG must NEVER be deleted by purge"
    assert thumb_a.exists(), "Other project A thumbnail must NEVER be deleted by purge"
    assert map_png.exists(), "Bundle _map.md PNG must NEVER be deleted by purge"
    assert len(db.get_frames(pid_a)) == 1


def test_frame_image_availability_and_disk_thumbnail_fallback(tmp_path, monkeypatch):
    """
    Verifies:
    1. GET /api/frames annotates `image_available=True` for frames present on disk and `False`
       for frames whose PNG is missing from `server/storage/frames/`.
    2. GET /api/frames/{frame_id}/image falls back cleanly to a cached disk thumbnail (HTTP 200
       with `X-Small-Fling-Image-Fallback: disk_thumbnail`) when the source PNG is missing,
       returning HTTP 404 only when neither PNG nor thumbnail exists.
    """
    frames_dir = tmp_path / "frames"
    thumbs_dir = tmp_path / "thumbnails"
    frames_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "STORAGE_FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(db, "ALL_FRAMES_DIRS", [frames_dir, thumbs_dir])
    monkeypatch.setattr(fd, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(fd.config, "FRAMES_DIR", frames_dir)
    fd._FRAMES_LIST_JSON_CACHE["key"] = None

    proj = db.create_project("Fallback_Visibility_Test", target_total_lines=100)
    pid = proj["id"]

    fid_ok = "frame_00001_00020_disk_ok"
    fid_thumb_only = "frame_00021_00040_thumb_only"
    fid_gone = "frame_00041_00060_missing_all"

    (frames_dir / f"{fid_ok}.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    (thumbs_dir / f"{fid_thumb_only}_384x216.webp").write_bytes(b"RIFF\x20\x00\x00\x00WEBPVP8 " + b"0" * 24)

    db.save_frame(pid, fid_ok, f"{fid_ok}.png", 1, 20, 1, status="captured")
    db.save_frame(pid, fid_thumb_only, f"{fid_thumb_only}.png", 21, 40, 2, status="captured")
    db.save_frame(pid, fid_gone, f"{fid_gone}.png", 41, 60, 3, status="captured")
    db.activate_project(pid)
    state.current_project_id = pid

    client = TestClient(main.app)
    r_list = client.get("/api/frames?include_boxes=false")
    assert r_list.status_code == 200
    by_id = {f["frame_id"]: f for f in r_list.json()}
    assert by_id[fid_ok]["image_available"] is True
    assert by_id[fid_thumb_only]["image_available"] is False
    assert by_id[fid_gone]["image_available"] is False

    # Missing PNG with cached disk thumbnail -> HTTP 200 fallback with header!
    r_fb = client.get(f"/api/frames/{fid_thumb_only}/image")
    assert r_fb.status_code == 200
    assert r_fb.headers.get("x-small-fling-image-fallback") == "disk_thumbnail"
    assert r_fb.headers.get("content-type") == "image/webp"

    # Missing both PNG and thumbnail -> HTTP 404
    r_404 = client.get(f"/api/frames/{fid_gone}/image")
    assert r_404.status_code == 404

