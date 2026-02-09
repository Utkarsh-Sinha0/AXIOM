import sys
import os

# Add backend directory to sys.path
backend_path = os.path.join(os.getcwd(), 'backend')
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

print("Verifying backend imports...")

try:
    from app.domain.schemas import TrafficDataInput, TrafficVolume
    print("[OK] schemas.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import schemas: {e}")

try:
    import app.core.config
    print("[OK] app.core.config imported")
except ImportError as e:
    print(f"[FAIL] Failed to import app.core.config: {e}")

try:
    import google.genai
    print("[OK] google.genai imported")
except ImportError as e:
    print(f"[FAIL] Failed to import google.genai: {e}")

try:
    from app.agent.knowledge_base import knowledge_base
    print("[OK] knowledge_base.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import knowledge_base: {e}")

try:
    from app.infrastructure.external.gis_service import gis_service
    print("[OK] gis_service.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import gis_service: {e}")

try:
    from app.infrastructure.external.geocoding_service import geocoding_service
    print("[OK] geocoding_service.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import geocoding_service: {e}")

try:
    # This might require SUMO_HOME env var, but the python import should work if libraryless
    # network_builder imports xml.etree so should be fine.
    from physics.sumo.network_builder import NetworkBuilder, GeometricMutator
    print("[OK] network_builder.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import network_builder: {e}")

try:
    from physics.economics_engine import EconomicsEngine
    print("[OK] economics_engine.py imported")
except ImportError as e:
    print(f"[FAIL] Failed to import economics_engine: {e}")

try:
    from app.application.services.parsers.ai_extractor import AIDataExtractor
    print("[OK] AI Extractor Service loaded")
except ImportError as e:
    print(f"[FAIL] AI Extractor Service: {e}")

try:
    from app.application.services.parsers.pdf_parser import pdf_parser
    print("[OK] PDF Parser Service loaded")
except ImportError as e:
    print(f"[FAIL] PDF Parser Service: {e}")

try:
    from physics.sumo.optimization.genetic import GeneticOptimizer
    print("[OK] Genetic Optimizer loaded")
except ImportError as e:
    print(f"[FAIL] Genetic Optimizer: {e}")
    
try:
    from app.interfaces.api.v1.endpoints import documents
    print("[OK] Documents API Endpoint loaded")
except ImportError as e:
    print(f"[FAIL] Documents API Endpoint: {e}")

print("Backend verification complete.")
