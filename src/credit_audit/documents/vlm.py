"""Optional VLM-as-IR upstream for scanned/screenshot documents.

ADR-004 deliberately forbids "throw the whole image at a VLM and ask for JSON":
that bypasses the block-level evidence chain. This module implements the *allowed*
shape instead - a multimodal model that emits text **plus bounding boxes**, so the
result is still a normal :class:`DocumentIR` and ``locate_quote`` / evidence
grounding keep working unchanged.

It is OFF by default (``vlm_provider="off"``); the image path keeps using OCR.
Turn it on with ``CA_VLM_PROVIDER=sidecar|openai``:

- ``sidecar``: reads ``<image>.vlm.json`` (offline; for tests and demos).
- ``openai``: any OpenAI-compatible vision chat endpoint (a real model).
"""

from __future__ import annotations

import base64
import json
import mimetypes
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.logging import get_logger
from credit_audit.domain.document import BBox, Block, BlockKind, DocumentIR, DocumentType, Page

if TYPE_CHECKING:
    from credit_audit.core.config import Settings

log = get_logger(__name__)


@runtime_checkable
class VLMReader(Protocol):
    name: str

    def read(self, path: Path) -> list[Block]:
        ...


def _kind(value: Any) -> BlockKind:
    try:
        return BlockKind(value)
    except ValueError:
        return BlockKind.TEXT


def _to_bbox(raw: Any) -> BBox | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        try:
            return BBox(
                x0=float(raw["x0"]),
                y0=float(raw["y0"]),
                x1=float(raw["x1"]),
                y1=float(raw["y1"]),
            )
        except (KeyError, TypeError, ValueError):
            return None
    if isinstance(raw, (list, tuple)) and len(raw) == 4:
        try:
            x0, y0, x1, y1 = (float(v) for v in raw)
        except (TypeError, ValueError):
            return None
        return BBox(x0=x0, y0=y0, x1=x1, y1=y1)
    return None


def _blocks_from_raw(raw: Any, *, prefix: str) -> list[Block]:
    items = raw.get("blocks") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    blocks: list[Block] = []
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        blocks.append(
            Block(
                id=f"{prefix}-b{i}",
                kind=_kind(item.get("kind", "text")),
                text=text,
                bbox=_to_bbox(item.get("bbox")),
            )
        )
    return blocks


class SidecarVLMReader:
    """Offline reader: pulls blocks from ``<image>.vlm.json`` if present."""

    name = "sidecar"

    def read(self, path: Path) -> list[Block]:
        sidecar = path.with_suffix(path.suffix + ".vlm.json")
        if not sidecar.exists():
            return []
        raw = json.loads(sidecar.read_text(encoding="utf-8"))
        return _blocks_from_raw(raw, prefix="p0")


class OpenAIVisionReader:
    """Any OpenAI-compatible vision chat endpoint. Opt-in only."""

    _PROMPT = (
        "Extract every text region from this financial document as a JSON array. "
        'Each item: {"text": str, "bbox": [x0,y0,x1,y1] in pixels, "kind": '
        '"text|key_value|table|header|footer"}. Return only JSON.'
    )

    def __init__(self, *, model: str, base_url: str, api_key: str, timeout_s: float = 60.0) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.name = f"openai:{model}"

    def read(self, path: Path) -> list[Block]:
        import httpx

        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        data_url = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": self._PROMPT},
                            {"type": "image_url", "image_url": {"url": data_url}},
                        ],
                    }
                ],
                "temperature": 0,
            },
            timeout=self.timeout_s,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return _blocks_from_raw(_loads_json(content), prefix="p0")


def _loads_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        text = text.split("\n", 1)[-1] if "\n" in text else text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("["), text.rfind("]")
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return []
        return []


def parse_image_with_vlm(path: Path, doc_type: DocumentType, reader: VLMReader) -> DocumentIR:
    """Run a VLM reader and wrap its text+bbox blocks into a normal IR."""
    blocks = reader.read(path)
    if not blocks:
        raise AppError(
            ErrorCode.PARSE_FAILED,
            f"VLM reader '{reader.name}' produced no text",
            details={"file": path.name},
        )
    return DocumentIR(
        doc_id=path.stem,
        source_path=str(path),
        doc_type=doc_type,
        mime=mimetypes.guess_type(path.name)[0] or "image/*",
        parser=f"vlm:{reader.name}",
        pages=[Page(index=0, blocks=blocks)],
    )


def build_vlm_reader(settings: "Settings") -> VLMReader | None:
    """Return a reader when enabled, else ``None`` (OCR path unchanged)."""
    provider = getattr(settings, "vlm_provider", "off")
    if provider == "off":
        return None
    if provider == "sidecar":
        return SidecarVLMReader()
    if provider == "openai":
        return OpenAIVisionReader(
            model=settings.vlm_model,
            base_url=settings.vlm_base_url,
            api_key=settings.vlm_api_key,
        )
    raise ValueError(f"unknown vlm provider: {provider!r}")
