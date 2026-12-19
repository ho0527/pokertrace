# backend/api

## 用途

後端 API 模組，包含登入/使用者、聯絡訊息、場次、聘用人員、牌桌、座位、手牌、計時器、GTO/工具、協會與 Swagger/OpenAPI 等端點。

## 主要檔案

- `authhelper.py`
- `batch.py`
- `club.py`
- `contact.py`
- `gto.py`
- `hand.py`
- `initialize.py`
- `notification.py`
- `seating.py`
- `seatlock.py`
- `series.py`
- `session.py`
- `sessionplayer.py`
- `staff.py`
- `structureparse.py`
- `swagger.py`
- `table.py`
- `timer copy.py`（舊備份/參考檔，正式邏輯以 `timer.py` 為準）
- `timerwebsocket.py`
- `timer.py`
- `type.py`
- `url.py`
- `user.py`

## 子資料夾

- 無固定子資料夾。

## 維護備註

- 協會自訂排序（測試機）：`getclublist` 依 `sortorder,id` 回傳；`PUT editcluborder` 接收完整 `clubidlist` 與讀取時的 `previousidlist`。只可重排自己的有效協會；原順序或成員已更新回 409。新增、刪除與排序均先鎖擁有者 user 列，新增置尾。需要先執行包含 `club.sortorder` 的 schema 同步。

