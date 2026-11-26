# Day 14 — Deployment

**Trạng thái** — Agent có cấu hình Railway và Render. URL public và bằng chứng dashboard sẽ được bổ sung sau khi triển khai bằng tài khoản cloud.

## Railway

- Tạo service agent từ repo trong project có Redis và đặt Root Directory thành `/06-lab-complete`, Config File Path thành `/06-lab-complete/railway.toml`.
- Đặt `REDIS_URL` tham chiếu tới `REDIS_URL` của service Redis cùng project. Đặt `AGENT_API_KEY` bằng key riêng qua Variables.
- Đặt `ENVIRONMENT=production`. `PORT` do nền tảng cấp. Có thể đặt thêm `RATE_LIMIT_PER_MINUTE`, `MONTHLY_BUDGET_USD`, `DAILY_BUDGET_USD` và `LOG_LEVEL` để override mặc định.
- Tạo public domain cho agent trong mục Networking.

## Render

Dùng Blueprint `06-lab-complete/render.yaml`. Blueprint triển khai web service Docker trên gói Free và sinh `AGENT_API_KEY`. Đặt `REDIS_URL` bằng Internal URL của Render Key Value cùng region. Có thể tham khảo [cú pháp Blueprint](https://render.com/docs/blueprint-spec) và [kết nối Key Value](https://render.com/docs/key-value).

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

Mã kỳ vọng theo thứ tự là `200 / 200 / 401 / 200`. Bằng chứng cloud gồm `screenshots/dashboard.png`, `screenshots/running.png` và `screenshots/test.png`.
