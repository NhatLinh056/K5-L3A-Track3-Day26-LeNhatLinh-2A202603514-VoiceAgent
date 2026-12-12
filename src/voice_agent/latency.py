"""Đo latency mỗi lượt hội thoại và thống kê từ transcript JSONL (Bài nâng cao C).

Module này thuần Python (không import Pipecat) để ``voice-agent latency`` và unit test
chạy nhanh, không cần mạng. Observer Pipecat nằm ở ``voice_agent.observer``.
"""

from __future__ import annotations

import glob
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencyStats:
    """Thống kê latency (giây) qua các lượt hội thoại."""

    count: int
    avg_s: float
    p50_s: float
    p90_s: float
    min_s: float
    max_s: float


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Tính phân vị ``p`` (0..100) bằng nội suy tuyến tính trên danh sách đã sắp xếp."""
    if not sorted_values:
        raise ValueError("sorted_values không được rỗng")
    if not 0.0 <= p <= 100.0:
        raise ValueError(f"p={p} phải nằm trong [0, 100]")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (p / 100.0) * (len(sorted_values) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return float(sorted_values[lo])
    weight = rank - lo
    return float(sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight)


def summarize_latencies(values: Sequence[float]) -> LatencyStats | None:
    """Tính count, avg, p50, p90, min, max; trả ``None`` nếu danh sách rỗng."""
    if not values:
        return None
    ordered = sorted(float(v) for v in values)
    count = len(ordered)
    return LatencyStats(
        count=count,
        avg_s=sum(ordered) / count,
        p50_s=percentile(ordered, 50.0),
        p90_s=percentile(ordered, 90.0),
        min_s=ordered[0],
        max_s=ordered[-1],
    )


def expand_transcript_paths(patterns: Sequence[str]) -> list[Path]:
    """Mở rộng glob pattern (cần trên Windows PowerShell) và loại trùng giữ nguyên thứ tự."""
    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in patterns:
        matched = sorted(glob.glob(raw))
        candidates = [Path(p) for p in matched] if matched else [Path(raw)]
        for path in candidates:
            resolved = path.resolve()
            if resolved not in seen and path.is_file():
                seen.add(resolved)
                paths.append(path)
    return paths


def extract_latencies(paths: Sequence[Path]) -> list[float]:
    """Đọc các bản ghi có trường số ``latency_s`` từ danh sách file transcript JSONL."""
    values: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            raw = row.get("latency_s")
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                values.append(float(raw))
    return values


class TurnLatencyTracker:
    """Theo dõi thời điểm user ngừng nói -> bot bắt đầu nói cho từng lượt."""

    def __init__(
        self,
        transcript: TranscriptLogger,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._transcript = transcript
        self._clock = clock
        self._user_stopped_at: float | None = None
        self.turn = 0

    def on_user_stopped_speaking(self) -> None:
        """Ghi nhận mốc thời gian người dùng ngừng nói."""
        self._user_stopped_at = self._clock()

    def on_bot_started_speaking(self) -> float | None:
        """Tính latency nếu đã có mốc user ngừng nói trước đó và ghi vào transcript."""
        if self._user_stopped_at is None:
            return None
        latency_s = round(max(0.0, self._clock() - self._user_stopped_at), 3)
        self._user_stopped_at = None
        self.turn += 1
        self._transcript.write("latency", f"turn {self.turn}", turn=self.turn, latency_s=latency_s)
        return latency_s
