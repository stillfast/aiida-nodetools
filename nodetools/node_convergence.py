"""
Convergence checking utilities for AiiDA computational workflows.
"""
import logging
from enum import Enum
from typing import List, Tuple, Dict, Optional


logger = logging.getLogger(__name__)


class ConvergenceStatus(Enum):
    """Convergence status enumeration"""
    CONVERGED = "converged"
    NOT_CONVERGED = "not_converged"
    UNKNOWN = "unknown"
    ERROR = "error"


def check_scf_convergence(lines: List[str]) -> Tuple[ConvergenceStatus, ConvergenceStatus]:
    """
    Check SCF calculation convergence status by scanning log file from the end.
    
    Args:
        lines: List of log file lines
        
    Returns:
        tuple: (electronic_status, ionic_status) - both are ConvergenceStatus enum values
    """
    ionic_status = ConvergenceStatus.UNKNOWN
    electronic_status = ConvergenceStatus.UNKNOWN
    
    ionic_check_done = False
    electronic_check_done = False
    
    for line in reversed(lines):
        if not ionic_check_done:
            if 'Relaxation is converged!' in line or 'ionic relaxation is converged' in line:
                ionic_status = ConvergenceStatus.CONVERGED
                ionic_check_done = True
            elif ('not converged' in line.lower() and 'ionic' in line.lower()) or \
                 'Lattice relaxation is not converged yet' in line:
                ionic_status = ConvergenceStatus.NOT_CONVERGED
                ionic_check_done = True
        
        if not electronic_check_done:
            if 'charge density convergence is achieved' in line or '#SCF IS CONVERGED#' in line:
                electronic_status = ConvergenceStatus.CONVERGED
                electronic_check_done = True
            elif 'convergence has not been achieved' in line or 'SCF IS NOT CONVERGED' in line:
                electronic_status = ConvergenceStatus.NOT_CONVERGED
                electronic_check_done = True
        
        if ionic_check_done and electronic_check_done:
            break
    
    return electronic_status, ionic_status


def _get_log_content(retrieved, filename: str) -> Optional[List[str]]:
    """
    Get log file content from retrieved folder, handling nested directory structures.
    
    Args:
        retrieved: AiiDA retrieved folder node
        filename: Name of the log file to read
        
    Returns:
        list or None: List of lines if successful, None otherwise
    """
    try:
        with retrieved.open(f'OUT.aiida/{filename}') as handle:
            return handle.read().split('\n')
    except Exception:
        return None


def check_convergence(node, calc_type=None) -> Dict[str, Optional[str]]:
    """
    Check convergence status of a calculation node.
    
    Supports both WorkChain and CalcJob nodes. For WorkChains, it searches through
    called nodes to find the actual calculation.
    
    Args:
        node: AiiDA Node object (WorkChainNode or CalcJobNode)
        calc_type: Optional calculation type hint
        
    Returns:
        dict: Dictionary with keys:
            - electronic: Electronic convergence status ('converged', 'not_converged', 'unknown', 'error')
            - ionic: Ionic convergence status ('converged', 'not_converged', 'unknown', 'error')
            - message: Error message if applicable
            
    Example:
        >>> from aiida.orm import load_node
        >>> from aiida_myfunction import check_convergence
        >>> 
        >>> node = load_node(12345)
        >>> result = check_convergence(node)
        >>> print(f"Electronic: {result['electronic']}, Ionic: {result['ionic']}")
    """
    node_type = type(node).__name__
    
    try:
        retrieved = node.outputs.retrieved
    except AttributeError:
        if 'WorkChain' not in node_type:
            return {'electronic': 'error', 'ionic': 'error', 'message': f'Node does not have retrieved output (type: {node_type})'}
        
        try:
            called_nodes = node.called
            if not called_nodes:
                return {'electronic': 'error', 'ionic': 'error', 'message': 'WorkChain has no called nodes'}
            
            for called_node in reversed(called_nodes):
                if 'CalcJob' in type(called_node).__name__ or 'Calculation' in type(called_node).__name__:
                    try:
                        retrieved = called_node.outputs.retrieved
                        break
                    except AttributeError:
                        continue
            else:
                return {'electronic': 'error', 'ionic': 'error', 'message': 'No CalcJob node with retrieved output found'}
        except AttributeError:
            return {'electronic': 'error', 'ionic': 'error', 'message': 'WorkChain has no called attribute'}
    
    for filename in ['running_scf.log', 'running_relax.log', 'running_cell-relax.log']:
        lines = _get_log_content(retrieved, filename)
        if lines is not None:
            electronic_status, ionic_status = check_scf_convergence(lines)
            return {
                'electronic': electronic_status.value,
                'ionic': ionic_status.value,
            }
    
    return {'electronic': 'error', 'ionic': 'error', 'message': 'No log file found'}


def is_converged(node, calc_type=None) -> Optional[bool]:
    """
    Convenience function to determine if calculation is converged.
    
    Priority: OPT/ionic > SCF/electronic > unknown
    
    Args:
        node: AiiDA Node object
        calc_type: Optional calculation type hint
        
    Returns:
        bool or None: True if converged, False if not converged, None if unknown/error
        
    Example:
        >>> from aiida.orm import load_node
        >>> from aiida_myfunction import is_converged
        >>> 
        >>> node = load_node(12345)
        >>> if is_converged(node):
        ...     print("Calculation converged!")
    """
    result = check_convergence(node, calc_type)
    electronic, ionic = result.get('electronic'), result.get('ionic')
    
    if 'error' in [electronic, ionic]:
        logger.error(f"Convergence check error: {result.get('message', 'Unknown error')}")
        return None
    
    if ionic != 'unknown':
        return ionic == 'converged'
    if electronic != 'unknown':
        return electronic == 'converged'
    
    logger.warning("No convergence information found (both SCF and OPT are unknown)")
    return None


def check_opt_convergence(lines: List[str]) -> ConvergenceStatus:
    """
    Check only OPT/ionic convergence status for backward compatibility.
    
    Args:
        lines: List of log file lines
        
    Returns:
        ConvergenceStatus: Ionic convergence status
    """
    _, ionic = check_scf_convergence(lines)
    return ionic
