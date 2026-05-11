"""
nodetools - AiiDA node querying, convergence checking, and workflow management utilities.

This package provides utilities for:
- Node querying and result handling
- Failed task dumping
- Node information extraction
- Convergence status checking
- Cell relaxation log parsing

Example:
    >>> from nodetools import query_nodes, check_convergence, is_converged
    >>> 
    >>> # Query nodes with filters
    >>> results = query_nodes({'process_type': {'like': '%WorkChain%'}})
    >>> 
    >>> # Check convergence status
    >>> status = check_convergence(node)
    >>> print(f"Electronic: {status['electronic']}, Ionic: {status['ionic']}")
"""

__version__ = "0.1.0"

from .node_parser import extract_node_info
from .node_dump import dump_failed_task
from .node_query import (
    query_nodes,
    query_and_save,
    collect_child_nodes_info
)
from .node_convergence import (
    check_convergence,
    is_converged,
    check_scf_convergence,
    check_opt_convergence,
    ConvergenceStatus
)
from .parse_cell_relax import parse_cell_relax_log

__all__ = [
    'extract_node_info',
    'dump_failed_task',
    'query_nodes',
    'query_and_save',
    'collect_child_nodes_info',
    'check_convergence',
    'is_converged',
    'check_scf_convergence',
    'check_opt_convergence',
    'ConvergenceStatus',
    'parse_cell_relax_log',
]
