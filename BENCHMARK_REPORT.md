# Benchmark & Observability Report — Day 14

**Họ tên** — Le Huy Anh · 2A202603786

**Ngày chạy** — 26/11/2026 (GMT+7)

**Môi trường** — Windows, 8 logical CPU, 15,7 GiB RAM, Python 3.13.2 và Docker Desktop Engine 29.4.3 (8 CPU, khoảng 7,6 GiB RAM cho Docker). Các độ trễ là của mock LLM trên máy lab.

## 1. SLO của agent

| SLI | SLO | Lý do |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Theo dõi thời gian chờ của phần lớn request |
| Error rate `/ask` | ≤ 2% | Giới hạn lỗi trong phép đo tải |
| Accuracy trên golden dataset | 100% ở eval cuối, không regression | Giữ các câu đã đạt và kiểm tra hai mục kiến thức được bổ sung |

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### Metrics (Exercise 7.1)

Sau một lượt `POST /ask` thành công, `http_requests_total{method="POST",route="/ask",status="200"}` (counter) bằng 1 và `agent_in_flight_requests` (gauge) trở về 0. Histogram `http_request_duration_seconds_count{method="POST",route="/ask"}` bằng 1. Histogram mới `agent_question_length_chars` ghi count 1 và sum 23 cho một câu hỏi 23 ký tự.

Dùng `route.path` hoặc `unmatched` gom các URL lạ vào một giá trị label. Nếu dùng URL thô, mỗi đường dẫn ngẫu nhiên có thể tạo series riêng, làm tăng bộ nhớ lưu trữ và chi phí truy vấn. Histogram độ dài câu hỏi gom giá trị vào bucket để giữ số series hữu hạn.

### 2.1 Concurrency và latency

Mỗi lượt dùng 300 request, v2 trước khi sửa KB, `MOCK_SLOW_RATE=0.03`. Số liệu gốc nằm trong [reports](reports/).

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.69 | 226.1 | 307.5 | 1734.9 | 0.67% | PASS |
| 10 | 34.21 | 216.1 | 272.2 | 1733.7 | 2.33% | FAIL |
| 50 | 37.45 | 532.5 | 4096.1 | 5638.1 | 2.00% | FAIL |
| 100 | 34.04 | 1824.2 | 6391.5 | 7947.3 | 1.00% | FAIL |

RPS tăng từ 3,69 ở concurrency 1 tới 37,45 ở mức 50, rồi giảm còn 34,04 ở mức 100. p95 vượt 4 giây ở mức 50 và 6 giây ở mức 100. Kết quả cho thấy tăng số request đồng thời đã tăng thời gian chờ ở tải cao. Phép đo này chưa tách được thời gian chờ phía máy tạo tải và phía agent.

### 2.2 Tail latency

Mỗi lượt dùng 300 request và concurrency 20, chỉ thay đổi `MOCK_SLOW_RATE`.

| `MOCK_SLOW_RATE` | Avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 219.4 | 267.8 | 320.3 |
| 0.03 | 253.8 | 273.5 | 1715.5 |
| 0.1 | 345.9 | 1714.1 | 1742.9 |

Ở slow rate 3%, p99 đã vượt 1,7 giây trong khi p95 vẫn dưới 300 ms. Ở 10%, các request chậm xuất hiện đủ thường xuyên để kéo p95 lên hơn 1,7 giây. Trung bình chỉ tăng từ 219,4 lên 345,9 ms. Theo dõi p95 cho SLO và p99 để nhìn nhóm request hiếm nhưng rất chậm.

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 sau khi sửa KB |
|---|---|---|---|
| Accuracy | 1/23 (4.3%) | 21/23 (91.3%) | 23/23 (100.0%) |
| Avg tokens / câu | 57.3 | 109.0 | 114.4 |
| Tổng cost (USD) | 0.000407 | 0.000760 | 0.000797 |
| Cost / câu đúng (USD) | 0.00040695 | 0.00003619 | 0.00003465 |
| p95 latency (ms) | 197.8 | 241.9 | 1570.8 |
| Quality gate | FAIL | PASS | PASS |

| ID | Keyword bị thiếu | Sửa đổi |
|---|---|---|
| `security-02` | token, hết hạn, chữ ký | Thêm mục JWT giải thích chữ ký, thời điểm hết hạn và cách xác thực. |
| `scaling-03` | cpu, memory, custom metrics | Thêm mục Kubernetes HPA có CPU, memory và custom metrics. |

V2 dùng nhiều token hơn vì có retrieval, nhưng chi phí trên mỗi câu đúng thấp hơn nhiều so với v1. P95 của eval cuối bị kéo lên bởi các request chậm ngẫu nhiên. Với 23 mẫu, phép đo accuracy xác nhận bộ golden đã qua, còn số p95 cần được đọc cùng các lượt load test 300 request.

Trong CI, khởi động agent v2, đợi `/health` trả 200 rồi chạy `python eval/run_eval.py --min-accuracy 0.85 --baseline reports/eval_v2.json` từ thư mục develop (dùng đường dẫn tới baseline thích hợp trong workspace). Script trả exit code 1 nếu accuracy dưới ngưỡng hoặc có regression. Đặt job là check bắt buộc để khóa merge khi job fail. Lượt đánh giá cuối dùng ngưỡng 1.0.

## 4. Observability stack (production)

### 4.1 Screenshot

