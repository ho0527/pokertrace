# frontend

## 用途

場次列表的盈虧欄：本人主辦的私人牌局顯示紅色「私人」（英文 Private），其他本人主辦場次顯示黃色「主辦」。桌機、手機與匯出共用 `sessionlist.js` 的 `getprofitdata()`。

新增／複製主辦牌局時，「私人牌局」可在「使用者連結」未勾選時獨立勾選並儲存；「開放報名」仍需要使用者連結。

前端靜態 HTML/CSS/JS，負責登入、個人檔案、場次、報名工作台、牌桌、手牌、計時器控制端、顯示端、GTO / 翻牌解算入口與工具頁。

`tool/rangepicker.html` 是 13×13 德州撲克起手牌範圍選取器，可用三色標記、複製文字範圍，並匯入或匯出 `.poker` 配置。

手機版的 `date`、`time`、`datetime-local` 與 `month` 欄位由 `initialize.js` 共用捲輪燈箱選取；確定後寫回原欄位並觸發既有事件，取消不改值，桌面保留原生選擇器。燈箱樣式位於 `index.css`。

`quickhand.html` 是牌桌內的德州撲克單街速記。沿用牌桌本人座位和盲注，可在沒有排座時只填本手人數與部分對手。底牌與公共牌可選牌或手打簡記，儲存後可從同桌清單補完及檢討。紀錄與分析僅紀錄者可讀寫。其他遊戲及原有淨增減紀錄使用 `quickhandlegacy.html`。逐人快速結果彙總仍只計入舊流程明確填寫的 `quicknetchange`。

`tool/range.html` 的翻前採矩陣優先版面：先選情境並看起手牌，再展開對戰樹逐步走線。矩陣前方會顯示 `verify:preflop` 目前 13 項策略審閱提示。B1 已改用現行 blocker-aware 模型計算每手平均 EV regret，出貨的 2MAX push/fold 已通過，因此不再列為 NG；這次只修正檢查基準，沒有改寫策略資料。

`tool/range.html` 的多街試算區依桌型提供兩種輸入：2MAX 可選 36 組「3-bettor 對 opener」位置對位，座位計分牌依開池者、3-bettor 順序輸入；省略對位參數的 API 基準仍是 BTN/SB 對 BB。位置模型會納入盲注死錢與翻後行動順序。9MAX 可輸入 UTG 至 BB 各自的計分牌。工作狀態、每種子迭代進度與結果存在後端 `backend/log/preflopsolve/`，相同模型設定、位置對位與計分牌向量會命中快取；試算結果提供各位置混合頻率及品質門檻，不通過全部門檻時只顯示診斷指標、不顯示範圍矩陣，也不回退到舊資料。翻後牌面抽象可選完整牌面或群組抽象；測試機 worker 對程序 RSS、可用實體 RAM、可用提交量、磁碟及 CPU 設限。

## 失效連結

頁面的必要資料查無或目前帳號無法檢視時，沿原有導覽層級回到最近能開啟的頁面。手牌頁帶上牌桌與場次 ID，讓失效的手牌能回到牌桌「手牌」，失效的牌桌則能回到場次「牌桌」。缺少上層 ID 或上層場次也失效時，回到場次列表。從系列賽開啟的場次失效時，優先回到原系列賽。系列賽失效時回到系列賽列表。

`initialize.js` 的 `ptresourceback()` 用替換目前歷史紀錄的方式跳轉。目的頁確認能開啟後呼叫 `ptshowresourceback()`，以現有通知元件顯示原始原因一次。新增同類頁面時，在必要資料的載入處理使用這兩個函式。連線失敗、逾時與一般表單錯誤各自沿用頁面的錯誤處理。

## 主要檔案

主儀表板已移除「上次操作頁」區塊及同名快速入口，快速入口維持三張角色相關卡片。系列賽排行榜分頁沿用共用切換器，容器以 flex 置中並允許換行。手牌詳情用 `data-mobilepagetitle` 指定手機導覽標題；手機導覽按鈕三欄、其餘操作二欄，總底池摘要佔滿一列，桌機保留五欄摘要。這些排版規則位於 `handdetail.css`。

協會管理的握柄以較小的 32px 外觀呈現，保留 44px 操作範圍。統計改為清單上方的「協會統計：總協會數 N」小區塊，不再顯示篩選後數量；排序草稿固定提示「已改變顯示順序，尚未儲存」。拖曳時整列浮起跟隨，相鄰列會平移讓位。手機底部提示置中，取消／儲存以 1fr 1fr 等寬佔滿；衝突時重新載入另佔完整一列。

協會管理一次顯示完整清單、不分頁。直接拖拉左側握柄調整順序（手機支援觸控拖拉，鍵盤可聚焦握柄後按上／下）；有變動才顯示底部「儲存排序／取消」列，取消還原，儲存後由後端保存。搜尋／欄位排序時先按「顯示全部／自訂順序」才可拖拉；有草稿時暫停搜尋與增改刪。新增／編輯場次、批次建立與篩選的協會選單共用同一順序。排序失敗保留草稿，遇到其他分頁更新需重新載入。頁面樣式在 `clublist.css`。2026-10-29 依使用者指示同步正式機，僅套用協會排序相關變更。

