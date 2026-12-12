"""Observer Pipecat ghi nhận latency mỗi lượt hội thoại vào transcript JSONL."""

from __future__ import annotations

import time
from collections.abc import Callable

from loguru import logger
from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
from pipecat.observers.base_observer import BaseObserver, FramePushed

from .latency import TurnLatencyTracker
from .transcript import TranscriptLogger


class TurnLatencyObserver(BaseObserver):
    """Đo khoảng thời gian từ ``UserStoppedSpeakingFrame`` tới ``BotStartedSpeakingFrame``."""

    def __init__(
        self,
        transcript: TranscriptLogger,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(observe_every_push=False)
        self._tracker = TurnLatencyTracker(transcript, clock=clock)
        self._seen_frame_ids: set[int] = set()

    @property
    def turn(self) -> int:
        return self._tracker.turn

    async def on_push_frame(self, data: FramePushed) -> None:
        frame = data.frame
        if not isinstance(frame, (UserStoppedSpeakingFrame, BotStartedSpeakingFrame)):
            return
        frame_id = getattr(frame, "id", id(frame))
        if frame_id in self._seen_frame_ids:
            return
        if len(self._seen_frame_ids) >= 4096:
            self._seen_frame_ids.clear()
        self._seen_frame_ids.add(frame_id)

        if isinstance(frame, UserStoppedSpeakingFrame):
            self._tracker.on_user_stopped_speaking()
        elif isinstance(frame, BotStartedSpeakingFrame):
            latency_s = self._tracker.on_bot_started_speaking()
            if latency_s is not None:
                logger.info("Turn {} latency: {:.3f}s", self._tracker.turn, latency_s)