- [Grafana có tải và các Golden Signals](screenshots/grafana-dashboard.png)
- [Trace chậm trong Jaeger](screenshots/jaeger-slow-trace.png)
- [Trace lỗi trong Jaeger](screenshots/jaeger-error-trace.png)
- [Trang Alerts của Prometheus](screenshots/prometheus-alert-firing.png)

Dashboard theo dõi traffic (req/s), error rate (HTTP 5xx), latency p95 và saturation (in-flight). Prometheus scrape `/metrics` từng replica qua DNS nội bộ. Nginx trả 404 tại `/metrics` để giới hạn việc công khai metric. OTLP gửi trace sang Jaeger, còn log JSON dùng chung `trace_id` để tìm request tương ứng.

Trong một cửa sổ Prometheus 1 phút, p95 là 478.8 ms và avg là 255.4 ms. Chênh lệch 223.3 ms cho thấy phân phối có đuôi chậm. Số request/giây theo replica lần lượt là 8.99, 9.03. Đây là một ảnh chụp tại một thời điểm. Phân phối còn phụ thuộc vào lúc replica nhận tải và kết nối keep-alive. Input đạt 1302.8 token/s, output đạt 693.4 token/s. Input gồm system prompt, câu hỏi và tài liệu retrieval. Gọi `/metrics` qua Nginx trả HTTP 404.

### 4.2 Thí nghiệm thay đổi cấu hình và quan sát

`promtool test rules alert_rules_test.yml` trả `SUCCESS`.

| # | Thay đổi | Kết quả | Panel đối chiếu |
|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` sau 104 giây. | Error rate |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` sau 155 giây. | Latency p95/p99 |
| C | `LLM_MODEL=mock-llm-large` | Alert cost đã firing từ lượt tải trước. Riêng model lớn đạt 2.74 USD/giờ trong mẫu Prometheus. | Cost USD/giờ |
| D | Pause một replica | `AgentInstanceDown` sau 42 giây. | Instances up |
| E | `AGENT_VERSION=v1` | Prometheus thấy 3 replica v1. Alert lỗi hoặc latency đang firing trong mẫu kiểm tra gồm 0 alert. | Phiên bản agent, retrieval hit ratio |

Thời gian firing tính từ khi áp dụng cấu hình hoặc pause, theo lần đầu đọc được trạng thái `firing` qua Prometheus API. A và B được bật trong cùng lượt có tải để ghi bằng chứng hai alert firing đồng thời. Khi pause, target vẫn có trong DNS nhưng scrape thất bại. Gateway có thể trả 504 trước khi agent ghi được mã lỗi, vì vậy nên đo lỗi cả ở gateway.

Việc giảm chất lượng câu trả lời cần được phát hiện bằng eval định kỳ hoặc canary trên cùng golden dataset. Dashboard hạ tầng có thể vẫn ổn dù v1 trả ít câu đúng hơn v2.

### 4.3 Debug trace

**Trace chậm**

Trace `9f7d9b6c6c2d564379f6b157ba2a2809` có tổng thời gian 1727.35 ms. Span gọi model `chat mock-llm-small` mất 1700.02 ms (98.4% tổng thời gian).

```json
{"ts": "2026-11-26T07:51:39.205523+00:00", "level": "INFO", "service": "observable-agent", "instance": "9d3c902911bd", "event": "llm_call", "trace_id": "9f7d9b6c6c2d564379f6b157ba2a2809", "span_id": "d9a8c31841c2583b", "request_id": "b1130032be3b", "model": "mock-llm-small", "agent_version": "v2", "input_tokens": 95, "output_tokens": 55, "cost_usd": 4.7e-05, "llm_ms": 1698.9}
```

**Trace lỗi upstream**

Trace `a7c419891d6341ce6b01ecd7d66fbe16` có tổng thời gian 854.93 ms. Span gọi model `chat mock-llm-small` mất 829.09 ms (97.0% tổng thời gian).

```json
{"ts": "2026-11-26T07:52:04.093484+00:00", "level": "INFO", "service": "observable-agent", "instance": "f1edaa2511ed", "event": "llm_error", "trace_id": "a7c419891d6341ce6b01ecd7d66fbe16", "span_id": "9feb657a430f8804", "request_id": "531c810b9fa1", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

## 5. Benchmark scaling (Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 51.12 | 340 | 1800 | 2600 | 65 |
| 3 | 61.49 | 210 | 620 | 1700 | 72 |

Khi tăng từ 1 lên 3 instance, throughput đổi từ 51.12 lên 61.49 RPS và p95 thay đổi -65.6%. Mỗi lượt dùng 100 user và thời gian chờ mặc định của Locust. Tăng replica giảm áp lực mỗi instance, nhưng latency mock và tỷ lệ tiêm request chậm vẫn còn. Đây là phép so sánh dưới một mức tải cố định, nên chưa xác định được RPS bão hòa của từng cấu hình.

## 6. Kết luận

1. P99 thấy được nhóm request chậm hiếm mà average và p95 có thể bỏ qua.
2. Accuracy và cost mỗi câu đúng cho hai tín hiệu riêng về chất lượng và hiệu quả sử dụng token.
3. Metric khoanh vùng thời điểm xảy ra sự cố. Trace và log cùng ID cho biết bước nào chậm hoặc thất bại.

Nếu đưa agent lên production, nên đo thêm tỷ lệ 5xx từ gateway và mức tiêu thụ error budget theo hai cửa sổ thời gian. Tín hiệu từ gateway giúp bắt timeout bên ngoài agent.