頁面與共用模組（本目錄頂層；工具頁另在 `tool/` 子資料夾，GTO 求解器頁為 `tool/range.html`，載入頂層 `gto.js`）：

- `admin.html`
- `admin.js`
- `batchcreate.html`
- `batchcreate.js`
- `benefit.html`
- `benefit.js`
- `carddisplay.css`
- `checkin.html`
- `checkin.js`
- `clublist.html`
- `clublist.js`
- `contact.html`
- `contact.js`
- `contactadmin.html`
- `contactadmin.js`
- `control.css`
- `control.html`
- `control.js`

`control.html` 底部另有一組不連動主賽事時鐘的短秒計時器，提供 10、15、20、30 秒預設值；點預設值或綠色按鈕會立即從所選秒數重新倒數，次要按鈕負責暫停／繼續，倒數顯示到小數一位。
- `display.css`
- `display.html`
- `display.js`

手數級別的控制端與顯示端皆顯示剩餘手數（目標手數減已完成手數），不顯示「已完成 / 目標」。控制端的「＋」增加剩餘手數、「－」減少剩餘手數；主按鈕在手數模式顯示「下一手牌」，作用與「－」相同，每按一次減少一手，減至零時自動進入下一項。顯示端的手數標籤固定使用 `HAND`。若目前到下一個休息前全部都是有目標的手數級別，Next Break 會改顯示 `IN X HAND`（不使用複數 `HANDS`）；只要混入分鐘級別就維持時間倒數。
- `edittable.html`
- `edittable.js`
- `follow.js`
- `gto.js`
- `gtoante.js`
- `gtodata.js`
- `gtomultiwaycall.js`
- `guide.html`
- `guide.js`
- `handdetail.css`
- `handdetail.html`
- `handdetail.js`
- `handreplay.js`
- `index.css`
- `index.html`
- `index.js`
- `initialize.js`
- `main.html`
- `main.js`
- `newedithand.css`
- `newedithand.html`
- `newedithand.js`
- `newsession.html`
- `newsession.js`
- `newtable.html`
- `newtable.js`
- `notification.html`
- `notification.js`
- `offline.html`
- `payoutedit.html`
- `payoutedit.js`
- `pokertable.css`
- `print.css`
- `print.js`
- `privacy.html`
- `profile.html`
- `profile.js`
- `qrcode.js`
- `quickhand.html`
- `receipt.css`
- `receipt.html`
- `receipt.js`
- `register.html`
- `register.js`
- `scan.html`
- `scan.js`
- `series.html`
- `series.js`
- `serieslist.html`
- `serieslist.js`
- `session.html`
- `session.js`
- `sessionlist.html`
- `sessionlist.js`
- `sessionseries.js`
- `shortdeckdata.js`
- `signin.html`
- `signin.js`
- `signup.html`
- `signup.js`
- `stackadjust.html`
- `stackadjust.js`
- `staffverify.html`
- `staffverify.js`
- `structure.html`
- `structure.js`
- `structureedit.html`
- `structureedit.js`

`structureedit.html` 的「快速套用」可統一設定所有 Level 的分鐘或目標手數；套用分鐘會把所有 Level 切回計時模式，套用手數則會把所有 Level 切成手數模式。Ante 狀態按鈕在所有 Level 都已有 ante 時會全部關閉，否則會全部開啟並把各級 ante 設成該級大盲。
- `sw.js`
- `table.html`
- `table.js`
- `tableboard.html`
- `tableboard.js`

`table.html` 的牌桌設定可鎖定特定座位。鎖定位在多桌看板以琥珀色顯示，且報名工作台、隨機排座、移桌與併桌都不會把選手排入該座位。
- `tailwind.css`（Tailwind 建置產物，由 `npm run build:css` 產生，必須進版控；不要手改）
- `terms.html`
- `tool.css`
- `tooldata.js`（`TOOLITEMLIST` 工具總覽資料來源）
- `toollist.html`
- `toollist.js`
- `translate.js`

## 子資料夾

- `handgame/`：各牌型的**中繼資料註冊表**（`holdem`、`omaha`、`omaha5`、`shortdeck`、`stud`、`razz`、`a5draw`、`deuce7draw`），共登錄 12 種牌型 code。每個檔只呼叫 `handgame.js` 的 `handgameregister()` 登錄 holecount / ranklist / 街別 / 下注制 / 明暗牌對照等資料，**本目錄不含任何評牌或比大小的程式碼**；實際評牌在後端 `backend/api/hand.py` 的 equity 端點。供新增／編輯手牌頁依牌型切換街別與流程。
- `htmlblock/`
- `tool/`：工具頁集合，例如 equity、ICM、pot odds、stack calculator、win probability、timebank drill。`profile.html` 的六格小工具入口固定包含 GTO 與 API 文件；完整清單在 `toollist.html`（工具總覽，可依分類與關鍵字搜尋）。

## 新增小工具流程

小工具集中放在 `frontend/tool/`，每個正式工具原則上使用同名 HTML / JS：

```text
frontend/tool/example.html
frontend/tool/example.js
```

新增或大改工具前，先依根目錄 `AGENTS.md` 建立 `_old_tN` 備份；全新檔案不用備份。

