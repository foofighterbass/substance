from .archetype import router as archetype_router
from .bio_inputs import router as bio_inputs_router
from .delivery import router as delivery_router
from .errors import router as errors_router
from .face_upload import router as face_upload_router
from .generation import router as generation_router
from .payments import router as payments_router
from .start import router as start_router

__all__ = [
    "start_router",
    "face_upload_router",
    "archetype_router",
    "bio_inputs_router",
    "generation_router",
    "delivery_router",
    "payments_router",
    "errors_router",
]
