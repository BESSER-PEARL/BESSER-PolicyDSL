try:
    from .ai_reverse import AI_READ_TIMEOUT_SECONDS as AI_READ_TIMEOUT_SECONDS
    from .ai_reverse import ai_reading_available as ai_reading_available
    from .ai_reverse import propose_model_with_ai as propose_model_with_ai
    from .ai_reverse import should_read_with_ai as should_read_with_ai
except ImportError:
    AI_READ_TIMEOUT_SECONDS = 60
    def ai_reading_available(): return False
    def propose_model_with_ai(*a, **kw): raise NotImplementedError("AI reverse not available")
    def should_read_with_ai(*a, **kw): return False
try:
    from .code_reverse import analyze_repository as analyze_repository
except ImportError:
    def analyze_repository(*a, **kw): raise NotImplementedError("Code reverse not available")

try:
    from .csv_reverse import csv_to_domain_model as csv_to_domain_model
except ImportError:
    def csv_to_domain_model(*a, **kw): raise NotImplementedError("CSV reverse not available")

try:
    from .sdmx_reverse import custom_urls_allowed as custom_urls_allowed
    from .sdmx_reverse import sdmx_import_slots as sdmx_import_slots
    from .sdmx_reverse import sdmx_providers as sdmx_providers
    from .sdmx_reverse import sdmx_to_domain_model as sdmx_to_domain_model
except ImportError:
    def custom_urls_allowed(): return False
    def sdmx_import_slots(*a, **kw): return None
    def sdmx_providers(*a, **kw): return []
    def sdmx_to_domain_model(*a, **kw): raise NotImplementedError("SDMX not available")
