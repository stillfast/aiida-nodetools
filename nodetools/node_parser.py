"""
Node information extraction and parsing utilities for AiiDA workflows.
"""
import re
import logging

logger = logging.getLogger(__name__)


def extract_node_info(node):
    """
    Extract detailed information from an AiiDA node, including energy, atom count, memory, and time.
    
    Args:
        node: AiiDA Node object
        
    Returns:
        dict: Dictionary containing extracted information with keys:
            - energy: Total energy in eV
            - memory: Memory usage in MB
            - time_cost: Total time in seconds
            - atom_num: Number of atoms
    """
    energy = 0.0
    memory = 0.0
    time_cost = 0.0
    atom_num = 0
    
    try:
        if hasattr(node.outputs, 'misc'):
            misc = node.outputs.misc.get_dict()
            energy = misc.get('total_energy', misc.get('energy', 0.0))
        
        if hasattr(node.inputs, 'abacus') and hasattr(node.inputs.abacus, 'structure'):
            input_stru = node.inputs.abacus.structure.get_ase()
            atom_num = len(input_stru)
        
        if hasattr(node.outputs, 'retrieved'):
            with node.outputs.retrieved.open('OUT.aiida/running_scf.log') as handle:
                lines = handle.readlines()
            
            for i, line in enumerate(lines):
                if 'MEMORY(MB)' in line:
                    if i + 1 < len(lines):
                        data_line = lines[i + 1]
                        parts = data_line.split()
                        if parts:
                            memory = float(parts[-1])
                    break
            
            for line in reversed(lines):
                time_match = re.search(r'Total\s+Time\s*:\s*(\d+)\s*h\s*(\d+)\s*mins\s*(\d+)\s*secs', line)
                if time_match:
                    hours = int(time_match.group(1))
                    minutes = int(time_match.group(2))
                    seconds = int(time_match.group(3))
                    time_cost = hours * 3600 + minutes * 60 + seconds
                    break
    except Exception as e:
        logger.error(f"Error extracting info for node {node.pk}: {e}")
    
    return {
        'energy': energy,
        'memory': memory,
        'time_cost': time_cost,
        'atom_num': atom_num
    }
