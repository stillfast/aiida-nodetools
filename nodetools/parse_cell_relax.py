"""
Cell relaxation log parsing utilities for AiiDA workflows.
"""
import re
import numpy as np


def parse_cell_relax_log(node):
    """
    Parse cell-relax calculation log files to extract ionic step data.
    
    Args:
        node: AiiDA WorkChainNode or Node with called attribute
        
    Returns:
        dict or None: Dictionary containing:
            - lattice_constants: numpy array of lattice constants
            - energies: numpy array of energies in eV
            - pressures: numpy array of pressures in kbar
            - ion_steps: list of ionic step numbers
            - num_steps: total number of steps
            Returns None if parsing fails or no data found
            
    Example:
        >>> from aiida.orm import load_node
        >>> from aiida_myfunction import parse_cell_relax_log
        >>> 
        >>> node = load_node(12345)
        >>> data = parse_cell_relax_log(node)
        >>> if data:
        ...     print(f"Optimal lattice constant: {data['lattice_constants'][-1]}")
        ...     print(f"Minimum energy: {min(data['energies'])}")
    """
    try:
        children_node = node.called
        calc_node = children_node[-1]
        retrieved = calc_node.outputs.retrieved
    except (AttributeError, IndexError) as e:
        return None
    
    log_file = None
    for filename in ['running_cell-relax.log', 'running_relax.log', 'running_scf.log']:
        try:
            with retrieved.open(f'OUT.aiidae/{filename}') as handle:
                content = handle.read()
                lines = content.split('\n')
                log_file = filename
                break
        except Exception:
            try:
                with retrieved.open(f'OUT.aiida/{filename}') as handle:
                    content = handle.read()
                    lines = content.split('\n')
                    log_file = filename
                    break
            except Exception:
                continue
    
    if log_file is None:
        return None
    
    lattice_pattern = re.compile(r'LATTICE\s+CONSTANT\s+A\s*=\s*([\d.]+)')
    energy_pattern = re.compile(r'final etot is\s+([-\d.e]+)\s+eV')
    pressure_pattern = re.compile(r'TOTAL-PRESSURE:\s+([-\d.e]+)\s+KBAR')
    
    lattice_constants = []
    energies = []
    pressures = []
    
    for line in lines:
        lattice_match = lattice_pattern.search(line)
        if lattice_match:
            lattice_constants.append(float(lattice_match.group(1)))
        
        energy_match = energy_pattern.search(line)
        if energy_match:
            energies.append(float(energy_match.group(1)))
        
        pressure_match = pressure_pattern.search(line)
        if pressure_match:
            pressures.append(float(pressure_match.group(1)))
    
    if not lattice_constants:
        return None
    
    min_len = min(len(lattice_constants), len(energies), len(pressures))
    lattice_constants = lattice_constants[:min_len]
    energies = energies[:min_len] if energies else [None] * min_len
    pressures = pressures[:min_len] if pressures else [None] * min_len
    ion_steps = list(range(1, min_len + 1))
    
    return {
        'lattice_constants': np.array(lattice_constants),
        'energies': np.array(energies),
        'pressures': np.array(pressures),
        'ion_steps': ion_steps,
        'num_steps': min_len,
    }
