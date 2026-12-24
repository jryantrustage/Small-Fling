"""
DAG Nodes Package: Standalone, modular DAG node implementations, auto-discovery registry, and graph executor.
"""

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from dag_nodes.registry import (
    NodeRegistry,
    DagNodeRegistry,
    node_registry,
    dag_node_registry,
    CANONICAL_ALIASES,
)
from dag_nodes.executor import (
    DagGraphExecutor,
    GraphExecutor,
    dag_graph_executor,
    graph_executor,
)

from dag_nodes.markdown_file_change_node import MarkdownFileChangeNode
from dag_nodes.map_position_verify_node import MapPositionVerifyNode
from dag_nodes.init_end_node import InitEndNode
from dag_nodes.reset_home_node import ResetHomeNode
from dag_nodes.frame_acquire_node import FrameAcquireNode
from dag_nodes.part_gutter_align_node import PartGutterAlignNode
from dag_nodes.part_wrap_align_node import PartWrapAlignNode
from dag_nodes.part_gap_backtrack_node import PartGapBacktrackNode, GapBacktrackNode
from dag_nodes.local_ai_ocr_node import LocalAiOcrNode
from dag_nodes.frame_ocr_node import FrameOcrNode, GutterOcrNode
from dag_nodes.arrow_down_node import ArrowDownPagerNode, ArrowDownNode
from dag_nodes.verification_trigger_node import VerificationTriggerNode
from dag_nodes.document_assemble_node import DocumentAssembleNode
from dag_nodes.batch_frames_ocr_node import BatchFramesOcrNode
from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode
from dag_nodes.ast_compiler_validator_node import AstCompilerValidatorNode
from dag_nodes.sandbox_ide_node import SandboxIdeNode
from dag_nodes.troubleshooting_recovery_node import TroubleshootingRecoveryNode

__all__ = [
    # Base and Blackboard
    "BaseDagNode",
    "DagBlackboard",
    "NodeExecutionResult",
    # Registry
    "NodeRegistry",
    "DagNodeRegistry",
    "node_registry",
    "dag_node_registry",
    "CANONICAL_ALIASES",
    # Executor
    "DagGraphExecutor",
    "GraphExecutor",
    "dag_graph_executor",
    "graph_executor",
    # Node Classes
    "MarkdownFileChangeNode",
    "MapPositionVerifyNode",
    "InitEndNode",
    "ResetHomeNode",
    "FrameAcquireNode",
    "PartGutterAlignNode",
    "PartWrapAlignNode",
    "PartGapBacktrackNode",
    "GapBacktrackNode",
    "LocalAiOcrNode",
    "FrameOcrNode",
    "GutterOcrNode",
    "ArrowDownPagerNode",
    "ArrowDownNode",
    "VerificationTriggerNode",
    "DocumentAssembleNode",
    "BatchFramesOcrNode",
    "MarkdownTagParserNode",
    "AstCompilerValidatorNode",
    "SandboxIdeNode",
]