- 修改既有檔案前，依根目錄 `AGENTS.md` 的規則建立 `_old_tN` 備份。
- 前端維持 HTML、CSS、JS 分離；後端 API 維持 `{"success": true/false,"data": ...}` 回傳慣例。
- 權限相關修改要同時檢查前端顯示與後端驗證，不只改按鈕。
- API 路由集中於 `url.py`，`pokertrace/urls.py` 只負責 include `api.url`。
- `user.py` 提供登入、註冊、使用者資料、後台使用者管理與語言/計分牌設定等功能。
- `user.py` 的 `deleteuseraccount`（`DELETE /deleteuseraccount`）是使用者「自行刪除帳號」端點：需 body 帶 `confirmtext`（本人玩家 ID）驗證，於單一交易內「硬刪除」本人擁有的場次資料樹、報名、聘用、通知、設定與 user 本體；別人場次中的歷史手牌/座位列保留但去識別化（`userid`/`name` 清空），`auditlog`/`apilog` 保留供稽核。與管理員軟刪除的 `deleteuser/<userid>` 不同。
- `contact.py` 提供前台聯絡訊息新增與後台查詢、回覆、狀態更新；站方通知依收件管理員的資料庫語言寄中文或英文，後台回覆依留言者帳號語言寄送，找不到語言設定時回退中文。
- `sessionplayer.py` 是目前報名工作台 `frontend/register.html` 的主要資料來源，包含報名、取消、確認、晉級、財務與座位操作。
- `registersessionplayer/<sessionid>` 接受工作人員送出的可選 `note`，作為該次 buy-in 備註；重新入場會以本次內容覆寫，空白會清除。選手自行報名仍不提供工作人員備註。
- `sessionplayer.py` 的報到核對有兩支：`getcheckininfo/<sessionplayerid>`（掃收據 QR 用，`sessionplayer.id`）與 `getcheckininfobyentry/<sessionid>/<entryno>`（工作人員照收據手動輸入用，`entryno` 是收據上的「入場編號」＝`sessionplayer.serialno`）。入場編號只在單一場次內唯一，所以第二支一定要帶 `sessionid`。兩支共用 `CHECKININFOSELECT` 與 `_checkininfodata()`，回傳結構與權限（本人／場次擁有者／管理員／該場員工）完全一致；查無資料一律回 `ERROR_registration_not_found`，不回會誤導的 `ERROR_session_not_found`。
- `sessionplayer.py` 的 `randomizesessionplayerseats/<sessionid>`（PUT）依 `mode` 分為 unseated／selected／balanced／unseatall。串接場次（`session.linkuser=true`）操作 `sessionplayer.tableid/seatno`；手動場次（`linkuser=false`）的座位存在 `seating` 表，目前只支援 `unseatall`：比照 `mergetableplayers` 非 linkuser 清桌作法，把該場次所有牌桌（含已關閉桌）的 seating rows 軟刪並回傳 `unseatedcount`（依 `tablecurrentplayers` 有選手的座位數計）；其餘 mode 在手動場次回 `ERROR_request_data_type_error`，不做只改 `sessionplayer` 欄位的假成功。
- `hand.py` 支援統一手牌協作：公共手牌可用 `selfseating=0`，玩家私有底牌與私人備註存於 `handplayercard`，只由 `editmyhandcard` 更新本人資料。
- `hand.py` 的快速手牌可帶 `quicknetchange`（座位號字串對應帶正負號的整數）；資料沿用 `adjustmentsjson` 保存並在讀取時還原，明確結果優先於牌局細節，沒有此欄位的舊快速手牌維持原計算。
- 新版個人速記使用 `newhand` 和 `edithand` 的 `quickcapture`，檢討獨立使用 `quickcapturereview`。以 `recordtype=quickhand`、`exceptiontype=quickcapture` 標記，內容保存在既有 `adjustmentsjson`。只有紀錄者可讀寫。 `gethandlist?quickcapture=1` 回傳本桌個人摘要。記錄不產生正式下注或座位結算，不進入轉播、籌碼快照或既有輸贏統計。
- `hand.py` 另提供 `getsessionchips`（需可讀取該場手牌者），回傳場次計分牌面額與顏色，供手牌動畫回放（`handreplay.js`）的下注計分牌上色。
- `gto.py` 提供 `solveflop`，前端由 `frontend/tool/range.html`（載入 `gto.js`）使用；`hand.py` 仍提供 `equity` 與 `solvehandwinner`。
- `preflopsolver.py` 提供翻前多街試算佇列：`queuepreflopsolve` 接受 2–9 人的半盲計分牌向量；2MAX 可附上 `matchup`，格式為「較後位置 3-bettor v 較前位置 opener」，目前涵蓋 36 組位置對位，省略時仍用 BTN/SB 對 BB 基準。9MAX 使用完整九座位計分牌向量。`getpreflopsolve/<jobid>` 讀取狀態與結果，`resumepreflopsolve/<jobid>` 允許原來源 IP 從已提交 checkpoint 續跑資源上限停止的工作（最多三次，須先有檢查點）。多個 Uvicorn worker 中，僅取得跨行程鎖的消費者會在領取工作後載入牌局與 solver 核心；其他 worker 不常駐求解模組。worker 領取佇列工作前先檢查 RSS、程序私有記憶體、實體 RAM、可用提交量與磁碟；單程序 RSS／私有記憶體上限為 512／768 MiB，實體 RAM／可用提交量／磁碟安全底線為 12／16／10 GiB。求解執行緒以單一 CPU 執行緒 10% 使用率作軟性節流目標，並由 solver 核心每 2,000 個 traversal node 檢查資源；這不是作業系統硬性 CPU 限額。新工作遇到資源安全門檻時留在佇列並等待恢復；執行中的工作超過單程序限額或無法讀取私有記憶體時會停止並標記為資源受限，只保留最近完成的檢查點，原來源 IP 可手動續跑。API 目前使用 `initial` 翻後尺寸樹（33%、75%、125% 底池與全下）；`gtoprefloppilot.py` 可分別試算 `initial` 與 `expanded` 樹，並以共同種子比較所有翻前決策頻率及平均 EV 的保守 95% 差異上界。結果另以三種子頻率、平均策略 EV 信賴區間及完整覆蓋檢查評估；只有每筆評估手牌皆有策略覆蓋時才報告整體 EV 半寬，覆蓋不足時只保留診斷且不填入整體信賴半寬。尚未完成單方最佳回應 EV 門檻前，回傳結果固定標為未驗證。`gtopreflopexport.py` 僅在品質 gate 與策略綁定的偏離收益證書通過後輸出情境化 schema v2；`gtoprefloppilotexport.py` 將有完整證書及 EV 的 pilot 報告匯出成逐種子原始檔，`gtopreflopmanifest.py` 再於全部 pilot 與 1,714 個批次結果通過逐檔稽核後組裝 manifest。最佳回應計算仍未完成，現有 pilot 報告不含匯出所需證書，故目前不會產生可驗證資料。模型、位置對位及結果 schema 版本納入快取鍵與 gzip checkpoint。工作、快取及 checkpoint 存在 `backend/log/preflopsolve/`，隨測試機服務啟動並由跨行程檔案鎖限制為單一消費者。
- `table.py` 的 `newtable` 支援 `rangestart` / `rangeend`，可一次建立連續編號的多個牌桌；未提供範圍時仍維持單桌新增。
- `table.lockedseatlist` 儲存該桌鎖定座位號；`seatlock.py` 統一解析與驗證。`edittablesetting` 只允許鎖定空位，`savetableplayers`、`editsessionplayerseat`、`newseating` 拒絕把選手放入鎖定位，隨機排座、移桌、併桌與刪除手牌後的自動回座也一律排除鎖定位；多桌看板的 `empty` 不含鎖定位。
- `table.py` 的 `closetable/<tableid>`（POST，body `{"closed": true|false}`）設定/清除 `table.closedtime`（NULL=開放）。已關閉的桌不可作為併桌目標（`mergetableplayers` 回 `ERROR_table_closed`）、不參與 `randomizesessionplayerseats` 的自動排座（balanced 直接排除、指定單桌回錯誤）、`seating.newseating` 拒收新的入座記錄（leave 不擋）、`hand.deletehand` 的自動回座也會略過；操作者逐一手動指定的 `editsessionplayerseat`／`savetableplayers`／`movetableplayer` 不受限。`mergetableplayers` 成功時回傳 `moves` 搬動明細（含原桌位與新桌位），供前端顯示併桌去向。
- `user.py` 的 Google 登入只以經驗證 token 的 `sub` 對應 `user.uid`；可編輯的聯絡 email 不是帳號合併依據。
- `timer.py` 管理 timer 設定、級別、payout、玩家狀態；`timerwebsocket.py` 同步計時器與手牌相關 WebSocket 更新，每次寫入與事件送出前會重查目前權限。
- `series.py` 提供系列賽（Series）功能：把多個場次歸為一包做跨場次彙總與排行榜，對應前端 `serieslist.html`／`series.html`。
- `batch.py` 提供批量建立多日賽：一次建好整棵晉級樹的所有場次並串接多日賽關聯與系列賽，對應前端 `batchcreate.html`。
- `notification.py` 提供站內通知中心與 Web Push：通知列表、未讀數、標為已讀／全部已讀、刪除、裝置訂閱管理與測試推播，對應前端 `notification.html`。VAPID 私鑰放在 `backend/vapid_private.pem` 或由 `VAPID_PRIVATE_KEY_FILE` 指定，不可進版控。
- `structureparse.py` 提供盲注結構文字解析，供結構編輯頁匯入使用。
- Swagger 文件在 `/swagger/`，OpenAPI JSON 在 `/swagger.json`。目前由 `swagger.py` 掃描 `url.py` 的路由自動產生基本文件，不需要額外 pip 套件。
- 三個種子的頻率 gate 通過後才執行平均策略 EV 抽樣；未通過時略過此階段並保留 null 評估結果，整批仍不會通過品質 gate。翻前平均策略 EV 使用 169 種起手牌類別分層抽樣，並依每類實際組合數加權。只有所有評估手牌均有策略覆蓋、且每類至少 30 筆時才計算整體 EV 95% 半寬；否則保留診斷並省略估計值。每種子目前抽樣 1,000 筆，平均每類約 5–6 筆，因此不會自動提高負載，也不會產生 EV 信賴半寬。
- `cancelpreflopsolve/<jobid>` 僅接受原來源 IP 的 POST 停止要求；排隊工作立即取消，執行中工作最多每 32 次迭代或評估樣本檢查一次，取消後不匯出範圍、不寫入結果快取。服務意外重啟時，已收到取消要求的執行中工作會標為取消，不會重新排隊。
- `python backend/tool/testpreflopsolver.py` 使用假 solver 驗證頻率 gate 失敗時略過三種子 EV 評估、通過時才載入三個完成的 SQLite nodecache 評估；不執行真實牌局迭代。
- `gtoprefloppilot.root_frequency()` 的預期根情境數欄位名為 `expectedcontextcount`；API 結果將其映射為 `expectedrootcontextcount`。
- `python backend/tool/testsecurityreview.py --selftest` 會驗證 email 不會觸發帳號合併、WebSocket 每次重驗權限、遷移失敗時保留舊欄位，並確認備份腳本的預設庫名來自本機設定。
- 若本目錄用途或重要檔案改變，請同步更新本 README 與 `AGENTS.md`。
