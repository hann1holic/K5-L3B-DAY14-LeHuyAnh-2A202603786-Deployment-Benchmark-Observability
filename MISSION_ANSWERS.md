# Day 14 — Mission Answers

## Part 1 — Localhost vs Production

### Exercise 1.1 — Anti-patterns

1. API key và chuỗi kết nối database được ghi thẳng trong mã nguồn.
2. Log `print()` ghi cả key và nội dung câu hỏi. Credential có thể bị lộ khi thu thập log.
3. Port 8000 và host `localhost` cố định, nên container hoặc nền tảng cloud khó định tuyến vào ứng dụng.
4. `reload=True` khởi động lại ứng dụng khi file thay đổi, phù hợp cho vòng lặp phát triển.
5. Thiếu `/health` và `/ready`, nên nền tảng không phân biệt được process đã chết với một dependency bị lỗi.
6. Thiếu quản lý tài nguyên theo vòng đời ứng dụng. Khi dừng process, ứng dụng không có chỗ đóng kết nối có kiểm soát.

### Exercise 1.2 — Chạy bản develop

`question` được khai báo là tham số chuỗi, vì vậy bản develop đọc nó từ query string. Lệnh theo chữ ký endpoint là `curl -X POST "http://localhost:8000/ask?question=Hello"`. Trong lượt chạy, query string trả **200** và request chỉ gửi JSON trả **422**. Bản production trả **200** cho `/health`, `/ready` và `/ask` với JSON.

### Exercise 1.3 — So sánh

| Khía cạnh | Develop | Production | Tác động |
|---|---|---|---|
| Cấu hình | Giá trị trong code | Đọc từ environment và có template | Một bản build có thể chạy ở nhiều môi trường |
| Bind và port | `localhost:8000` | Host và port cấu hình được | Cho phép proxy và nền tảng cloud kết nối |
| Health | Chỉ có route gốc | Có `/health` và `/ready` | Có tín hiệu riêng cho restart và định tuyến |
| Log | `print()`, có log key | Log dạng JSON và log độ dài câu hỏi | Dễ lọc sự kiện và hạn chế lộ dữ liệu |
| Shutdown | Thiếu cleanup của app | Uvicorn và FastAPI lifespan | Request đang chạy có thời gian hoàn thành trước khi đóng tài nguyên |

## Part 2 — Docker

### Exercise 2.1 — Đọc Dockerfile

1. Bản develop dùng `python:3.11`.
2. Working directory là `/app`.
3. `COPY requirements.txt` trước mã nguồn để Docker có thể dùng lại layer cài dependencies khi chỉ đổi code.
4. `ENTRYPOINT` chọn chương trình chính của container. `CMD` cung cấp lệnh mặc định hoặc các đối số mặc định cho `ENTRYPOINT`. Đối số sau tên image khi chạy có thể thay thế `CMD`.

### Exercises 2.2–2.3 — Build, chạy và so sánh kích thước

Ở bản production, stage builder cài dependencies vào virtual environment. Stage runtime dùng base slim, copy môi trường đã cài và mã nguồn cần thiết. Build context của cả hai lệnh là thư mục gốc repo để các đường dẫn `COPY` được tìm thấy.

| Image | Dung lượng theo `docker image inspect .Size` | `docker image ls` | HTTP |
|---|---:|---:|---|
| Develop | 426,32 MB | 1,67 GB | `/health` 200, `/ask?question=Hello` 200 |
| Production | 57,41 MB | 240 MB | `/health` 200, `/ask` 200 |

Theo byte của `.Size`, image production nhỏ hơn **86,53%**. Cột `docker image ls` ghi cách Docker Desktop hiển thị dung lượng trên máy.

### Exercise 2.4 — Docker Compose

```text
Client → Nginx → Agent
                   ├─→ Redis (cache và state)
                   └─→ Qdrant (vector store)
```

Các service dùng tên DNS nội bộ trong Compose. Nginx công bố cổng HTTP cho client. Agent dùng `redis:6379` và `qdrant:6333` trên network Compose.

Kiểm tra qua Nginx trên port 18024 cho kết quả `GET /health` **200** và `POST /ask` **200**. Cả bốn service đều khởi động. Docker Hub trả 429 khi pull Qdrant, nên lượt chạy dùng image Qdrant cùng tag `v1.9.0` qua mirror GCR.

## Part 3 — Cloud Deployment

### Exercises 3.1–3.2 — Railway và Render

