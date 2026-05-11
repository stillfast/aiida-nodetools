"""
Failed task dumping utilities for AiiDA workflows.
"""
import logging
import shutil
import subprocess
import time
from pathlib import Path

logger = logging.getLogger(__name__)


def dump_failed_task(node, failed_folder, folder_name=None):
    """
    Export failed AiiDA task to a specified folder.
    
    This function dumps the complete task data including inputs and outputs
    using the verdi process dump command.
    
    Args:
        node: AiiDA Node object (typically a failed WorkChainNode or CalcJobNode)
        failed_folder: Path object or string - directory to save failed task data
        folder_name: Optional custom folder name. If None, uses format: {label}-{pk}-{exit_status}
        
    Returns:
        None
        
    Example:
        >>> from aiida.orm import load_node
        >>> from pathlib import Path
        >>> node = load_node(12345)
        >>> dump_failed_task(node, Path('./failed_tasks'))
    """
    exit_status = node.exit_status
    exit_message = node.exit_message or "N/A"
    label = node.process_label or "unknown"
    
    if not folder_name:
        folder_name = f"{label}-{node.pk}-{exit_status}"
    dump_folder = Path(failed_folder) / folder_name
    
    if dump_folder.exists():
        logger.info(f"Folder already exists, skipping dump: {dump_folder}")
        return
    
    dump_folder.mkdir(parents=True, exist_ok=True)
    logger.info(f"Dumping failed task to: {dump_folder}")
    
    try:
        result = subprocess.run(
            ["verdi", "process", "dump", str(node.pk), 
             "--path", str(dump_folder),
             "--include-inputs",
             "--include-outputs",
             "--overwrite"],
            capture_output=True,
            text=True,
            check=True
        )
        logger.info(f"Dump completed successfully")
        
        report_file = dump_folder / "process_report.txt"
        with open(report_file, "w", encoding="utf-8") as f:
            f.write(f"Process PK: {node.pk}\n")
            f.write(f"Process Label: {label}\n")
            f.write(f"Exit Status: {exit_status}\n")
            f.write(f"Exit Message: {exit_message}\n")
            f.write(f"Dump Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"\nVerdi Dump Output:\n{result.stdout}\n")
            if result.stderr:
                f.write(f"\nStderr:\n{result.stderr}\n")
                
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to dump task: {e}")
        logger.error(f"stderr: {e.stderr}")
        
        try:
            error_file = dump_folder / "dump_error.txt"
            with open(error_file, "w", encoding="utf-8") as f:
                f.write(f"Process PK: {node.pk}\n")
                f.write(f"Process Label: {label}\n")
                f.write(f"Exit Status: {exit_status}\n")
                f.write(f"Exit Message: {exit_message}\n")
                f.write(f"Error: {e}\n")
                f.write(f"Stderr: {e.stderr}\n")
        except Exception:
            pass
    except Exception as e:
        logger.error(f"Error during dump: {e}")
