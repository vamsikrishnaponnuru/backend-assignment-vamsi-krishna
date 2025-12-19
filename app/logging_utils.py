import json
import logging
from datetime import datetime

logger = logging.getLogger("api")
logger.setLevel(logging.INFO)

handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(handler)

def log_event(data: dict):
    data["ts"] = datetime.utcnow().isoformat()
    data["level"] = "INFO"
    logger.info(json.dumps(data))
