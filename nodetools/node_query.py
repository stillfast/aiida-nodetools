"""
Node query and result handling utilities for AiiDA workflows.
"""
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union

from aiida.orm import QueryBuilder, Node

try:
    from .node_dump import dump_failed_task
    HAS_DUMP_SUPPORT = True
except ImportError:
    HAS_DUMP_SUPPORT = False
    logger = logging.getLogger(__name__)
    logger.warning("node_dump module not found, dump functionality will be disabled")

logger = logging.getLogger(__name__)


def collect_child_nodes_info(node, visited=None):
    """
    Recursively collect child node information including exit_code and exit_message,
    maintaining hierarchical structure.
    
    Args:
        node: Current node (should be a WorkChainNode)
        visited: Set of visited node UUIDs to avoid circular references
        
    Returns:
        list: Hierarchical list of child node information dictionaries
    """
    if visited is None:
        visited = set()
    
    node_class_name = node.__class__.__name__
    process_type = node.process_type.split(':')[1]
    children_list = []
    
    if node_class_name == 'CalcJobNode':
        node_uuid = str(node.uuid)
        result = {
            'pk': node.pk,
            'uuid': node_uuid,
            'exit_status': node.exit_status,
            'exit_message': node.exit_message,
            'process_type': process_type,
        }
        try:
            remote_folder_path = node.outputs.remote_folder.get_remote_path()
            result['remote_folder_path'] = remote_folder_path
        except Exception as e:
            logger.debug(f"Could not get remote_folder for node {node.pk}: {e}")
            result['remote_folder_path'] = None
        return result
    
    if node_class_name == 'CalcFunctionNode':
        return {
            'pk': node.pk,
            'uuid': str(node.uuid),
            'exit_status': node.exit_status,
            'exit_message': node.exit_message,
            'process_type': process_type,
        }
    
    try:
        children_nodes = node.called
        if children_nodes:
            for child in list(children_nodes):
                child_uuid = str(child.uuid)
                if child_uuid not in visited:
                    visited.add(child_uuid)
                    child_info = collect_child_nodes_info(child, visited)
                    if child_info is not None:
                        children_list.append(child_info)
    except Exception as e:
        logger.debug(f"Could not get children for node {node.pk}: {e}")
    
    result = {
        'pk': node.pk,
        'uuid': str(node.uuid),
        'exit_status': node.exit_status,
        'exit_message': node.exit_message,
        'process_type': process_type,
        'children': children_list
    }
    return result