### 1. 建立頁面

- HTML 放在 `frontend/tool/{toolname}.html`。
- JS 放在 `frontend/tool/{toolname}.js`。
- HTML 必須載入：

```html
<base href="../">
<link rel="stylesheet" href="index.css">
<link rel="stylesheet" href="https://chrisplugin.pages.dev/css/chrisplugin.css">
<script src="https://chrisplugin.pages.dev/js/chrisplugin.js"></script>
<link rel="stylesheet" href="tailwind.css">
<link rel="stylesheet" href="tool.css">
```

> **Tailwind 已經不是 CDN 了**（2026-07 改的）。不要再寫
> `<script src="https://cdn.tailwindcss.com"></script>`，要用上面那行 `tailwind.css`。
> 因為 `<base href="../">` 的關係，`tool/` 底下和根目錄的頁面都是寫 `href="tailwind.css"`。
>
> `frontend/tailwind.css` 是**建置產物**，由根目錄的 `tailwind.config.js` 掃描
> `frontend/**/*.html` 與 `frontend/**/*.js` 產生。**新增/修改任何 class 後要重跑**：
>
> ```
> npm run build:css     # 產生 frontend/tailwind.css（約 100 秒）
> npm run verify:css    # 驗證沒有靜默漏產出
> ```
>
> 沒重跑的話新 class 不會有樣式，而且**不會有任何錯誤訊息**（Tailwind 掃不到 class 只是
> 安靜地不產出）——這就是 `verify:css` 存在的原因。產物要進版控（部署是 nginx 直接吃
> 磁碟檔、沒有建置步驟）。詳見根目錄 `tailwind.config.js` 的註解。

頁尾腳本順序固定：

```html
<script src="translate.js"></script>
<script src="initialize.js"></script>
<script src="tool/{toolname}.js"></script>
```

工具頁 `<body>` 要加：

```html
data-backfallback="toollist.html"
```

右上返回按鈕建議使用：

```html
<a href="toollist.html" id="back">回上一頁</a>
```

`initialize.js` 會自動幫工具頁加「加入最愛 / 已收藏」按鈕，並同步後端 `toolfavorites`。

### 2. 寫 JS

- 只放此工具自己的狀態、計算與 render。
- 文字不要直接寫死在 render 裡，先寫 `{toolname}text(key)` 從 `TRANSLATE[LANGUAGE]["{toolname}page"]` 讀取。
- 新互動控制優先使用 `<input type="button">`，符合全站慣例。
- 依專案規範避免 `foreach`、`switch-case`、arrow function、`i++`。
- 計算器要在載入後先跑一次計算，避免畫面初始顯示空結果。
- 會動態產生 HTML 時，使用 `innerhtml(...,false)` 或 DOM API；若內容可能來自使用者輸入，要用 `escapehtml()`。

### 3. 補翻譯

在 `frontend/translate.js` 的 `zhtw` 與 `en` 都補一份：

```javascript
"{toolname}page": {
    "title": "工具名稱",
    "back": "回上一頁"
}
```

至少要包含頁名、返回、欄位 label、按鈕、結果、note、錯誤或空狀態。若工具是資料表或參考卡，可以在 JS 資料中放 `zh/en` 欄位，但頁面固定文案仍建議放 `translate.js`。

目前 `LANGUAGE` 主要為 `zhtw` / `en`；舊工具可能仍有 `e` 判斷，新增工具請優先用 `en`。

### 4. 加入工具總覽

在 `frontend/tooldata.js` 的 `TOOLITEMLIST` 加一筆：

```javascript
{href:"tool/{toolname}.html",category:"chip live",ztitle:"中文名稱",etitle:"English Name",zdesc:"中文描述",edesc:"English description"}
```

> `TOOLITEMLIST` 定義在 **`frontend/tooldata.js`（第 1 行）**，不是 `toollist.js`。`toollist.js` 只是讀這份資料來 render 工具總覽頁，改它不會讓新工具出現在清單裡。

分類可用：

```text
featured / live / chip / payout / strategy / operation / learn / develop
```

一個工具可放多個分類，例如 `category:"chip live"`。

#### 維護中 / 正式區隱藏

`tooldata.js` 另外有兩層控制，兩台機器共用同一份程式碼、靠 hostname 分流：

- `TOOLMAINTENANCEOFFLIST`：**已通過驗收**的工具白名單。不在名單內且 `href` 以 `tool/` 開頭者，`pttoolitemmaintenanced()` 回 `true`，標題會加上「（維護中）／(Maintenance)」。工具驗收完成就把路徑加進這份清單。
- `pttoolproductioned()`：`location.hostname` 為 `pokertrace.net` / `www.pokertrace.net` 時回 `true`（正式區）；`test.pokertrace.net`、`localhost`、IP 等一律回 `false`。
- `pttoolitemvisible(item)`：正式區 + 維護中 → `false`（整個隱藏）；其餘 `true`。可傳工具物件或 `href` 字串。
- `pttoolvisiblelist()`：`TOOLITEMLIST` 過濾後的可見清單。

