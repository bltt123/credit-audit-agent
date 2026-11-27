from __future__ import annotations

import json
from pathlib import Path

import pytest

from credit_audit.core.config import Settings
from credit_audit.core.errors import AppError
from credit_audit.documents import router
from credit_audit.documents.vlm import (
    SidecarVLMReader,
    build_vlm_reader,
    parse_image_with_vlm,
)
from credit_audit.domain.document import BBox, Block, DocumentIR, DocumentType


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "env": "test",
        "engine": "minimal",
        "llm_provider": "mock",
        "judge_provider": "mock",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


class _FakeReader:
    name = "fake"

    def __init__(self, blocks: list[Block]) -> None:
        self._blocks = blocks

    def read(self, path: Path) -> list[Block]:
        return list(self._blocks)


def _sample_blocks() -> list[Block]:
    return [
        Block(id="p0-b0", text="月收入 20000", bbox=BBox(x0=10, y0=20, x1=120, y1=40)),
        Block(id="p0-b1", text="逾期 0 次"),
    ]


def test_parse_image_with_vlm_builds_ir_with_bbox(tmp_path: Path) -> None:
    image_path = tmp_path / "income.png"
    image_path.write_bytes(b"")
    ir = parse_image_with_vlm(image_path, DocumentType.INCOME_PROOF, _FakeReader(_sample_blocks()))

    assert ir.parser == "vlm:fake"
    assert ir.doc_type is DocumentType.INCOME_PROOF
    blocks = ir.blocks()
    assert blocks and blocks[0][1].bbox is not None
    located = ir.locate_quote("月收入")
    assert located is not None, "evidence grounding must still work on VLM text"


def test_parse_image_with_vlm_raises_when_empty(tmp_path: Path) -> None:
    image_path = tmp_path / "blank.png"
    image_path.write_bytes(b"")
    with pytest.raises(AppError):
        parse_image_with_vlm(image_path, DocumentType.UNKNOWN, _FakeReader([]))


def test_router_uses_vlm_reader_for_images(tmp_path: Path) -> None:
    image_path = tmp_path / "scan.png"
    image_path.write_bytes(b"")
    ir = router.parse_document(image_path, vlm_reader=_FakeReader(_sample_blocks()))
    assert ir.parser == "vlm:fake"


def test_router_falls_back_to_ocr_when_vlm_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image_path = tmp_path / "scan2.png"
    image_path.write_bytes(b"")

    sentinel = DocumentIR(doc_id="scan2", source_path=str(image_path), parser="ocr-sentinel")
    monkeypatch.setattr(router.image, "parse_image", lambda path, doc_type: sentinel)

    ir = router.parse_document(image_path, vlm_reader=_FakeReader([]))
    assert ir is sentinel
    assert ir.parser == "ocr-sentinel"


def test_build_vlm_reader_off_by_default() -> None:
    assert build_vlm_reader(_settings()) is None


def test_build_vlm_reader_sidecar() -> None:
    reader = build_vlm_reader(_settings(vlm_provider="sidecar"))
    assert isinstance(reader, SidecarVLMReader)


def test_sidecar_reader_reads_blocks(tmp_path: Path) -> None:
    image_path = tmp_path / "id_card.png"
    sidecar = image_path.with_suffix(image_path.suffix + ".vlm.json")
    sidecar.write_text(
        json.dumps({"blocks": [{"text": "姓名 张三", "bbox": [0, 0, 80, 20], "kind": "key_value"}]}),
        encoding="utf-8",
    )

    blocks = SidecarVLMReader().read(image_path)
    assert len(blocks) == 1
    assert blocks[0].text == "姓名 张三"
    assert blocks[0].bbox is not None
    assert blocks[0].kind.value == "key_value"
