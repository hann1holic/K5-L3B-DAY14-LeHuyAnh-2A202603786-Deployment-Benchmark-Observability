# Day 14 — Deployment

**URL public (Render)** — [https://k5-l3b-day14-lehuyanh-2a202603786.onrender.com](https://k5-l3b-day14-lehuyanh-2a202603786.onrender.com)

**Trạng thái** — Render báo deploy thành công. Kiểm tra trực tiếp ngày 26/11/2026 ghi nhận `GET /health` trả **200**, `GET /ready` trả **200** `POST /ask` thiếu API key trả **401** và `POST /ask` có API key trả **200**.

## Railway

- Tạo service agent từ repo trong project có Redis và đặt Root Directory thành `/06-lab-complete`, Config File Path thành `/06-lab-complete/railway.toml`.
- Đặt `REDIS_URL` tham chiếu tới `REDIS_URL` của service Redis cùng project. Đặt `AGENT_API_KEY` bằng key riêng qua Variables.
- Đặt `ENVIRONMENT=production`. `PORT` do nền tảng cấp. Có thể đặt thêm `RATE_LIMIT_PER_MINUTE`, `MONTHLY_BUDGET_USD`, `DAILY_BUDGET_USD` và `LOG_LEVEL` để override mặc định.
- Tạo public domain cho agent trong mục Networking.

## Render

Web Service dùng Docker, thư mục gốc `06-lab-complete` và gói Free. `REDIS_URL` dùng Internal URL của Render Key Value cùng region. `PORT` do Render cấp. `AGENT_API_KEY` là biến dùng để xác thực `POST /ask`. [Kết nối Key Value](https://render.com/docs/key-value)

## Kiểm tra HTTP

Đặt `BASE` và `AGENT_API_KEY` trong môi trường shell trước khi chạy. Các lệnh chỉ in mã trạng thái.

```bash
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'
```

Mã kỳ vọng theo thứ tự là `200 / 200 / 401 / 200`. Bằng chứng cloud

- [Trang tổng quan Render](screenshots/dashboard.png)
- [Deploy thành công](screenshots/running.png)
- [API có xác thực trả HTTP 200](screenshots/test.png)