所有列出工具的地方都要先過 `pttoolitemvisible()`：`toollist.js`（工具總覽，含分類計數；某分類全隱藏時不渲染該分類按鈕）、`index.js`（首頁工具區，全隱藏時整個 `#indextoolsection` 加 `hidden`）、`profile.js` 的 `renderpromotools()`（宣傳小工具，全隱藏時 `#toolspanel` 加 `hidden`）。因此 `index.html` 也要載入 `tooldata.js`。

結果：正式區只顯示白名單內的工具，測試機 / 本機仍顯示全部並保留「維護中」標示，方便繼續測試。

### 5. 如果工具用到計分牌面額

凡是會輸入「面額清單」或需要計分牌組的工具，都要支援從個人資料快速匯入。共用 helper 已在 `initialize.js`：

```javascript
ptloadprofilechipdenoms(function(denomlist){
    if(!denomlist||denomlist.length<1){
        return
    }
    // 將 denomlist 套用到本工具
})
```

按鈕文字用：

```javascript
pttoolchiptext("load")
```

目前已串接的工具包含：

- `chipcount.html`
- `chipsetup.html`
- `colorup.html`
- `chipinventory.html`
- `chiprace.html`
- `splitpot.html`
- `structuregen.html`

如果新增計分牌工具，請沿用這套 helper，不要每頁重寫 `getuser`。

### 6. 如果工具需要後端 API

- API 放在 `backend/api/` 對應模組，路由補到 `backend/api/url.py`。
- 前端使用 `AJAXURL` 與 `ajax()`。
- 需要登入時帶：

```javascript
[
    ["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
]
```

- API 回傳維持：

```json
{"success": true,"data": {}}
```

- 若是公開工具 API，記得補 `frontend/tool/apidoc.js`。

### 7. Profile 六格入口

`profile.html` 的小工具六格必須固定包含：

- GTO
- API 文件

若要把新工具放入 profile 小工具，請確認仍保留這兩個入口，並同步檢查手機版排版。

### 8. 檢查指令

至少跑新增或修改的工具：

```powershell
node --check frontend\tool\{toolname}.js
node --check frontend\tooldata.js
node --check frontend\toollist.js
node --check frontend\translate.js
```

若有改共用初始化：

```powershell
node --check frontend\initialize.js
```

有新增或修改 Tailwind class 時（新工具頁幾乎一定有），要重建樣式並驗證：

```powershell
npm run build:css
npm run verify:css
```

若要一次檢查所有工具 JS：

```powershell
Get-ChildItem frontend\tool -Filter *.js | Where-Object { $_.Name -notmatch "_old_t\d+" } | ForEach-Object { node --check $_.FullName }
```

最後跑空白檢查：

```powershell
git diff --check -- frontend\tool\{toolname}.html frontend\tool\{toolname}.js frontend\tooldata.js frontend\translate.js
```

### 9. 完成定義

一個小工具至少要符合：

- 有 `tool/{toolname}.html` 與 `tool/{toolname}.js`。
- 已加入 `tooldata.js` 的 `TOOLITEMLIST`。
- 有改 Tailwind class 的話已重跑 `npm run build:css`，且 `frontend/tailwind.css` 一起進版控。
- 有中英文翻譯或明確的 zh/en 資料欄位。
- 直接開頁時返回 fallback 是 `toollist.html`。
- JS 語法檢查通過。
- 手機版不會文字重疊或按鈕擠出。
- 用到計分牌面額時可匯入 profile 常用計分牌組。
- 若有後端 API，API 文件同步更新。

## 維護備註

- 勝率工具的手牌預覽使用完整五張牌比牌值，一對比較三張踢腳牌，兩對比較剩餘踢腳牌；回歸檢查：`node tools/audit/testequitykicker.js`。報名名單的計分牌輸入使用 `inputmode="numeric"`，手機卡片與桌機共用同一段欄位。

