import pytest
import db
from services import state

@pytest.fixture(autouse=True)
def clean_test_remnants():
    """
    Automatic fixture that captures existing project state before any test
    and cleans up all created projects, frames, and calibration artifacts after each test,
    restoring the user's active project.
    """
    orig_active = db.get_active_project()
    orig_projects = db.get_projects()
    orig_project_ids = {p["id"] for p in orig_projects}
    orig_active_frame_ids = (
        {f["frame_id"] for f in db.get_frames(orig_active["id"], include_boxes=False)}
        if orig_active
        else set()
    )

    yield

    # Clean up any new projects created during test execution
    try:
        state.clear_deleted_bundle_suppression()
        current_projects = db.get_projects()
        for p in current_projects:
            if p["id"] not in orig_project_ids:
                db.delete_project(p["id"])

        # Remove any synthetic frames leaked into the pre-existing active project by tests
        if orig_active:
            cur_frames = db.get_frames(orig_active["id"], include_boxes=False)
            leaked_fids = [
                f["frame_id"]
                for f in cur_frames
                if f.get("frame_id") and f["frame_id"] not in orig_active_frame_ids
            ]
            if leaked_fids:
                with db.get_connection() as conn:
                    c = conn.cursor()
                    for lfid in leaked_fids:
                        c.execute(
                            "DELETE FROM frames WHERE project_id = ? AND frame_id = ?;",
                            (orig_active["id"], lfid),
                        )
                    conn.commit()
            db.activate_project(orig_active["id"])
    except Exception as e:
        print(f"[conftest] Project cleanup error: {e}")

    # Remove temporary test png files and calibration artifacts
    frames_dir = state.FRAMES_DIR
    if frames_dir.exists():
        for pattern in ("calib_*.png", "dag_node*.png", "test_synthetic_*.png", "temp_scan_*.png"):
            for f in frames_dir.glob(pattern):
                try:
                    f.unlink(missing_ok=True)
                except Exception:
                    pass
