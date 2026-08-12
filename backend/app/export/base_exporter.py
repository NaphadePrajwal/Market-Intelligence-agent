from abc import ABC, abstractmethod
from typing import Any, Dict
import os

class BaseExporter(ABC):
    """
    Abstract base class for all export formats.
    """
    
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    @abstractmethod
    def export(self, workflow_id: str, state: Any, custom_settings: Dict[str, Any] = None) -> str:
        """
        Export the workflow state to a specific format.
        
        Args:
            workflow_id: The ID of the workflow.
            state: The WorkflowState object containing the report, charts, etc.
            custom_settings: Optional dict for branding (colors, logos).
            
        Returns:
            The absolute path to the generated file.
        """
        pass