- 修改既有檔案前，依根目錄 `AGENTS.md` 的規則建立 `_old_tN` 備份。
- 前端維持 HTML、CSS、JS 分離；後端 API 維持 `{"success": true/false,"data": ...}` 回傳慣例。
- 權限相關修改要同時檢查前端顯示與後端驗證，不只改按鈕。
- `newedithand` 在統一紀錄模式可建立沒有 Hero 的公共手牌；`handdetail` 讓玩家只更新自己的私有底牌與私人備註。
- `handreplay.js` 是手牌動畫回放：`handdetail.html` 的「▶ 動畫回放」按鈕會用同頁覆蓋層，把該手 `bittingdata`（依 `type` 分街、`id` 順序）展開成逐步 frame，在橢圓牌桌上播放發牌→逐街下注→翻公共牌→攤牌，含播放／單步／速度／進度條與「顯示所有底牌」切換。底牌預設牌背、hero（`selfseating`）預設亮並固定置於牌桌正下方、攤牌亮未蓋牌者。下注計分牌會呼叫 `getsessionchips` 用該場實際面額顏色上色（失敗則用通用色階）。牌桌另含：座位剩餘碼隨投入即時扣減、all-in 標誌、all-in 且動作結束（未蓋牌未全押者≤1）即翻牌、all-in 勝率＋outs（呼叫 `equity` 端點，僅有人 all-in 且底牌已知時顯示）、底池計分牌疊（可關閉）、左側 side pot、右側燒牌（`boardcard.burnflop/turn/river`）、一開始空桌不放牌背、攤牌後多一格「派彩」把底池計分牌移到贏家（`winnered`）面前；長按牌桌可開皮膚燈箱、長按後左右拖曳可 scrub 時間軸。牌桌視覺樣式抽在共用的 `pokertable.css`。
- `session.html` 的「其他 → 設定」側欄除了「一般」「牌局設定」「刪除賽事」，另有「我的成績」：編輯自己在該場次的獲獎金額、名次、總買入、獲獎獎品、有進錢圈（ITM）與有進 Final Table，送 `editsessionresult`。舊的 `editsession.html` / `editsession.js` 已移除，這裡是唯一入口；`sessionlist` 的「編輯」與場次頁個人紀錄區的「編輯」都導到 `session.html?id=<id>#other-settings-result`，重新整理也會停在同一個分頁。該端點是整列覆寫，七個欄位一定要送齊，只有 `reentrycount` 本頁沒有欄位可編輯、會用 `currentsession` 目前值原樣帶回，避免被洗成 0；儲存後呼叫 `loadsessiondata()` 讓總覽盈虧同步。整個設定分頁由 `canviewsessionsettings()`（`isown` / `isadmin` / `isstaff`）控管，對應後端 `_cansessionsetting`。
- `clublist` 手機版以卡片呈現完整清單；`sessionlist` 手機版搜尋區可收合，兩者搜尋都提供清空按鈕。
- `initialize.js` 會注入共用 manifest 與 `touch-action: manipulation`，也提供計時器頁共用常數與 loading helper；計時器相關頁面會載入 `initialize.js`，但依頁面類型跳過站台 nav / footer 注入。
- `copydata.js` 提供全站手機長按複製資料：131 個載入 `initialize.js` 的頁面由共用初始化自動載入，`receipt.html` 與 `offline.html` 直接引用，因此 133 個有效 HTML 全數涵蓋。標題、表頭、標籤、連結與互動控制項不觸發也不會進入複製文字。
- `display.html` 是目前唯一不做中譯的前端頁面，計時器顯示端固定維持英文顯示文案。
- `initialize.js` 提供「搖一搖聯絡我們」：手機劇烈搖晃時跳出燈箱引導到 `contact.html`；使用者可在燈箱內或個人資料偏好設定關閉（localStorage `shakecontactoff`）。iOS 未授權動作感應時會顯示一次性引導橫幅（點「允許」的手勢當下請求系統授權；「先不要」記錄在 `shakecontactiosasked` 不再打擾），也可之後在 `profile.html` 的開關點擊時再授權。計時器頁不啟用。
- `newtable` 支援用起始與結束牌桌編號一次新增多個牌桌，例如 1 到 9 會建立 9 個牌桌；名稱欄在範圍模式會當作前綴。
- 舊的 `registrations.html` 已由 `register.html` / `register.js` 取代。
- `register.html` 在報名名單的「操作」提供「備註」按鈕，桌機與手機都能開啟視窗編輯或清空當次 buy-in 備註。加入選手與重新入場不再提供備註輸入框；新入場仍會重設當次備註。備註沿用 `sessionplayer.note`，名單與手機卡片都會顯示，儲存走 `editsessionplayernote`，只更新備註。
- 報到有兩條路徑，用的是**不同編號**，不可混用：`scan.html` 掃收據 QR 走 `checkin.html?s=<場次id>&r=<報名id>`（`r` 是 `sessionplayer.id`，QR 由 `register.js` 產生）；手動輸入走 `checkin.html?s=<場次id>&entry=<入場編號>`（`entry` 是收據上印的「入場編號」＝ `sessionplayer.serialno`，只在單一場次內唯一，所以一定要帶 `s`）。`checkin.js` 有 `r` 就打 `getcheckininfo`，只有 `entry`+`s` 就打 `getcheckininfobyentry`，兩支回傳結構相同。
- `scan.html` 手動輸入區有場次下拉：清單取 `getsessionlist?limit=200&page=1`，前端只留「主辦場次（`owned`）＋ 自己可操作（`isown` / `isstaff`）＋ 未結束（`sessionended` 不為 true）＋ 結束未超過一天」的場次；只有一場時自動選定，帶 `?s=<場次id>` 進來（`register.html` 的「掃描 QR」會帶）則預選該場並仍可切換。文案在 `translate.js` 的 `scanpage` / `checkinpage`。
- `register.js` 加入玩家輸入框旁有「測試使用者」開關按鈕：預設關閉，查詢結果一律過濾掉測試使用者（`backend/defultuser.py` 產生、playerid `0` 開頭）；開啟後按鈕會 highlight（綠色），查詢結果才會包含測試使用者，且關鍵字為空時會自動以 `TUP_` 前綴列出測試玩家。
- `register.js` 的 ICM 分配在 18 人內採精確計算，19 人以上採固定種子的抽樣計算，因此不限制在場人數且相同輸入可重現；手機長按報名卡片空白處會複製該選手的獎金與盈虧摘要，互動控制項不觸發長按複製。
- `tool/range.html` 的翻前多街試算在工作排隊或執行時提供「停止試算」；取消要求限同一來源 IP，執行中會在安全檢查點停止，不呈現未完成範圍。
- 全站按鈕目前以 `<input type="button|submit|reset">` 為主；少數需要包含子元素的互動區塊使用 `role="button"`、`tabindex="0"` 與鍵盤事件。
- 若本目錄用途或重要檔案改變，請同步更新本 README 與 `AGENTS.md`。

