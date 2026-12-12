# Voice Agent Architecture Record — "Trợ lý Học vụ"

Tài liệu kiến trúc cho bài lab Day 26 Voice Agent. Các số liệu latency và đánh giá được đo trực tiếp từ các phiên WebRTC qua micro (`logs/transcript-e8c04eb5.jsonl`, `logs/transcript-00ce5158.jsonl`) và các phiên benchmark audio thực qua pipeline `Piper -> Whisper -> OpenRouter -> Piper` (`logs/transcript-cfg2base.jsonl`, `logs/transcript-cfg3opt.jsonl`, `logs/transcript-eval22.jsonl`).

> 👀 Tham khảo bài mẫu: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

- **Domain đã chọn:** Quy chế học vụ & Hỗ trợ sinh viên đại học ("Trợ lý Học vụ").
- **Người dùng mục tiêu:** Sinh viên đại học cần hỏi nhanh bằng giọng nói trên trình duyệt (WebRTC) về thủ tục và quy chế đào tạo mà không cần tìm đọc văn bản dài.
- **Phạm vi trả lời:** 18 chủ đề trong `knowledge/faq.md`, gồm đăng ký/hủy tín chỉ, học phí và gia hạn, điều kiện dự thi cuối kỳ, thang điểm và điểm qua môn, phúc khảo, hoãn thi, học lại/cải thiện, cảnh báo học vụ, bảo lưu, học bổng, điểm rèn luyện, cấp bảng điểm/giấy xác nhận, chuẩn đầu ra tiếng Anh, điều kiện tốt nghiệp, đổi ngành/song ngành và lịch làm việc phòng Đào tạo.
- **Ngoài phạm vi:** Giá vàng, thời tiết, giá ký túc xá, quy định thư viện hoặc thông tin cá nhân không nằm trong `knowledge/faq.md` → từ chối lịch sự và gợi ý hỏi lại chủ đề học vụ.

```mermaid
flowchart LR
    U(["🧑 Sinh viên"]) -->|giọng nói| T1["WebRTC input"]
    T1 --> VAD["Silero VAD<br/>stop 0.5s · conf 0.7"]
    VAD --> STT["Faster-Whisper STT<br/>small · cpu int8 · vi"]
    STT --> LLM["OpenRouter LLM<br/>openai/gpt-4.1-mini · temp 0.2"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>18 mục")]
    LLM --> TTS["Piper ONNX TTS<br/>vi_VN-vais1000-medium"]
    TTS --> T2["WebRTC output"] -->|giọng nói| U
    VAD -.->|"UserStoppedSpeakingFrame"| OBS["TurnLatencyObserver"]
    TTS -.->|"BotStartedSpeakingFrame"| OBS
    OBS -.->|"latency_s"| LOG[("📝 logs/transcript-*.jsonl")]
    LLM -.->|"user / assistant turns"| LOG
```

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Faster-Whisper local (`STT_PROVIDER=whisper`, `small`) | `device=cpu`, `compute_type=int8`, `no_speech_prob=0.7`, `AGENT_LANGUAGE=vi` | Miễn phí, chạy offline không cần API key OpenAI/Deepgram; `small` nhận dạng tiếng Việt chính xác hơn hẳn `base` (6/6 vs 4/6 ở bảng mục 4), còn `no_speech_prob=0.7` tránh bỏ sót câu ngắn có khoảng lặng cuối. |
| LLM | OpenRouter (`LLM_PROVIDER=openai`, `openai/gpt-4.1-mini`) | `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150` | Tương thích OpenAI API, hỗ trợ function calling tốt; `temperature=0.2` giúp bám sát kết quả tool và `max_tokens=150` giữ câu trả lời ngắn gọn phù hợp giọng nói. |
| TTS | Piper ONNX local (`TTS_PROVIDER=piper`) | `TTS_VOICE=vi_VN-vais1000-medium`, `TTS_SPEED=1.0` | Miễn phí, chạy offline ổn định trên Windows (TTFB ~0.18–0.35s), không phụ thuộc endpoint ngoài bị đóng kết nối như `edge-tts`. |
| VAD / turn-taking | Silero VAD | `VAD_STOP_SECS=0.5`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Cân bằng giữa tốc độ phản hồi và tránh cắt lời sớm; giữ barge-in để người dùng nói chen dừng bot ngay. |
| Knowledge base | `knowledge/faq.md` (18 mục tự biên soạn theo quy chế đại học phổ biến) | `KB_TOP_K=2`, `KB_MIN_SCORE=0.2` | Tìm kiếm unigram/bigram tiếng Việt không dấu có trọng số IDF; đạt 100% (22/22) trên `eval/questions.json`. `KB_TOP_K=2` giảm độ dài prompt cho LLM. |
| Đo latency tự động (Bài nâng cao C) | `TurnLatencyObserver` (`src/voice_agent/observer.py`) + `voice-agent latency` (`src/voice_agent/latency.py`, `cli.py`) | Đo `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame` | Tự động ghi `latency_s` mỗi lượt vào JSONL và thống kê `avg`, `p50`, `p90`, `min`, `max` không cần bấm giờ thủ công. |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi từ STT"] --> G{"Chào hỏi /<br/>cảm ơn?"}
    G -->|có| R1["Trả lời tự nhiên<br/>không cần gọi tool"]
    G -->|không| T["Gọi search_knowledge(query)"]
    T --> F{"found == true?"}
    F -->|true| R2["Trả lời tối đa 3 câu ngắn<br/>không markdown/emoji, bám results"]
    F -->|false| R3["Xin lỗi chưa có thông tin<br/>và gợi ý chủ đề học vụ"]
