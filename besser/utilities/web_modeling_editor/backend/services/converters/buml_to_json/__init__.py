"""
BUML to JSON conversion modules.

Optional converters are guarded so the backend starts even when the installed
BESSER version does not include every BUML metamodel.
"""

from .class_diagram_converter import class_buml_to_json, parse_buml_content
from .state_machine_converter import state_machine_to_json, state_machine_object_to_json
from .agent_diagram_converter import agent_buml_to_json, analyze_function_node
from .object_diagram_converter import object_buml_to_json
from .gui_diagram_converter import gui_buml_to_json, parse_gui_buml_content
from .project_converter import project_to_json, empty_model

try:
    from .quantum_diagram_converter import quantum_circuit_to_json, quantum_circuit_to_editor_json, quantum_buml_to_json
except ImportError:
    def quantum_circuit_to_json(m): return {}
    def quantum_circuit_to_editor_json(m): return {}
    def quantum_buml_to_json(m): return {}

try:
    from .nn_diagram_converter import nn_model_to_json, nn_buml_to_json
except ImportError:
    def nn_model_to_json(m): return {}
    def nn_buml_to_json(m): return {}

try:
    from .bpmn_diagram_converter import bpmn_object_to_json, bpmn_buml_to_json
except ImportError:
    def bpmn_object_to_json(m): return {}
    def bpmn_buml_to_json(m): return {}

try:
    from .kg_diagram_converter import kg_to_json, kg_buml_to_json
except ImportError:
    def kg_to_json(m): return {}
    def kg_buml_to_json(m): return {}

try:
    from .component_diagram_converter import component_object_to_json, component_buml_to_json
except ImportError:
    def component_object_to_json(m): return {}
    def component_buml_to_json(m): return {}

try:
    from .deployment_diagram_converter import deployment_object_to_json, deployment_buml_to_json
except ImportError:
    def deployment_object_to_json(m): return {}
    def deployment_buml_to_json(m): return {}

__all__ = [
    'class_buml_to_json',
    'parse_buml_content',
    'state_machine_to_json',
    'state_machine_object_to_json',
    'agent_buml_to_json',
    'analyze_function_node',
    'object_buml_to_json',
    'gui_buml_to_json',
    'parse_gui_buml_content',
    'project_to_json',
    'empty_model',
    'quantum_circuit_to_json',
    'quantum_circuit_to_editor_json',
    'quantum_buml_to_json',
    'nn_model_to_json',
    'nn_buml_to_json',
    'bpmn_object_to_json',
    'bpmn_buml_to_json',
    'kg_to_json',
    'kg_buml_to_json',
    'component_object_to_json',
    'component_buml_to_json',
    'deployment_object_to_json',
    'deployment_buml_to_json'
]