- `tool/tdarule2026.html` 的術語表與中文翻譯用語說明可各自切換表格／卡片並記住選擇；用語說明僅在中文模式顯示，側欄採可換行且支援鍵盤的按鈕。

- 2024 TDA 頁面亦提供僅中文顯示的「中文翻譯用語說明」，可切換並記住表格／卡片；沿用 2026 表格樣式，H4 加注次數引用對應 2024 的 §48。

- 2026-11-03：TDA 2026 中文網頁依 `TDAzhtw2026v1.0.docx` 同步 §37A(6) 與 RP-10H 及其 A、B 子項；保留既有 §48、單次淘汰賽用語及人工分段。PDF 以測試機最新版同步正式機。其餘文件用語差異見 `output/tda2026official/中文用語一致性複查_2026-11-03.md`。官方 v1.1 僅下載，未套用到網頁英文。

- 2026-11-03 後續升級：TDA 2026 主檔改用 `TDAzhtw2026v1.1.docx`；中英文網頁套用官方 v1.1 差異，保留既有中文用語與人工分段。`tdazhtw2026.pdf` 由 v1.1 中文 Word 匯出；`tdaen2026.pdf` 為官方長篇 v1.1 with Redlines 原檔（紅字表示相對 2024 的修改）。v1.0 Word 保留作歷史版本。升級清單見 `output/tda2026official/v1.1升級紀錄_2026-11-03.md`。

- RP-10H 的 A–D 子項在中英文資料中以四格空白標示下一層；結構排版器以懸掛縮排顯示字母標記與說明，長文續行對齊子項內文。

- 2026 TDA 層級修正：14 個相關條目以 `layoutzh`／`layouten` 記錄各段層級及標記，與對應 `bodyzh`／`bodyen` 一一對齊。更新這些條目時必須同步維護兩個陣列，避免再依標點猜測從屬關係。完成清單見 `output/tda2026official/2026條文層級修正完成紀錄_2026-11-03.md`。

- 2024 TDA 頁面亦使用逐段 `layoutzh`／`layouten` 層級；保留各版條號及規則。2024 英文PDF抽取的數字斷行與移入標題的正文已整理，§11-D附錄英文由同站2024英文PDF補回。兩版複查紀錄見 `output/tda2026official/2024與2026排版複查完成紀錄_2026-11-03.md`。

- 2024 TDA 中文用語亦統一發牌員、RP-10H牌堆／所需張數、籌碼量詞枚、§43附錄完整全額引文及§46C原樣保留句式；A9名稱與2026一致。既有2024條號、英文及明確縮排設定保留。

## 2026-11-09：手牌補零與 TDA 規則修正

- 手牌下注／加注沿用現有自製鍵盤，停靠視窗底部。補零鍵取 `minchip()` 的十進位尾零：500 顯示 `00`、1000 顯示 `000`；25、1 或未設定面額時不顯示。已移除的面額沿用升盲資料排除。取消原生數字鍵盤，仍可用實體鍵盤輸入。
- `copydata.js` 選字期間取消長按整段複製，保留瀏覽器原生選字選單。
- 2026 及 2024 規則修正對應文字、完整 A-2 連結、所有規則分頁內跳轉與內文左右對齊；加注次數的解釋標成小字斜體「譯註」。
- 本次文件為 `TDAzhtw2026v1.1.docx`、`TDAzhtw2024.docx` 及各年份 `tdazhtw*.pdf`；Word/PDF 保留原本加注次數註記，不套用本次網頁譯註格式調整。2026 v1.0 歷史檔保留。
- 驗證：`node tools/audit/testchipkeypadtda.cjs`；正式站 13 檔逐檔 SHA256 比對，後端機器設定不變。

2026-11-13：首頁盈虧圖表保留軸標籤；回放依牌型補牌背，勝率排除已知蓋牌，分列獲勝與平分 outs。手機燒牌移到公共牌下方，後續燒牌插在先前燒牌下。

2026-11-14：新增場次的結束時間允許任意鐘點（仍為必填），不再要求晚於開始時間；較早的鐘點儲存為隔日，相同鐘點保留同日。主辦與個人成績補登共用此規則，沿用本地牆上時間與 `+00:00` 儲存協定。

2026-11-14：新增場次移除備註下的補充說明，進階設定標題列以 `mt-6` 增加24px上外距；HTML、JS與重建的Tailwind樣式已逐檔同步正式機。

2026-11-16：帳號私人註記採 B 單行摘要＋右側編輯面板，手機全寬。場次列表主辦者、場內選手／座位、報名工作台、牌桌選手與多牌桌總覽都載入獨立 `usernote.js`／`usernote.css`；五色或自訂HEX與文字可分別清除，文字上限1,000 code point。摘要過長以「…」省略，API與編輯器保留全文。資料只屬目前登入者，使用記憶體快取與過期回應檢查，不寫localStorage；列印、CSV與公開推播不包含筆記。

