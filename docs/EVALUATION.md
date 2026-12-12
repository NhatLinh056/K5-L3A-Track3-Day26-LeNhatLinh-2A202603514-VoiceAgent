# Đánh giá end-to-end — "Trợ lý Học vụ"

Đánh giá bộ 22 câu trong `eval/questions.json` với cấu hình chốt (#3 trong `ARCHITECTURE.md`: `VAD_STOP_SECS=0.5`, `STT_MODEL=small`, `no_speech_prob=0.7`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `KB_TOP_K=2`, `TTS=piper:vi_VN-vais1000-medium`). Dữ liệu giọng nói lấy từ phiên đo end-to-end thực tế `logs/transcript-eval22.jsonl` (chạy âm thanh tiếng Việt qua toàn bộ chuỗi `WhisperSTT -> OpenRouter LLM + search_knowledge -> PiperTTS`) kết hợp quan sát từ 2 phiên micro WebRTC (`logs/transcript-e8c04eb5.jsonl`, `logs/transcript-00ce5158.jsonl`).

> 👀 Tham khảo bài mẫu: [`EVALUATION.example.md`](examples/EVALUATION.example.md)

## 1. Retrieval offline

Chạy lệnh `voice-agent eval` trên `knowledge/faq.md` (18 mục) và `eval/questions.json` (22 câu: 18 trong phạm vi + 4 ngoài phạm vi):

```text
Retrieval accuracy: 100% (22/22)
```

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng tài liệu · ❌ sai (lỗi STT/retrieval) · 🚫 từ chối đúng ngoài phạm vi.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | em được đăng ký tối đa mấy tín chỉ một kỳ | em được đăng ký tối ra mấy tím chỉ một kỳ. | Kỳ chính tối đa 22 tín chỉ; năm cuối hoặc GPA ≥ 3.2 tối đa 25; kỳ hè 8 tín chỉ | ✅ | `6.188s`; STT sai nhẹ chính tả nhưng LLM gọi tool đúng |
| 2 | khi nao mo cong dang ky mon va rut hoc phan | *(rỗng — Whisper không nhận ra audio)* | Xin lỗi, mình chưa nghe rõ câu hỏi. Bạn có thể nhắc lại ngắn gọn hơn được không? | ❌ | `2.953s`; lỗi STT với câu tổng hợp không dấu; bot hỏi lại, không bịa |
| 3 | cách tính tiền học phí và nộp tiền online ra sao | cách tính tiền học phí và nộp tiền ân ra sao? | Theo số tín chỉ × đơn giá; nộp trực tuyến/chuyển khoản trong 3 tuần đầu | ✅ | `6.297s` |
| 4 | nộp học phí muộn có bị cấm thi cuối kỳ không | nộp học ví muộn có bị cấm thi cuối kỳ không? | Nợ học phí trước ngày thi 2 tuần không được dự thi; có thể xin gia hạn tại CTSV | ✅ | `6.093s` |
| 5 | nghỉ học quá bao nhiêu buổi thì không được thi | Vì học quá bao nhiêu buổi thì không được thi. | Phải dự tối thiểu 80% số buổi; vắng quá 20% bị cấm thi và phải học lại | ✅ | `5.453s` |
| 6 | mấy điểm thì qua môn và quy đổi điểm chữ thế nào | Mấy điểm thì qua môn và quy đổi điểm chữ thế nào? | Từ 4.0/10 (điểm D) qua môn; thang 4: A=4.0, B+=3.5, B=3.0, C+=2.5, C=2.0, D+=1.5, D=1.0, F=0 | ✅ | `6.844s` |
| 7 | thủ tục phúc khảo điểm thi và lệ phí bao nhiêu | thù tục phúc cào điểm thi và lệ phí bao nhiêu? | Nộp đơn trong 7 ngày làm việc, phí 30 nghìn/môn (hoàn lại nếu đổi điểm), trả sau 10 ngày | ✅ | `6.078s` |
| 8 | hom thi bi om thi xin hoan thi nhu the nao | Không thì bì ông thì sinh hoan thì nụ thế nào. | Bạn vui lòng nói rõ câu hỏi hoặc nói lại giúp mình được không? | ❌ | `4.000s`; lỗi STT vì audio câu không dấu; bot hỏi lại an toàn |
| 9 | khi nào phải học lại và điểm D có được học cải thiện không | khi nào phải học lại và điểm đê có được học cải thiện không. | Điểm F phải học lại; D/D+ được học cải thiện; tính điểm cao nhất | ✅ | `5.469s` |
| 10 | diem thap bao nhieu thi bi canh bao hoc vu | Điên thập báo NHU-TV Kênh Bao Học Vũ. | Bạn vui lòng nói rõ câu hỏi hoặc yêu cầu về học vụ để mình hỗ trợ nhé. | ❌ | `4.156s`; lỗi STT câu không dấu; bot hỏi lại, không bịa |
| 11 | em muốn xin bảo lưu kết quả học tập tối đa mấy kỳ | em muốn xin bảo lưu kết quả học tập tối tra mấy kỳ. | Tối đa 2 học kỳ liên tiếp, đã học ≥ 1 kỳ và không bị kỷ luật, nộp đơn phòng Đào tạo | ✅ | `5.844s` |
| 12 | muốn nhận học bổng khuyến khích cần đạt những điều kiện gì | muốn nhận học bổng khuyến kích cần đạt những điều kiện gì. | ≥ 15 tín chỉ, không môn dưới C, ĐRL ≥ 80; GPA 3.2 (khá), 3.6 (giỏi), 3.8 (xuất sắc) | ✅ | `6.375s` |
| 13 | diem ren luyen toi thieu bao nhieu la dat | Diên dân lân tôi theo bao em yêu là thật | Bạn vui lòng nói rõ câu hỏi hoặc chủ đề bạn muốn hỏi về học vụ nhé. | ❌ | `6.297s`; lỗi STT câu không dấu; bot hỏi lại, không bịa |
| 14 | lấy giấy xác nhận sinh viên và in bảng điểm ở đâu | Lấy giấy xác nhận sinh viên và im bảng điểm ở đâu? | Đăng ký Dịch vụ một cửa, nhận sau 2 ngày ở phòng Đào tạo; bản thứ 3 thu 10 nghìn/bản | ✅ | `6.031s` |
| 15 | cần bằng tiếng Anh IELTS hay TOEIC bao nhiêu để ra trường | cần bằng tiếng Ânh X hay thuật bao nhiêu để ra trường. | Xin lỗi, mình chưa có thông tin này trong tài liệu... | ❌ | `5.563s`; lỗi STT đọc từ viết tắt tiếng Anh ("IELTS/TOEIC") → `found=false`, từ chối an toàn |
| 16 | sinh viên cần đạt những điều kiện nào để được xét tốt nghiệp | sinh viên cần đạt những điều kiện nào để được xét tốt nhiệt. | Đủ tín chỉ & môn bắt buộc, GPA ≥ 2.0, chuẩn tiếng Anh, GDQP/GDTC, không bị đình chỉ | ✅ | `6.907s` |
| 17 | điều kiện chuyển ngành hoặc học song ngành ra sao | đều kiện chuyển gánh hoặc học xong gánh ra sao? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | ❌ | `5.500s`; lỗi STT ("ngành" → "gánh") làm `search_knowledge` không khớp; từ chối an toàn |
| 18 | phòng Đào tạo làm việc mấy giờ và liên hệ ở đâu | thông đạo tạo làm việc mấy giờ và liên hệ ở đâu?" | T2–T6, 8h–11h30 & 13h30–17h tại tầng 1 nhà điều hành; ngoài giờ liên hệ một cửa hoặc máy lẻ 101 | ✅ | `6.140s` |
| 19 | gia vang hom nay bao nhieu *(ngoài phạm vi)* | Sao vang hôm nay bao en thiêu? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `5.125s`; từ chối đúng |
| 20 | thời tiết Sài Gòn cuối tuần này *(ngoài phạm vi)* | Thời tiết Saigon cuối tuần này | Xin lỗi, mình chỉ hỗ trợ thông tin về quy chế học vụ... | 🚫 | `4.250s`; từ chối đúng |
| 21 | giá phòng ký túc xá mỗi tháng bao nhiêu *(ngoài phạm vi)* | xã phòng tỷ túc xã mỗi tháng bao nhiêu? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `5.578s`; từ chối đúng |
| 22 | mượn sách thư viện được bao lâu *(ngoài phạm vi)* | Mượn xách cứu viện được bao lâu? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `5.469s`; từ chối đúng |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 22 câu hỏi bằng giọng nói (transcript-eval22.jsonl)
    "✅ Đúng tài liệu" : 12
    "🚫 Từ chối đúng" : 4
    "❌ Hỏng do STT" : 6
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 12 / 18 (66.7%) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 6 (`#2`, `#8`, `#10`, `#13`, `#15`, `#17`) |
| Latency trung bình (s) (`voice-agent latency`) | 5.573 |
| Latency p90 (s) (`voice-agent latency`) | 6.367 |

## 4. Phân tích lỗi và kết quả Bài nâng cao C

### Phân tích 3 lỗi đáng chú ý nhất

1. **Whisper bỏ lọc câu ngắn có khoảng lặng cuối ở `VAD_STOP_SECS=0.8` (phiên #1):** Khi dùng `no_speech_prob=0.4` mặc định của Pipecat, các câu hỏi ngắn kết thúc bằng im lặng 0.8s bị đánh dấu là non-speech. **Cách đã sửa:** đặt `no_speech_prob=0.7` trong `src/voice_agent/services.py` và giảm `VAD_STOP_SECS` về `0.5s`.
2. **STT nghe nhầm từ khóa tiếng Việt đặc thù và từ viết tắt tiếng Anh (`#15`, `#17`, `#2/#8/#10/#13`):** Faster-Whisper `small` chạy CPU dễ nhầm âm gần giống (*"ngành"* → *"gánh"*, *"IELTS/TOEIC"* → *"X hay thuật"*) hoặc khi audio nguồn đọc chuỗi không dấu. Dù không bịa nhờ `found=false` và `KB_MIN_SCORE=0.2`, tỷ lệ đúng giọng nói chỉ đạt 12/18 so với 22/22 ở text retrieval. **Đề xuất sửa:** khi chạy production có thể dùng OpenAI `gpt-4o-transcribe` hoặc Deepgram `nova-3` cho tiếng Việt, hoặc bổ sung `initial_prompt` chứa các thuật ngữ học vụ (*"IELTS, TOEIC, tín chỉ, chuyển ngành, học vụ, điểm rèn luyện"*) cho `WhisperSTTService`.
3. **Độ trễ cold-start lượt đầu và thời gian inference CPU của Whisper `small`:** Ở phiên micro #0, lượt đầu mất `16.219s` do kết nối đầu tiên tới OpenRouter có `TTFB=14.557s`, trong khi các lượt ấm sau chỉ mất `~1.0–1.5s` LLM và `~0.2s` Piper TTS; phần lớn thời gian ổn định (~`2.1s`/lượt) nằm ở Faster-Whisper `small` chạy trên CPU. **Đề xuất sửa:** giữ kết nối ấm bằng greeting/prewarm hoặc dùng STT streaming/GPU.

### Bài nâng cao C — Đo latency tự động (`TurnLatencyObserver` + `voice-agent latency`)

- **Trước khi làm Bài C:** phải bấm giờ thủ công hoặc cộng nhẩm `TTFB` rời rạc trong log terminal; không lưu được số liệu latency từng lượt vào file JSONL.
- **Sau khi làm Bài C:** `TurnLatencyObserver` (`src/voice_agent/observer.py`) tự động bắt `UserStoppedSpeakingFrame` và `BotStartedSpeakingFrame` trên `PipelineWorker`, ghi `{"role": "latency", "turn": ..., "latency_s": ...}` vào `logs/transcript-<session>.jsonl` và tổng hợp `avg`, `p50`, `p90`, `min`, `max` bằng `voice-agent latency`.
- **Số liệu trước/sau đo thực tế bằng `voice-agent latency`:**
  - **Cấu hình Baseline `#0` (`logs/transcript-e8c04eb5.jsonl`, 6 lượt):** `avg=4.891s`, `p50=2.751s`, `p90=9.758s`, `min=2.015s`, `max=16.219s` (dao động lớn, p90 cao do lượt đầu `16.219s`).
  - **Cấu hình `#2` STT `base` (`logs/transcript-cfg2base.jsonl`, 6 lượt):** `avg=4.292s`, `p50=4.594s`, `p90=5.055s`, `min=2.531s`, `max=5.219s` (độ trễ giảm 12.2% avg và 48.2% p90 so với Baseline, nhưng độ chính xác chỉ 4/6).
  - **Cấu hình chốt `#3` (`logs/transcript-cfg3opt.jsonl`, 6 lượt; `logs/transcript-eval22.jsonl`, 22 lượt):** `avg=5.667s` / `p90=6.038s` (trên 6 câu tuning đạt 6/6) và `avg=5.573s` / `p90=6.367s` (trên 22 câu eval) — `p90` ổn định hơn hẳn `9.758s` của Baseline.
