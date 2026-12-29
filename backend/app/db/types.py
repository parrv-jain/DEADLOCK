"""Python types with one fixed column type each. See `Base.type_annotation_map`."""

from datetime import datetime
from typing import Any

type UtcDateTime = datetime
type JsonObject = dict[str, Any]