私人筆記的儲存請求使用共用ajax的可選 `authfailurehandled`，登入過期時由面板保留草稿並顯示錯誤；其他ajax呼叫維持既有登入失效處理。牌桌分頁原本把不存在的data-id寫成#null，已改用現有data-tab，讓選手頁可正常切換。`tool/apidoc.js` 已同步新端點、作者隔離、欄位與清除規則；測試機驗證通過後，2026-11-16已逐檔同步正式機，私人註記讀寫與隔離驗證通過。

2026-11-17：依使用者修正，私人註記編輯改成一般置中燈箱，最大512px，短視窗內捲動，手機保留16px外距。場次「名次」選手名單在1024px以上將姓名／ID與註記排在同列，每列約105px降至61px；手機入口保留44px。原生dialog另加明確role，讓共用手機導覽略過燈箱標題。API協定不變，既有apidoc仍適用；證據見`../ai/artifacts/現場體驗客製化/verification/ACCOUNTNOTE-dialog-20261117.md`。

2026-11-17後續：使用者統一產品用語為玩家／發牌員／籌碼（player／dealer／chip）。註記色票採六格單列，最後一格自訂，再次點擊已選色可取消；文字禁止resize。個人資料新增`usernotelist.html`入口，可分頁搜尋、編輯及清除本人筆記。新增牌桌的返回／送出等寬；牌桌手機工具列與操作等寬；全站分頁列置中；場次列表移除主辦註記區，footer移除Made with字樣。場次輪詢保留資料、不重抓設定清單、不閃遮罩且不重疊；查詢失敗的紅字只作用於錯誤列，恢復後不殘留。測試與上線紀錄見`../ai/artifacts/現場體驗客製化/verification/ACCOUNTNOTE-polish-20261117.md`。


## 2026-11-17 參與者與行動版操作

- `profileidentity.js/css` 在個人資料提供穩定帳號 QR (`PTUSER:<userid>`，非登入 token) 及一次性 8 位玩家 ID 變更。輸入後有兩次獨立確認；API 以列鎖與唯一索引防止競爭。
- `scan.html?mode=player&sessionid=...` 供相機掃描個人 QR；USB 掃描機可在報名工作台搜尋框輸入並按 Enter。掃描只查詢，須核對再新增。既有收據 QR 報到模式保留。
- `clublist` 的 `owned=false` 資料來自已確認／已晉級參與場次，名稱及地址唯讀；只用 `editclubnote` 更新自己的私人註解。個人排序涵蓋自己的及關聯協會。
- `session` 對無設定權限的參與者隱藏員工入口，直接切換同樣回到可用區塊。
- `printmobile.js` 只用於場次列表：手機／Home Screen 模式顯示燈箱預覽，直接列印、下載本機產生的分頁 PDF，支援時可分享檔案。PDF 是含中文的影像式 A4，不含可選取文字。關閉／切換帳號會清除預覽與 object URL。其他頁原列印流程不變。
- 操作說明手機改用章節下拉選單；新增身分、協會、通知觸發與手機列印章節。介紹 DOCX 與站內 PDF 同步更新。

- 2026-11-17 晚間補正：共用功能頁籤在 768px 以上靠左，手機仍置中且溢出時可由起點捲動；頁碼分頁列維持置中。


## 2026-11-17 場次總覽手機排版

- 主辦操作與個人報到按鈕移除中英文 emoji，只保留文字。
- 小於 768px 的總覽子頁籤採三等分區段按鈕，44px 觸控高度、獨立鍵盤焦點，電腦版維持置左底線頁籤。
- 總覽四格摘要以兩欄排列，長地點名稱換行；手機操作按鈕兩欄等寬，最後單顆可占滿一列。樣式集中 session.css，沒有調整 Tailwind class。


## 2026-11-18 玩家 ID 先檢查再確認

玩家 ID 現在先做原生格式／目前 ID 檢查，再呼叫 POST checkmyplayerid；成功才顯示兩次確認。檢查期間可取消，失敗保留輸入，取消後的遲到回應不會重新開啟確認。最後 PUT 仍重新驗證及保留唯一索引／列鎖。


## 2026-11-18 跨午夜時長與頭像註記

場次座位圖及待入座清單以頭像作為私人註記入口，沿用 usernote 的認證、快取、存檔及重試。外框顯示私人顏色，不在座位顯示註記文字或多一顆按鈕；自己的頭像保持可見且不可註記。切換帳號／pagehide 清除顏色但保留肖像。場次內單一日期編輯與新增頁一致：結束鐘點較早時送出隔日日期，日期運算以 UTC 錨點保留專案本地牆上時間。列表時長顯示另防止負值。

手機座位改為左右兩列加頂端一席，按 2～10 人桌提供足夠高度，避免頭像觸控區與座位卡重疊；桌面座位排列不變。

2026-11-21：場次詳情手機的牌桌／手牌／其他子頁籤沿用總覽圓角分段，可見項目等寬；返回與列印並排，牌桌搜尋框與搜尋、新增與多牌桌總覽兩欄排列。工具列樣式提高頁面限定的 specificity，避免後載入的 Tailwind flex 蓋掉 grid。非主辦且未關聯使用者的場次隱藏併桌／關閉（含重新開啟），編輯／刪除及後端權限不變。

