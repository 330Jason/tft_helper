# 聯盟戰棋小幫手（tft_helper）

手機網頁：勾選目前手上的**棋子（含星級）、裝備、海克斯增幅**與**階段**，自動依版本資料排出最適合轉的陣容，並告訴你：

- 哪些核心棋子已經有、還缺哪幾隻（主C／坦克）
- 你的成裝和散件能直接對上哪些主C裝、可以合成什麼、還差哪一個散件
- 選到的羈絆類增幅（紋章／之心／之冠）跟哪套陣容搭
- 目前羈絆啟動狀況（含紋章）

網站是純靜態頁面（`site/`），用 GitHub Pages 架設，不需要伺服器。

## 資料怎麼自動更新

`.github/workflows/update-and-deploy.yml` 每天台灣時間 03:17 自動執行（也可以在 Actions 分頁按「Run workflow」手動跑）：

1. **遊戲內容**：`scripts/build_data.py` 抓 Riot 官方 [Data Dragon](https://ddragon.leagueoflegends.com)（英文＋繁中名稱、費用、圖示）與 [CommunityDragon](https://communitydragon.org)（合成表），整理出當季的角色、羈絆、散件、成裝、紋章、聖光裝備、神器、海克斯增幅 → `site/data/game.json`。
   - Data Dragon 沒有「角色屬於哪些羈絆」和「羈絆門檻」，所以 Set 19 這部分放在 `config/set19.json`。
   - TFT 在 2026 年底改用獨立客戶端，CommunityDragon 目前停在 Set 18；等它更新到新賽季，程式會自動改用它的完整資料。
   - **下一個賽季（Set 20）開始時**，如果 CommunityDragon 還沒跟上，需要新增 `config/set20.json`（格式照抄 set19），不然網站還是能用，只是看不到羈絆。
   - `debug/cdragon_summary.json` 記錄每天抓到的原始資料概況，方便除錯。
2. **陣容強度**：
   - 有設定 `RIOT_API_KEY` 時：`scripts/riot_stats.py` 抓高分段（預設台服＋韓服的大師以上）對局，自動統計陣容、主C出裝、平均名次 → `site/data/stats.json`，累積到足夠場數後自動取代初始陣容庫。
   - 沒有 key 時：使用 `config/curated_comps.json`（19.1 版本的初始陣容庫）。
3. 資料有變動就自動 commit，然後部署到 GitHub Pages。

## 接上 Riot API（讓陣容強度也自動更新）

1. 到 <https://developer.riotgames.com> 用 Riot 帳號登入，申請 **Personal API Key**（Register Product → Personal API Key，說明寫「個人用的 TFT 陣容統計」即可）。開發用的 Development key 每 24 小時會過期，不適合排程。
2. 拿到 key 後，到這個 repo 的 **Settings → Secrets and variables → Actions → New repository secret**，名稱填 `RIOT_API_KEY`，值貼上 key。
3. （選用）在同一頁的 **Variables** 分頁新增 `RIOT_PLATFORMS`，例如 `tw2,kr,jp1`。
4. 到 Actions 分頁手動跑一次，之後每天自動執行。

> 依照 Riot TFT 開發者政策：本專案**不計算、不顯示增幅勝率或增幅平均名次**；增幅只用來判斷「常跟哪套陣容一起出現」。

## 手動調整初始陣容庫

編輯 `config/curated_comps.json`，名稱用英文（跟遊戲英文名相同）。同名角色可用 `名稱@羈絆` 指定，例如 `Akali@K/DA`。存檔 push 後 Actions 會自動重建。

## 本機開發

```bash
python3 tests/make_fixture.py /tmp/fx          # 產生假資料（離線測試用）
python3 scripts/build_data.py --local /tmp/fx  # 用假資料建 site/data
node tests/engine.test.mjs                      # 推薦引擎測試
python3 -m http.server -d site 8000             # 打開 http://localhost:8000
```

> 注意：用假資料建出來的 `site/data` 不要 commit，正式資料由 Actions 產生。

---

聯盟戰棋小幫手 isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
