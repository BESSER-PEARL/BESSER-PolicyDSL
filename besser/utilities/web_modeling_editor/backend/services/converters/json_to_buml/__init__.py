"""
JSON to BUML conversion modules.

Optional processors are guarded with try/except so the backend starts even
when the installed BESSER version does not include every BUML metamodel.
"""

from .class_diagram_processor import process_class_diagram
from .object_diagram_processor import process_object_diagram
from .state_machine_processor import process_state_machine
from .agent_diagram_processor import process_agent_diagram
from .gui_diagram_processor import process_gui_diagram
from .policy_diagram_processor import build_policy_from_class_diagram

try:
    from .a2a_tags import annotate_agent_with_a2a
except ImportError:
    def annotate_agent_with_a2a(model, data): pass

try:
    from .bpmn_diagram_processor import process_bpmn_diagram
except ImportError:
    def process_bpmn_diagram(data): raise NotImplementedError("BPMN not available")

try:
    from .quantum_diagram_processor import process_quantum_diagram
except ImportError:
    def process_quantum_diagram(data): raise NotImplementedError("Quantum not available")

try:
    from .nn_diagram_processor import process_nn_diagram
except ImportError:
    def process_nn_diagram(data): raise NotImplementedError("NN not available")

try:
    from .kg_diagram_processor import process_kg_diagram
except ImportError:
    def process_kg_diagram(data): raise NotImplementedError("KG not available")

try:
    from .component_diagram_processor import process_component_diagram
except ImportError:
    def process_component_diagram(data): raise NotImplementedError("Component diagram not available")

try:
    from .deployment_diagram_processor import process_deployment_diagram
except ImportError:
    def process_deployment_diagram(data): raise NotImplementedError("Deployment diagram not available")

try:
    from .method_nn_linker import link_method_neural_networks
except ImportError:
    def link_method_neural_networks(model, nn_diagrams): pass

# project_converter imports from this package — load it last so every
# processor name is already in the namespace when it runs.
try:
    from .project_converter import json_to_buml_project
except ImportError:
    def json_to_buml_project(data): raise NotImplementedError("Project converter not available")


__all__ = [
    'process_class_diagram',
    'process_object_diagram',
    'process_state_machine',
    'process_agent_diagram',
    'annotate_agent_with_a2a',
    'json_to_buml_project',
    'process_gui_diagram',
    'process_quantum_diagram',
    'process_nn_diagram',
    'link_method_neural_networks',
    'process_bpmn_diagram',
    'process_kg_diagram',
    'process_component_diagram',
    'process_deployment_diagram',
    'build_policy_from_class_diagram',
]