Agent đã deploy trên Render. [https://k5-l3b-day14-lehuyanh-2a202603786.onrender.com](https://k5-l3b-day14-lehuyanh-2a202603786.onrender.com)

Xem [DEPLOYMENT.md](DEPLOYMENT.md) để biết kết quả kiểm tra và cách gọi API.

| Cấu hình | Railway | Render |
|---|---|---|
| Build | `builder = "DOCKERFILE"` và cấu hình thư mục gốc service trên Railway | Dịch vụ `runtime: docker`, liệt kê root, Dockerfile và context trong Blueprint |
| Health | `[deploy].healthcheckPath` | `services[].healthCheckPath` |
| Redis và key | Biến tham chiếu tới Redis và key đặt trong Railway Variables | Blueprint sinh key và yêu cầu nhập URL Redis |
| Port | Nền tảng cấp `PORT` | Nền tảng cấp `PORT` |

### Exercise 3.3 — Cloud Run

Cloud Build cài dependencies và chạy pytest trước khi build image.
Nếu test qua, pipeline build image với tag commit và `latest`, rồi push lên registry.
Bước cuối triển khai tag commit lên Cloud Run và đọc secret từ Secret Manager.
`service.yaml` mô tả cấu hình runtime, bao gồm container, resource, autoscaling và probe.

## Part 4 — API Security

### Exercise 4.1 — API key

Bản develop đọc header `X-API-Key` ở dependency trước handler. Thiếu hoặc sai key bị từ chối. Với agent Part 6, thay `AGENT_API_KEY` ở môi trường triển khai, khởi động lại service và cập nhật các client dùng key đó.

### Exercises 4.2–4.3 — JWT và rate limit

Bản JWT phát token tại `POST /auth/token`. Client gọi `/ask` với `Authorization: Bearer <token>`. Server kiểm tra chữ ký, hạn token và role. Bản demo đếm timestamp theo sliding window 60 giây trong một deque, với 10 request/phút cho user và 100 cho admin. Tầng admin chỉ được chọn dựa trên role từ JWT đã xác thực. Agent Part 6 dùng sorted set trong Redis và một thao tác Lua để kiểm tra và ghi request nguyên tử giữa các worker.

```text
API key develop, thiếu key: 401
API key develop, đúng key: 200
JWT, POST /auth/token: 200
JWT, /ask thiếu Bearer token: 401
JWT hợp lệ, request 1–10: 200
JWT hợp lệ, request 11–12: 429
```

### Exercise 4.4 — Cost guard

Ở Part 4, `monthly_budget.py` giữ trước chi phí ước tính theo người dùng. Key Redis mang kỳ tháng UTC và hết hạn đầu tháng kế tiếp. Lua kiểm tra ngưỡng 10 USD và cộng chi phí trong cùng thao tác. Khi cấu hình `REDIS_URL`, request vượt ngưỡng trả 402. Lượt test dùng Redis thật ghi nhận tài khoản đã hết ngân sách trả 402, tài khoản còn ngân sách trả 200 và key có TTL.

Agent Part 6 ước tính token từ số từ của mock LLM và cộng chi phí vào Redis theo ngày và tháng UTC. Hai counter được cập nhật trong cùng transaction và hết hạn ở ranh giới kỳ. Nếu tổng đã chạm ngưỡng cấu hình, `/ask` trả 402 trước khi gọi mock. Một số request chạy đồng thời gần ngưỡng vẫn có thể được chấp nhận trước khi request trước đó ghi chi phí. Với ngân sách cần giới hạn cứng, có thể giữ trước chi phí dự kiến bằng thao tác nguyên tử và đối soát với usage thật sau khi gọi model.

## Part 5 — Scaling & Reliability

### Exercises 5.1–5.2 — Probe và shutdown

`/health` báo process còn phục vụ HTTP. `/ready` ping Redis và trả 503 nếu Redis lỗi. Khi nhận SIGTERM, Uvicorn ngừng nhận kết nối mới và đợi request đang chạy trong thời gian cho phép, sau đó lifespan đóng Redis client.

### Exercises 5.3–5.5 — Stateless, cân bằng tải và thử nghiệm

State trong RAM chỉ thuộc một instance. Nếu request kế tiếp được chuyển qua instance khác hoặc instance ban đầu restart, state đó sẽ mất. Lưu vào Redis cho phép nhiều instance đọc cùng state. Trong mẫu Part 5, Nginx lấy các đích từ DNS Compose và trả `X-Served-By`. Ứng dụng trả `served_by` để đối chiếu instance với session.

`test_stateless.py` gửi 5 request qua Nginx, đi qua đủ **3 instance** và đọc lại **10 message** của cùng session.

Trong lượt failover, 8 request được phân phối **3 / 3 / 2**. Sau khi dừng một instance đã nhận request, instance khác xử lý được request tiếp theo với cùng session. History từ **16** tăng lên **18 message**. Nginx dùng `resolve` và shared upstream zone để cập nhật endpoint theo Docker DNS, cùng connect timeout 2 giây để bỏ qua kết nối không thiết lập được.

## Part 6 — Production readiness

Bài chấm chạy trong Ubuntu WSL với Docker Engine 29.4.3 và Redis tạm của checker. Image đo được **63 MiB** theo script. Khi Redis mất kết nối, `/ready` trả 503 và `/health` vẫn 200. Sau khi restart agent, rate-limit state vẫn trả 429. Test SIGTERM hoàn thành request đang chạy và thoát mã 0. Lệnh `docker stop` mất 0,8 giây.

```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

## AI log

- Yêu cầu Codex kiểm tra repo và hỗ trợ hoàn thành lab. Codex đọc rubric, triển khai agent Part 6 và soạn bản nháp câu trả lời từ mã nguồn và các phép chạy cục bộ.
- Codex chạy script chấm, benchmark và eval, sử dụng output thực tế để điền số liệu. Các phép kiểm tra do Codex chạy được ghi tại các mục tương ứng.
- Tôi trực tiếp tạo Redis và Web Service trên Render, cấu hình biến môi trường `REDIS_URL` và `AGENT_API_KEY`, rồi dùng PowerShell kiểm tra `POST /ask` với API key. Kết quả trả HTTP 200 và tôi chụp lại để làm minh chứng.
