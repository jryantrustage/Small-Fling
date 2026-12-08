"""
Registry and orchestration for screen and setup classifiers.
Allows dynamic registration of general-purpose classifiers and coordinated fix actions.
"""

import asyncio
import time
from typing import Dict, List, Optional, Any
from .base import BaseClassifier, ClassifierContext, ClassificationResult, FixResult
from .editor_classifiers import (
    LightModeClassifier,
    EditModeClassifier,
    ViewModeClassifier,
    KeyboardOpenClassifier,
    ModalOverlayClassifier,
    MatrixAppOverlayClassifier,
    OcrDegradedClassifier,
    Line1StuckClassifier,
    TeamsMarkdownVisibleClassifier,
    EditorCursorFocusedClassifier,
    MarkdownFullScreenClassifier,
    PinCodeRequestedClassifier,
)


class ClassifierRegistry:
    def __init__(self):
        self._classifiers: Dict[str, BaseClassifier] = {}
        self._latest_results: List[ClassificationResult] = []
        self._auto_fix_enabled: bool = False
        self._is_fixing: bool = False
        self._last_fix_time: float = 0.0

        # Register default general-purpose classifiers
        self.register(PinCodeRequestedClassifier())
        self.register(KeyboardOpenClassifier())
        self.register(MarkdownFullScreenClassifier())
        self.register(EditModeClassifier())
        self.register(ViewModeClassifier())
        self.register(LightModeClassifier())
        self.register(ModalOverlayClassifier())
        self.register(MatrixAppOverlayClassifier())
        self.register(OcrDegradedClassifier())
        # Line1StuckClassifier is DAG-node specific, not general background
        self.register(TeamsMarkdownVisibleClassifier())
        self.register(EditorCursorFocusedClassifier())

    def register(self, classifier: BaseClassifier) -> None:
        """Register a new classifier."""
        self._classifiers[classifier.id] = classifier

    def unregister(self, classifier_id: str) -> None:
        """Unregister a classifier by ID."""
        self._classifiers.pop(classifier_id, None)

    def get_classifier(self, classifier_id: str) -> Optional[BaseClassifier]:
        return self._classifiers.get(classifier_id)

    def list_classifiers(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": c.id,
                "issue_description": c.issue_description,
                "fix_description": c.fix_description,
                "severity": c.severity,
            }
            for c in self._classifiers.values()
        ]

    @staticmethod
    def _is_dismissed(classifier_id: str, dismissed_set: set) -> bool:
        if classifier_id in dismissed_set or f"classifier_{classifier_id}" in dismissed_set:
            return True
        if classifier_id in ("view_mode", "edit_mode") and any(
            k in dismissed_set
            for k in ("edit_mode", "view_mode", "classifier_edit_mode", "classifier_view_mode")
        ):
            return True
        return False

    async def evaluate_all(self, context: ClassifierContext, target_ids: Optional[List[str]] = None) -> List[ClassificationResult]:
        """Run registered classifiers concurrently and return results."""
        # Decode PNG bytes into OpenCV BGR once off the event loop so classifiers don't decode 10x synchronously
        if context.image_cv is None and context.image_bytes:
            def _decode_once(raw_b: bytes):
                import cv2, numpy as np
                return cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
            try:
                context.image_cv = await asyncio.to_thread(_decode_once, context.image_bytes)
            except Exception:
                pass
        try:
            from services.state import dismissed_alignment_items
            dismissed_set = set(dismissed_alignment_items)
        except Exception:
            dismissed_set = set()

        async def _eval_one(c: BaseClassifier) -> ClassificationResult:
            if self._is_dismissed(c.id, dismissed_set):
                return ClassificationResult(
                    classifier_id=c.id,
                    issue_detected=False,
                    issue_name=c.issue_description,
                    fix_name=c.fix_description,
                    severity=c.severity,
                    details="Dismissed by user as false positive",
                    metadata={"dismissed": True},
                )
            try:
                return await c.detect(context)
            except Exception as e:
                return ClassificationResult(
                    classifier_id=c.id,
                    issue_detected=False,
                    issue_name=c.issue_description,
                    fix_name=c.fix_description,
                    severity=c.severity,
                    details=f"Detection error: {e}",
                    metadata={"detection_error": str(e)},
                )

        target_id_set = set(target_ids) if target_ids is not None else None
        selected = [c for c in self._classifiers.values() if target_id_set is None or c.id in target_id_set]
        # Avoid duplicate edit mode / view mode reports when evaluating all
        if target_id_set is None:
            has_edit_mode = any(c.id == "edit_mode" for c in selected)
            if has_edit_mode:
                selected = [c for c in selected if c.id != "view_mode"]

        results = await asyncio.gather(*[_eval_one(c) for c in selected])
        self._latest_results = list(results)
        return list(results)

    async def fix_classifier(self, classifier_id: str, context: ClassifierContext) -> FixResult:
        """Execute fix for a specific classifier."""
        c = self._classifiers.get(classifier_id)
        if not c:
            return FixResult(
                classifier_id=classifier_id,
                success=False,
                message=f"Classifier '{classifier_id}' not found.",
            )
        try:
            return await c.fix(context)
        except Exception as e:
            return FixResult(
                classifier_id=classifier_id,
                success=False,
                message=f"Fix error: {e}",
            )

    async def fix_all(self, context: ClassifierContext) -> List[FixResult]:
        """Execute fix actions for all detected issues in priority order."""
        if self._is_fixing:
            return []
        now = time.time()
        if now - self._last_fix_time < 3.0:
            return []
        self._is_fixing = True
        try:
            eval_results = await self.evaluate_all(context)
            fix_results: List[FixResult] = []
            # Priority order: solve PIN authentication prompt first, then close keyboard and maximize window so toolbar and layout are unobstructed, then edit mode, then view mode, then light mode
            priority = ["pin_code_requested", "modal_overlay", "keyboard_open", "markdown_fullscreen", "edit_mode", "view_mode", "light_mode"]
            sorted_detected = sorted(
                [r for r in eval_results if r.issue_detected],
                key=lambda r: priority.index(r.classifier_id) if r.classifier_id in priority else 99,
            )

            for res in sorted_detected:
                prev_target_coords = context.target_coordinates
                if res.target_coordinates is not None:
                    context.target_coordinates = res.target_coordinates
                try:
                    fix_res = await self.fix_classifier(res.classifier_id, context)
                finally:
                    context.target_coordinates = prev_target_coords
                fix_results.append(fix_res)
                # Allow display and input server to settle
                await asyncio.sleep(0.35)
                # Refresh external screenshot when a screen-changing remediation completes so subsequent fixes see live state
                if res.classifier_id in ("pin_code_requested", "modal_overlay", "keyboard_open", "markdown_fullscreen"):
                    try:
                        from services.adb_service import capture_external_screenshot
                        new_snap = await capture_external_screenshot(context.serial)
                        if new_snap:
                            context.image_bytes = new_snap
                            context.image_cv = None
                    except Exception:
                        pass

            self._last_fix_time = time.time()
            return fix_results
        finally:
            self._is_fixing = False

    def get_latest_issues(self) -> List[Dict[str, Any]]:
        """Return only active detected issues."""
        return [r.to_dict() for r in self._latest_results if r.issue_detected]

    def get_status_report(self) -> Dict[str, Any]:
        """Return summary of all classifiers and active issues."""
        issues = [r.to_dict() for r in self._latest_results if r.issue_detected]
        return {
            "has_issues": len(issues) > 0,
            "issue_count": len(issues),
            "issues": issues,
            "all_results": [r.to_dict() for r in self._latest_results],
            "registered_classifiers": self.list_classifiers(),
            "auto_fix_enabled": self._auto_fix_enabled,
        }


# Global registry instance
classifier_registry = ClassifierRegistry()
