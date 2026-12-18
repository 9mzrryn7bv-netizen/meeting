# 116年 (2027) 早會行事曆 — 線上協作版

- 1月～12月完整工作月（依官方 26 號～次月 25 號順延規則）＋ 2027 輪值總表
- 支援所有人線上點擊直接修改、即時同步
- 一鍵匯出 2x 高解析度 PNG（適合傳 LINE 群組）與最新 Excel（`.xlsx`）

## 部署至 Vercel（30 秒上線）
1. 登入 [Vercel](https://vercel.com/new)，選擇匯入本 GitHub Repo（`meeting`），直接點 **Deploy** 即可產生公開連結。
2. **啟用永久雲端多人同步儲存（重要）**：
   - 進入該專案的 Vercel Dashboard → **Storage** → **Create Database** → 選擇 **Upstash Redis**（免費方案即可）→ 綁定到此專案並點 **Redeploy**，即可永久保存所有人的編輯紀錄。