2026-11-21後續：同條件也隱藏設定中的大螢幕、員工頁籤與多牌桌總覽，直接選擇會退回可用內容。全站圓角由radius.css定義：控制項16px、大卡片28px、細節4px、牌面8px；圓形及橢圓形遊戲圖形保留，純底線頁籤不加圓角。Tailwind來源匯入共享樣式，六個無Tailwind入口直接引用；新增radius.css到離線預快取。變更radius.css後需重跑build:css，因為主要入口使用內含它的tailwind.css。完整136入口清單及檢查證據見ai/artifacts/現場體驗客製化/verification/RADIUS-SESSION-20261121.md。

2026-11-22：座位區的牌桌切換按鈕以「牌桌編號 | 人數」顯示，例如「1 | 5」，包含未選中及零人牌桌；僅調整文字，沿用既有切換行為及樣式。

2026-11-22後續：依使用者選定方案改為「1 桌 · 5 人」，未排座群組顯示「未排座 · 5 人」，同時補上英文文案。沿用原按鈕及選中狀態，沒有變更Tailwind class。

## 2026-11-18 關聯頁碼與偏好設定補正

關聯搜尋的 relationpager-incoming／outgoing 由共用 .relationpager 規則在桌面與手機水平、垂直置中，翻頁按鈕至少 44px 高；一般功能頁籤的桌面置左規則保留。註記管理入口移至個人資料的偏好設定卡片，可直接前往私人註記搜尋與編輯。

profile、register、benefit、contactadmin、breaksched 及 broadcastcontrol 的翻譯 helper 改為依鍵是否存在判斷退路，保留刻意的空字串，避免顯示 staffcountprefix、pageinfosuffix 等內部鍵名。聘用區英文標題依主辦／員工身分顯示 Staff／Employers。

## 2026-11-25 個人 QR Code 燈箱微調

`profileidentity.js/css` 的個人 QR 燈箱改用右上角叉叉關閉，也可點背景遮罩或按 Escape 關閉；點內容不關閉。標題與玩家 ID 置中，QR 最大寬度 320px，窄螢幕依內容寬度縮放；使用者後續要求縮小白邊，改為兩格並通過原始／顯示尺寸解碼。關閉後仍解鎖頁面捲動並將焦點移回開啟按鈕。修改玩家 ID 的確認流程沿用原行為，提示為「玩家 ID 僅可自行修改一次。請輸入 8 位數字，首位不可為 0。」。後續正式部署與指定帳號狀態調整見 ai/artifacts/現場體驗客製化/verification/QR-FOLLOWUP-20261126.md。

## 2026-11-25 未上線工具複查

逐頁檢查 79 個維護中工具與未列在工具目錄的 TDA 測驗，另外對 9 個已開放工具做共用樣式回歸。工具按鈕由 tool.css 統一至少 48px 高、16px 圓角、焦點與停用樣式；手機的共用複製／重設兩欄等寬，動態籌碼與邊池輸入列不再撐出螢幕。

共用複製涵蓋所有功能卡片並排除 SEO 說明，select 複製顯示名稱；操作列放在最後一個功能區之後。有 pttoolstatecustom() 的動態欄位工具也提供重設。Timebank 主計時區支援 Tab、Enter／Space。獎金分配改為向下取整後按名次補足，確保總額與名次順序；桌位平衡先分配餘數席位，修正空桌時少算移動人數；SPR 的 3 倍邊界與中英說明一致。

驗證與逐頁截圖見 ai/artifacts/設計系統與視覺一致性/verification/TOOL-REVIEW-20261125/。本次僅修改工作區，正式機開放清單與部署未變更。只有既有 CSS 規則、HTML 語意屬性與 JS 行為變更，未新增或改動 Tailwind class，故不需重建 Tailwind；仍執行 verify:css。

2026-11-25 後續：依使用者指示移除 TDA 測驗的 HTML／JS（測試機、正式機均移除），其餘 79 個工具正式開放；工具目錄現為 88 個可用工具，sitemap 共 94 筆。逐檔同步 63 個變更檔案，共用 initialize.js／tool.css／translate.js 以正式版為底只套本輪修正，保留其他未部署功能差異。移除 nginx 兩個 server 區塊的工具維護規則，設定驗證及 graceful reload 通過；沒有同步 backend 或重啟後端服務。版本快照、manifest、逐網址回應與檔案 hash 證據位於上述目錄的 release/。

## 2026-11-25 工具卡片與工具下架

工具總覽的原生連結透過 index.css 的偽元素覆蓋整張卡片，保留鍵盤與另開分頁操作；最愛按鈕位於連結覆蓋層上方，操作不會跳轉。移除 Preflop 決策卡、Break 排程、Late Reg 截止、賽事命名建議與河牌下注參考的 HTML、JS、目錄資料、專用翻譯及搜尋引擎入口。Service Worker 快取版本更新以清除舊頁面離線快取。

## 2026-11-25 追加工具下架

完整移除 3-bet / 4-bet 範圍卡與桌位平衡建議的 HTML、JS、工具清單、專用翻譯及搜尋引擎入口；Service Worker 快取版本更新以清除舊離線頁面。