```

- **System prompt (`src/voice_agent/prompts.py`):** bắt buộc trả lời bằng tiếng Việt, cấm markdown/emoji/gạch đầu dòng/bảng vì đầu ra được đọc thành tiếng, giới hạn tối đa 3 câu ngắn, bắt buộc gọi `search_knowledge` cho mọi câu hỏi kiến thức và từ chối theo mẫu cố định khi `found=false`.
- **Cơ chế chặn bịa (`src/voice_agent/tools.py` & `knowledge.py`):** khi điểm IDF dưới `KB_MIN_SCORE` (`0.2`), `search_knowledge` trả `{"found": false, "results": []}`, không đưa đoạn văn nào vào ngữ cảnh trả lời của LLM.
- **An toàn & riêng tư:** API key chỉ đặt trong `.env` (đã nằm trong `.gitignore`, không commit); `TranscriptLogger` chỉ ghi timestamp, `session`, `role`, `text`, `interrupted`, `greeting`, `turn`, `latency_s` — tuyệt đối không ghi audio và không ghi API key.

## 4. Thí nghiệm tuning

Đo latency = từ lúc ngừng nói (`UserStoppedSpeakingFrame`) đến lúc nghe tiếng đầu tiên của bot (`BotStartedSpeakingFrame`), tổng hợp bằng `voice-agent latency`. Mỗi cấu hình thử cùng bộ 6 câu đại diện (5 câu trong phạm vi + 1 câu ngoài phạm vi). Cấu hình #0 và #1 đo trực tiếp qua phiên WebRTC trên trình duyệt (`logs/transcript-e8c04eb5.jsonl`, `logs/transcript-00ce5158.jsonl`); cấu hình #2 và #3 đo bằng pipeline audio thực `Piper -> Whisper -> OpenRouter -> Piper` (`logs/transcript-cfg2base.jsonl`, `logs/transcript-cfg3opt.jsonl`).

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`.env` ban đầu: `VAD_STOP_SECS=0.2`, `STT=whisper:small`, `LLM_MAX_TOKENS=300`, `LLM_TEMPERATURE=0.3`, `KB_TOP_K=3`) | 4.891 | 0 | 4/6 | Lượt 1 dính cold-start OpenRouter (`16.219s`), 5 lượt sau TB `2.625s`; Whisper `small` nghe nhầm 2 câu nên bot hỏi lại/từ chối an toàn (`p90=9.758s`). |
| 1 | `VAD_STOP_SECS=0.8` (giữ nguyên `no_speech_prob=0.4`) | 6.266 | 0 | 6/6 | Đo trên 2 lượt giọng (`3.891s`, `8.640s`; `p90=8.165s`), phản hồi chậm hơn; `no_speech_prob=0.4` làm Whisper lọc bỏ một số câu ngắn có khoảng lặng cuối → đã chỉnh `no_speech_prob=0.7` trong `services.py`. |
| 2 | `VAD_STOP_SECS=0.5`, `STT_MODEL=base`, `no_speech_prob=0.7` | 4.292 | 0 | 4/6 | Nhanh nhất (`p90=5.055s`, STT `base` chỉ ~`0.74s`/lượt), nhưng STT sai nhiều từ khóa tiếng Việt (*"tuổi ta"*, *"chuyển mành"*) làm hỏng 2/6 câu. |
| 3 | `VAD_STOP_SECS=0.5`, `STT_MODEL=small`, `no_speech_prob=0.7`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2` | 5.667 | 0 | 6/6 | Chậm hơn #2 khoảng `1.38s` (`p90=6.038s`) do `small` xử lý CPU lâu hơn (`~2.09s`/lượt), nhưng nhận dạng tiếng Việt đúng cả 6/6 câu và không bịa. |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#7e57c2"}}}}%%
xychart-beta
    title "Latency trung bình theo cấu hình (giây)"
    x-axis ["#0 baseline", "#1 VAD 0.8", "#2 STT base", "#3 chốt"]
    y-axis "giây" 0 --> 7
    bar [4.891, 6.266, 4.292, 5.667]
