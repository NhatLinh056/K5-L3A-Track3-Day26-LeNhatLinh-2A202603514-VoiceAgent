"""Tests cho Bài nâng cao C: TurnLatencyObserver và lệnh voice-agent latency."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
from pipecat.observers.base_observer import FramePushed
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from voice_agent.latency import (
    expand_transcript_paths,
    extract_latencies,
    percentile,
    summarize_latencies,
)
from voice_agent.observer import TurnLatencyObserver
from voice_agent.transcript import TranscriptLogger, read_transcript

from .conftest import ROOT


class _DummyProcessor(FrameProcessor):
    pass


def _push(frame, *, first_push: bool = True) -> FramePushed:
    src = _DummyProcessor()
    dst = _DummyProcessor()
    return FramePushed(
        source=src,
        destination=dst,
        frame=frame,
        direction=FrameDirection.DOWNSTREAM,
        timestamp=0,
        first_push=first_push,
    )


async def test_turn_latency_observer_records_turns_and_ignores_greeting(tmp_path):
    ticks = iter([10.0, 11.425, 20.0, 20.85])
    transcript = TranscriptLogger("obs1", log_dir=tmp_path)
    observer = TurnLatencyObserver(transcript, clock=lambda: next(ticks))

    # Bot chào lúc đầu trước khi user nói -> bỏ qua.
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))
    assert observer.turn == 0
    assert not transcript.path.exists()

    # Lượt 1: frame xuất hiện nhiều lần dọc pipeline -> chỉ tính 1 lần.
    u1 = UserStoppedSpeakingFrame()
    await observer.on_push_frame(_push(u1))
    await observer.on_push_frame(_push(u1))
    b1 = BotStartedSpeakingFrame()
    await observer.on_push_frame(_push(b1))
    await observer.on_push_frame(_push(b1))

    # Lượt 2
    await observer.on_push_frame(_push(UserStoppedSpeakingFrame()))
    await observer.on_push_frame(_push(BotStartedSpeakingFrame()))

    rows = read_transcript(transcript.path)
    assert len(rows) == 2
    assert rows[0]["role"] == "latency"
    assert rows[0]["turn"] == 1
    assert rows[0]["latency_s"] == 1.425
    assert rows[1]["turn"] == 2
    assert rows[1]["latency_s"] == 0.85


def test_pipeline_worker_accepts_turn_latency_observer(tmp_path):
    transcript = TranscriptLogger("worker1", log_dir=tmp_path)
    observer = TurnLatencyObserver(transcript)
    worker = PipelineWorker(Pipeline([_DummyProcessor()]), observers=[observer])
    assert observer in worker._observer._observers


def test_percentile_and_summarize_latencies():
    assert summarize_latencies([]) is None
    assert percentile([1.25], 90.0) == 1.25

    stats = summarize_latencies([1.0, 2.0, 3.0, 4.0, 5.0])
    assert stats is not None
    assert stats.count == 5
    assert stats.avg_s == pytest.approx(3.0)
    assert stats.p50_s == pytest.approx(3.0)
    assert stats.p90_s == pytest.approx(4.6)
    assert stats.min_s == pytest.approx(1.0)
    assert stats.max_s == pytest.approx(5.0)


def test_extract_latencies_ignores_non_latency_rows(tmp_path):
    log1 = TranscriptLogger("s1", log_dir=tmp_path)
    log1.write("user", "xin chào")
    log1.write("assistant", "chào bạn", interrupted=False)
    log1.write("latency", "turn 1", turn=1, latency_s=1.2)
    log2 = TranscriptLogger("s2", log_dir=tmp_path)
    log2.write("latency", "turn 1", turn=1, latency_s=1.8)

    paths = expand_transcript_paths([str(tmp_path / "transcript-*.jsonl")])
    assert len(paths) == 2
    assert extract_latencies(paths) == [1.2, 1.8]


def test_cli_latency_command_with_glob_and_empty(tmp_path):
    log = TranscriptLogger("cli1", log_dir=tmp_path)
    for i, val in enumerate((1.0, 1.5, 2.0, 2.5, 3.0), start=1):
        log.write("latency", f"turn {i}", turn=i, latency_s=val)

    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        [sys.executable, "-m", "voice_agent.cli", "latency", str(tmp_path / "transcript-*.jsonl")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    assert "avg=2.000s" in proc.stdout
    assert "p90=2.800s" in proc.stdout

    empty_proc = subprocess.run(
        [sys.executable, "-m", "voice_agent.cli", "latency", str(tmp_path / "missing-*.jsonl")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert empty_proc.returncode == 1