def query_nodes(
    node_filter: Union[Dict, List[Dict]],
    extra_keys: Optional[List[str]] = None,
    json_dir: Optional[Path] = None,
    fail_dir: Optional[Path] = None,
    callback=None
) -> Dict:
    """
    Query AiiDA nodes and optionally save results to JSON files.
    
    This function queries nodes based on provided filters and handles both successful
    and failed nodes. Failed nodes can be automatically dumped using the dump_failed_task
    function.
    
    Args:
        node_filter: Filter criteria for node query. Can be:
            - A dictionary with filter conditions
            - A list of dictionaries (will be combined with AND logic)
        extra_keys: List of extra attribute keys to use as dictionary key composition
            (e.g., ['pseudo_family', 'structure_name'])
        json_dir: Directory to save successful node results as JSON files
        fail_dir: Directory to save failed node information and dump data
        callback: Optional callback function(node) to process each node individually
        
    Returns:
        dict: Dictionary with query results. Keys are composed from extra_keys or node PK.
              Failed nodes include child_nodes information and 'dumped': True if dump succeeded.
              
    Example:
        >>> from aiida.orm import QueryBuilder, Node
        >>> from pathlib import Path
        >>> 
        >>> # Simple query
        >>> filters = {'process_type': {'like': '%WorkChain%'}}
        >>> results = query_nodes(filters)
        >>> 
        >>> # Query with extra keys
        >>> filters = {'label': 'my_workchain'}
        >>> results = query_nodes(filters, extra_keys=['pseudo_family', 'structure_name'])
        >>> 
        >>> # Query and save results
        >>> results = query_nodes(
        ...     filters,
        ...     json_dir=Path('./results'),
        ...     fail_dir=Path('./failed'),
        ...     extra_keys=['structure_name']
        ... )
    """
    if isinstance(node_filter, list):
        if len(node_filter) == 1:
            node_filter = node_filter[0]
        else:
            node_filter = {'and': node_filter}
    
    if not isinstance(node_filter, dict):
        raise TypeError(f'Filters must be either a dictionary or list of dictionaries, got {type(node_filter)}')

    if extra_keys is None:
        extra_keys = []

    extra_keys = [k for k in extra_keys if k] if extra_keys else []

    json_dir = Path(json_dir) if json_dir else None
    fail_dir = Path(fail_dir) if fail_dir else None

    if json_dir:
        json_dir.mkdir(parents=True, exist_ok=True)
    if fail_dir:
        fail_dir.mkdir(parents=True, exist_ok=True)

    qb = QueryBuilder()
    qb.append(Node, filters=node_filter)

    result_dict = {}
    nodes = qb.all(flat=True)

    for node in nodes:
        extra_values = []
        for key in extra_keys:
            value = node.base.extras.all.get(key)
            extra_values.append(str(value) if value is not None else 'unknown')
            logger.debug(f"  {key}={value}")

        result_key = '_'.join(extra_values) if extra_values else f"node_{node.pk}"

        finished = node.is_finished_ok
        failed = node.is_failed
        exit_status = node.exit_status
        exit_message = node.exit_message
        process_state = node.process_state
        process_type = node.process_type.split(':')[1]
        if finished:
            logger.info(f"Node {result_key}: finished successfully")
            result_dict[result_key] = {
                'is_finished': finished,
                'uuid': str(node.uuid),
                'process_type': process_type
            }

        elif failed:
            logger.warning(f"Node {result_key}: failed (exit_status={exit_status})")
            if fail_dir:
                if HAS_DUMP_SUPPORT:
                    try:
                        logger.info(f"Starting dump of failed task {node.pk}...")
                        dump_failed_task(node, failed_folder=fail_dir)
                        logger.info(f"Dump completed for {result_key}")
                    except Exception as e:
                        logger.error(f"Failed to dump task {node.pk}: {e}")
                else:
                    logger.warning(f"Dump functionality not available")
            
            child_nodes_info = collect_child_nodes_info(node)
            child_nodes = child_nodes_info.get('children', []) if isinstance(child_nodes_info, dict) else child_nodes_info
            past_exit_status = result_dict.get(result_key, {}).get('exit_status', -1)
            if (past_exit_status != 0) or past_exit_status == -1:
                result_dict[result_key] = {
                    'is_finished': finished,
                    "pk": node.pk,
                    'uuid': str(node.uuid),
                    'exit_status': exit_status,
                    'exit_message': exit_message,
                    'process_type': process_type,
                    'child_nodes': child_nodes
                }

        if callback:
            try:
                callback(node)
            except Exception as e:
                logger.error(f"Callback error for node {node.pk}: {e}")

    if json_dir and result_dict:
        json_file = json_dir / 'query_result.json'
        try:
            with open(json_file, 'w') as f:
                json.dump(result_dict, f, indent=2)
            logger.info(f"Results saved to {json_file}")
        except Exception as e:
            logger.error(f"Failed to save results: {e}")

    return result_dict


def query_and_save(
    filters: Union[Dict, List[Dict]],
    json_path: Union[str, Path],
    extra_keys: Optional[List[str]] = None,
    fail_dir: Optional[Union[str, Path]] = None,
    **kwargs
) -> Dict:
    """
    Query nodes and save results with a simplified interface.
    
    This is a convenience wrapper around query_nodes that provides a simpler
    parameter interface for common use cases.
    
    Args:
        filters: Query filters, can be a dict or list of dicts
            (multiple filters will be combined with AND logic)
        json_path: Path to save JSON result file
        extra_keys: Keys to compose result dictionary key
        fail_dir: Directory to save failed node info
        **kwargs: Additional arguments passed to query_nodes
        
    Returns:
        dict: Query results dictionary
        
    Example:
        >>> from pathlib import Path
        >>> 
        >>> filters = {'label': 'my_calculation'}
        >>> results = query_and_save(
        ...     filters,
        ...     json_path=Path('./output/results.json'),
        ...     extra_keys=['structure_name'],
        ...     fail_dir=Path('./failed')
        ... )
    """
    json_path = Path(json_path)
    json_dir = json_path.parent
    json_filename = json_path.name

    result_dict = query_nodes(
        node_filter=filters,
        extra_keys=extra_keys,
        json_dir=json_dir,
        fail_dir=fail_dir,
        **kwargs
    )

    final_path = json_dir / json_filename
    if final_path.suffix != '.json':
        final_path = final_path.with_suffix('.json')

    with open(final_path, 'w') as f:
        json.dump(result_dict, f, indent=2)

    logger.info(f"Final results saved to {final_path}")

    return result_dict