```

**Kết luận cấu hình chốt và trade-off:** Chốt **cấu hình #3** (`VAD_STOP_SECS=0.5`, `STT_MODEL=small`, `no_speech_prob=0.7`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2`). Đánh đổi thêm ~`1.38s` độ trễ CPU của Whisper `small` so với `base` (#2) để đạt **6/6 câu đúng** thay vì 4/6, vì nghe sai từ khóa làm mất câu trả lời tệ hơn chờ thêm 1 giây; đồng thời `VAD_STOP_SECS=0.5` và `no_speech_prob=0.7` giúp vừa giảm thời gian chờ so với `0.8s` (#1) vừa không bỏ sót câu ngắn.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | `search_knowledge` trả `found=false`; bot từ chối lịch sự và gợi ý chủ đề học vụ khác | ✅ Offline eval 4/4; live WebRTC (#0 lượt 2, #1 lượt 2) và `eval22` (#19–#22) đều từ chối đúng 4/4. |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn để làm rõ (theo quy tắc #6 trong `prompts.py`) | ✅ Quan sát thực tế ở phiên #0 lượt 4 (*"khẩu phí"* → bot hỏi lại rõ ràng) và `eval22` (#2, #8, #10, #13). |
| Người dùng ngắt lời | Với `ALLOW_INTERRUPTIONS=true`, Silero VAD phát hiện giọng nói mới và dừng TTS ngay để nghe câu mới | ✅ Quan sát trong phiên #1 (`logs/transcript-00ce5158.jsonl` ghi nhận `interrupted: true` ở lượt 2 và lượt 3). |
| Provider lỗi 401/429/timeout | `voice-agent check --online` kiểm tra key trước khi chạy và báo rõ HTTP 401/403/429 hoặc lỗi kết nối | ✅ Đã kiểm tra thực tế khi `.env` thiếu `LLM_BASE_URL` (báo HTTP 401) và sau khi cấu hình OpenRouter (báo `✓ openai: key hợp lệ`). |
| Người dùng im lặng lâu | `PipelineWorker` giữ phiên chờ (idle timeout mặc định 300s của Pipecat), không tự bịa nội dung | ✅ Đã kiểm tra trong các khoảng nghỉ giữa các lượt ở phiên WebRTC #0 và #1, bot chờ im lặng đến khi người dùng nói tiếp. |

## 6. Reproducibility

- **Môi trường đã cài và kiểm thử:** Python `3.12.16`, `pipecat-ai 1.18.0`, `faster-whisper 1.2.1`, `piper-tts 1.9.1`, Windows 11 (x86_64).
- **Phần cứng / mạng khi đo latency:** Máy cá nhân chạy local trên CPU (`faster-whisper small` int8 + `piper-tts` ONNX); WebRTC kết nối trực tiếp qua `localhost:7860`; LLM gọi OpenRouter HTTPS (`openai/gpt-4.1-mini`).
- **Lệnh kiểm tra offline:**
  - `ruff check .`
  - `pytest -q`
  - `voice-agent eval`
- **Lệnh kiểm tra online và chạy thu âm thật:**
  - `voice-agent check --online`
  - `voice-agent run` (truy cập `http://localhost:7860/client`)
  - `voice-agent latency logs/transcript-*.jsonl`
