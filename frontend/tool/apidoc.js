function apidoctext(key){
	if(!TRANSLATE[LANGUAGE]||!TRANSLATE[LANGUAGE]["apidocpage"]){
		return key
	}
	return TRANSLATE[LANGUAGE]["apidocpage"][key]||key
}

function safehtml(value){
	return String(value==null?"":value)
		.replace(/&/g,"&amp;")
		.replace(/</g,"&lt;")
		.replace(/>/g,"&gt;")
		.replace(/"/g,"&quot;")
		.replace(/'/g,"&#39;")
}

// 依目前語系取出文字；可傳入純字串或 { z:中文, e:English } 物件。
function tx(value){
	if(value==null){
		return ""
	}
	if(typeof value=="string"){
		return value
	}
	return ((function(){if(LANGUAGE=="en"){return (value["e"]||value["z"])}return (value["z"]||value["e"])})())||""
}

// ===== 共用認證說明 =====
const AUTHOPEN={ z: "開放端點，無需帶 Token。",e: "Open endpoint — no token required." }
const AUTHTOKEN={ z: "在 Header 帶 <code>Authorization: Bearer &lt;token&gt;</code>，<code>Content-Type: application/json</code>。",e: "Header: <code>Authorization: Bearer &lt;token&gt;</code>, <code>Content-Type: application/json</code>." }
const AUTHADMIN={ z: "需 Bearer Token，且帳號權限需 ≥ 4（管理員）。",e: "Bearer token required, and account permission must be ≥ 4 (admin)." }
const AUTHOWNER={ z: "需 Bearer Token，且須為該場次主辦者或管理員（permission ≥ 4）。",e: "Bearer token required, and the caller must be the session organizer or an admin (permission ≥ 4)." }
const AUTHASSISTANT={ z: "需 Bearer Token，且須為該場次主辦者、助理或管理員（permission ≥ 4）。",e: "Bearer token required, and the caller must be the session organizer, an assistant, or an admin (permission ≥ 4)." }
const AUTHFLOOR={ z: "需 Bearer Token，且須為該場次主辦者、助理、裁判或管理員（permission ≥ 4）；發牌員不可。",e: "Bearer token required, and the caller must be the session organizer, an assistant, a floor, or an admin (permission ≥ 4). Dealers are refused." }
const AUTHRECORD={ z: "需 Bearer Token，且可在該場次記錄手牌：開啟統一手牌紀錄時為主辦者、受聘人員或管理員；未開啟時為主辦者、已確認的玩家或管理員。",e: "Bearer token required, and the caller must be allowed to record hands: the organizer, hired staff or an admin when unified hand recording is on; otherwise the organizer, a confirmed player or an admin." }
const AUTHHANDEDIT={ z: "需 Bearer Token，且須為這手牌的建立者、該場次主辦者、管理員，或開啟統一手牌紀錄時的受聘人員。",e: "Bearer token required, and the caller must be the hand's creator, the session organizer, an admin, or hired staff when unified hand recording is on." }
const AUTHSUPERADMIN={ z: "需 Bearer Token，且帳號權限需 ≥ 5。",e: "Bearer token required, and account permission must be ≥ 5." }
const AUTHOWNERSTAFF={ z: "需 Bearer Token，且須為該場次擁有者、管理員（permission ≥ 4）或該場次聘用人員（sessionstaff / userstaff）。",e: "Bearer token required, and the caller must be the session owner, an admin (permission ≥ 4), or staff hired for the session (sessionstaff / userstaff)." }
const AUTHPATHTOKEN={ z: "以網址中的驗證 token 進行驗證，無需 Bearer Token。",e: "Authenticated via the verification token in the URL; no Bearer token needed." }

// ===== 共用錯誤回應 =====
const ETOKEN={ code: "401",data: "ERROR_token_not_found / ERROR_token_error",desc: { z: "Token 缺失或無效。",e: "Token missing or invalid." } }
const EPERM={ code: "403",data: "ERROR_no_permission",desc: { z: "登入者對此資源沒有操作權限。",e: "The caller has no permission for this resource." } }
const EREQ={ code: "400",data: "ERROR_request_data_not_found / ERROR_request_data_type_error",desc: { z: "request body 非合法 JSON，或必填欄位缺失／型別錯誤。",e: "Request body is not valid JSON, or a required field is missing / has the wrong type." } }
const EROLE={ code: "403",data: "ERROR_role_required",desc: { z: "角色層級不足。<code>detail</code> 另附 needrole（需要的角色）、role（你的角色）與 contact（可以找誰）。與該場次無關的人回 ERROR_no_permission。",e: "Role too low. <code>detail</code> also carries needrole, role and contact (who to ask). Callers unrelated to the session get ERROR_no_permission." } }

function ERR(code,data,z,e){
	return { code: code,data: data,desc: { z: z,e: e } }
}

// 內文欄位建構器：body 參數、回應欄位、子欄位。
function P(name,type,req,z,e,extra){
	let o={ name: name,type: type,req: req,loc: "body",desc: { z: z,e: e } }
	if(extra){
		for(let k in extra){
			o[k]=extra[k]
		}
	}
	return o
}
function R(name,type,z,e,fields,max){
	let o={ name: name,type: type,desc: { z: z,e: e } }
	if(fields){
		o["fields"]=fields
	}
	if(max!=null){
		o["max"]=max
	}
	return o
}
function SUB(name,type,z,e){
	return { name: name,type: type,desc: { z: z,e: e } }
}

function pathparam(name,z,e,ex){
	return { name: name,type: "string",req: true,loc: "path",ex: ex,desc: { z: z,e: e } }
}
function queryparam(name,type,z,e){
	return { name: name,type: type,req: false,loc: "query",desc: { z: z,e: e } }
}
function seatingfields(){
	return [
		SUB("id","int","座位記錄 id。","Seating record id."),
		SUB("tableid","int","牌桌 id。","Table id."),
		SUB("seatno","int","座位號。","Seat number."),
		SUB("type","string","類型：buyin / rebuy / leave。","Type: buyin / rebuy / leave."),
		SUB("name","string","玩家名稱。","Player name."),
		SUB("time","string","時間。","Time."),
		SUB("buyin","int","買入金額。","Buy-in amount."),
		SUB("chip","int","籌碼量。","Chip amount."),
		SUB("createtime","string","建立時間。","Creation time."),
		SUB("updatetime","string","更新時間。","Update time.")
	]
}
function paginationfields(){
	return [
		SUB("page","int","目前頁碼。","Current page."),
		SUB("limit","int","每頁筆數。","Page size."),
		SUB("total","int","總筆數。","Total count.")
	]
}
function chipfields(){
	return [
		SUB("id","int","籌碼 id。","Chip id."),
		SUB("shape","string","形狀。","Shape."),
		SUB("value","int","面額。","Denomination value."),
		SUB("color","string","顏色（HEX）。","Color (HEX)."),
		SUB("sortorder","int","排序。","Sort order.")
	]
}
function sessionfields(){
	return [
		SUB("id","int","場次 id。","Session id."),
		SUB("userid","int","主辦人 id。","Organizer user id."),
        SUB("ownername","string","場次列表的主辦者名稱，不包含任何私人註記。","Organizer name in session lists; no private note content."),
		SUB("name","string","場次名稱。","Session name."),
		SUB("gametype","string","遊戲類型：cash / tournament / limited。","Game type: cash / tournament / limited."),
		SUB("clubid","int","所屬協會 id。","Owning association id."),
		SUB("token","string","場次分享 token。","Session share token."),
		SUB("starttime","string","開始時間。","Start time."),
		SUB("endtime","string","結束時間。","End time."),
		SUB("buyin","int","買入金額。","Buy-in amount."),
		SUB("buyinfee","int","買入服務費。","Buy-in fee."),
		SUB("chip","int","起始籌碼。","Starting chips."),
		SUB("rebuycount","int","可重買次數。","Allowed rebuy count."),
		SUB("rebuybuyin","int","每次重買金額。","Amount per rebuy."),
		SUB("reentrycount","int","可再入次數。","Allowed re-entry count."),
		SUB("addoncount","int","可加買次數。","Allowed add-on count."),
		SUB("winprice","int","獎金金額。","Prize amount."),
		SUB("winthing","string","獎品。","Prize item."),
		SUB("place","string","名次。","Placement."),
		SUB("totalbuyin","string","總買入。","Total buy-in."),
		SUB("guaranteedprize","int","保底獎金。","Guaranteed prize."),
		SUB("maxseat","int","每桌座位數。","Seats per table."),
		SUB("antemode","string","前注模式：ante / bigblindante。","Ante mode: ante / bigblindante."),
		SUB("openregistration","bool","是否開放自行報名。","Whether self-registration is open."),
		SUB("private","bool","是否為私人場次。","Whether the session is private."),
		SUB("owned","bool","是否為主辦牌局。","Whether it is a hosted session."),
		SUB("unifiedhandrecord","bool","是否啟用統一手牌記錄。","Whether unified hand recording is enabled."),
		SUB("inmoney","bool","是否進入錢圈。","Whether in the money."),
		SUB("inft","bool","是否進入決賽桌。","Whether at the final table."),
		SUB("relationtype","string","關聯類型：normal / satellite / multiday。","Relation type: normal / satellite / multiday."),
		SUB("description","string","說明。","Description.")
	]
}
function relationsessionfields(){
	return [
		SUB("id","int","場次 id。","Session id."),
		SUB("name","string","場次名稱。","Session name."),
		SUB("token","string","場次分享 token。","Session share token."),
		SUB("starttime","string","開始時間。","Start time."),
		SUB("relationtype","string","關聯類型。","Relation type.")
	]
}
function registrationfields(){
	return [
		SUB("id","int","報名 id。","Registration id."),
		SUB("sessionid","int","場次 id。","Session id."),
		SUB("userid","int","玩家使用者 id。","Player user id."),
		SUB("status","string","狀態：registered / confirmed / advanced / cancelled。","Status: registered / confirmed / advanced / cancelled."),
		SUB("buyin","int","買入金額。","Buy-in amount."),
		SUB("fee","int","服務費。","Fee."),
		SUB("rebuycount","int","重買次數。","Rebuy count."),
		SUB("reentrycount","int","再入次數。","Re-entry count."),
		SUB("addoncount","int","加買次數。","Add-on count."),
		SUB("prize","int","獎金。","Prize."),
		SUB("prizeoverride","int","獎金覆寫值。","Prize override."),
		SUB("ticketvalue","int","票券價值。","Ticket value."),
		SUB("paymenttype","string","付款方式。","Payment type."),
		SUB("tableid","int","牌桌 id。","Table id."),
		SUB("seatno","int","座位號。","Seat number."),
		SUB("startchip","int","起始籌碼。","Starting chips."),
		SUB("place","string","名次。","Placement."),
		SUB("registertime","string","報名時間。","Registration time."),
		SUB("note","string","目前這次 buy-in 的備註；重新入場時更新為新備註。","Note for the current buy-in; replaced with the new note on re-entry."),
		SUB("confirmtime","string","報到時間。","Check-in time.")
	]
}
function handfields(){
	return [
		SUB("id","int","手牌 id。","Hand id."),
		SUB("tableid","int","牌桌 id。","Table id."),
		SUB("token","string","手牌 token。","Hand token."),
		SUB("dealerseat","int","莊家座位。","Dealer seat."),
		SUB("selfseating","int","自家座位。","Own seat."),
		SUB("handcard","string","自家底牌。","Own hole cards."),
		SUB("boardcard","string","公共牌。","Board cards."),
		SUB("boardlist","array","每個 board 的公共牌與獎池分配（run it twice 以上）。單 board 時只有一筆，內容與 boardcard 相同。","Per-board community cards and pot allocation (run it twice or more). A single-board hand has exactly one entry, matching boardcard."),
		SUB("gametype","string","遊戲類型。","Game type."),
		SUB("blindlevel","string","級別標籤。","Level label."),
		SUB("smallblind","int","小盲。","Small blind."),
		SUB("bigblind","int","大盲。","Big blind."),
		SUB("ante","int","前注。","Ante."),
		SUB("totalpot","int","總底池。","Total pot."),
		SUB("quicknetchange","object","快速手牌各座位的淨增減；未記錄座位會省略，明確的 0 仍代表有參與。","Per-seat net changes for quickhand; unrecorded seats are omitted, and an explicit 0 still counts as participation."),
		SUB("ps","string","備註。","Notes."),
		SUB("createtime","string","建立時間。","Creation time.")
	]
}
function timerstatefields(){
	return [
		SUB("running","bool","是否運行中。","Whether running."),
		SUB("currentlevel","int","目前級別索引。","Current level index."),
		SUB("clock","int","目前級別剩餘秒數。","Seconds remaining in the current level."),
		R("blindstructures","object[]","盲注結構陣列。","Blind structure array.",[
			SUB("level","int","級別。","Level."),
			SUB("smallblind","int","小盲。","Small blind."),
			SUB("bigblind","int","大盲。","Big blind."),
			SUB("ante","int","前注。","Ante."),
			SUB("duration","int","時長（分）。","Duration (minutes).")
		]),
		R("prizes","object[]","獎金結構陣列。","Prize structure array.",[
			SUB("place","int","名次。","Placement."),
			SUB("prize","int","獎金。","Prize.")
		]),
		R("players","object[]","在線玩家陣列。","Live player array.",[
			SUB("playername","string","玩家名稱。","Player name."),
			SUB("status","string","淘汰狀態。","Elimination status."),
			SUB("place","int","名次。","Placement.")
		])
	]
}
function stafffields(){
	return [
		SUB("id","int","員工關聯 id。","Staff relation id."),
		SUB("role","string","角色：dealer / floor / assistant。","Role: dealer / floor / assistant."),
		SUB("status","string","狀態：pending / active。","Status: pending / active."),
		SUB("staffname","string","員工名稱。","Staff name."),
		SUB("staffplayerid","string","員工玩家代碼。","Staff player code."),
		SUB("staffemail","string","員工 Email。","Staff email."),
		SUB("invitetime","string","邀請時間。","Invite time."),
		SUB("verifytime","string","確認時間（未確認為 null）。","Verification time (null if unverified).")
	]
}
function dataok(z,e){
	return [{ name: "data",type: "string",desc: { z: z||"成功時為空字串。",e: e||"Empty string on success." } }]
}

// ===== 全部端點，依分類分組 =====
const APICATEGORIES=[
	{
		key: "auth",
		title: { z: "登入與帳號",e: "Sign-in & Account" },
		desc: { z: "以 Google 登入憑證換取系統 Token，以及登入狀態查詢。",e: "Exchange a Google sign-in for a system token, and check sign-in state." },
		endpoints: [
			{
				id: "signin",method: "POST",path: "/signin",title: { z: "登入",e: "Sign in" },
				desc: { z: "以 Google 登入憑證換取系統 Token，<code>accesstoken</code> 與 <code>idtoken</code> 擇一，兩者都帶時使用 accesstoken。回傳 signup 標記表示此帳號是否已完成註冊。",e: "Exchange a Google credential for a system token. Send either <code>accesstoken</code> or <code>idtoken</code>; accesstoken wins if both are sent. The signup flag indicates whether the account has finished registration." },
				auth: AUTHOPEN,
				params: [P("accesstoken","string",false,"Google OAuth access token；必須是發給本系統的 client。","Google OAuth access token, issued to this system's client.",{ ex: "<google-access-token>" }),P("idtoken","string",false,"Google ID token；沒有 accesstoken 時必填。","Google ID token; required when accesstoken is absent.",{ ex: "<google-id-token>" })],
				response: [
					R("data.token","string","後續 API 使用的 Bearer Token。","The Bearer token for subsequent API calls.",null),
					R("data.signup","bool","true 表示尚未註冊，需呼叫 /signup。","true means the account has not registered yet; call /signup.",null),
					R("data.uid / email / name / picture / language","string","帳號基本資料。","Basic account profile.",null)
				],
				errors: [ERR("400","ERROR_signin_error","憑證無效或驗證失敗。","The credential is invalid or verification failed."),ERR("400","ERROR_user_banned","帳號已被封鎖。","The account is blocked.")]
			},
			{
				id: "signup",method: "POST",path: "/signup",title: { z: "註冊",e: "Sign up" },
				desc: { z: "首次登入後補完使用者資料，建立帳號。",e: "Complete the profile after the first sign-in to create the account." },
				auth: AUTHTOKEN,
				params: [
					P("name","string",true,"顯示名稱。","Display name.",{ ex: "Alvin" }),
					P("type","string",true,"身分：player / dealer / floor / assistant。","Role: player / dealer / floor / assistant.",{ ex: "player" }),
					P("language","string",true,"語系：zhtw / en。","Language: zhtw / en.",{ ex: "zhtw" })
				],
				response: dataok(),
				errors: [ETOKEN,ERR("400","ERROR_already_signed_up","帳號已註冊。","Account already registered."),EREQ]
			},
			{
				id: "signout",method: "POST",path: "/signout",title: { z: "登出",e: "Sign out" },
				desc: { z: "註銷目前的系統 Token。",e: "Revoke the current system token." },
				auth: AUTHTOKEN,params: [],response: dataok(),errors: [ETOKEN]
			},
			{
				id: "signincheck",method: "GET",path: "/signincheck",title: { z: "登入狀態檢查",e: "Sign-in check" },
				desc: { z: "驗證目前 Token 是否有效，並回傳使用者 id 與權限等級。",e: "Verify whether the current token is valid and return the user id and permission level." },
				auth: AUTHTOKEN,params: [],
				response: [
					R("data.userid","int","使用者 id。","User id.",null),
					R("data.permission","int","權限等級（≥4 為管理員）。","Permission level (≥4 is admin).",null)
				],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			}
		]
	},
	{
		key: "user",
		title: { z: "使用者",e: "User" },
		desc: { z: "個人資料、搜尋、戰績報表與偏好設定。",e: "Profile, search, performance reports and preferences." },
		endpoints: [
			{
                "id": "getmyusernotelist","method": "GET","path": "/getmyusernotelist","title": {"z": "管理自己的私人註記","e": "List your private notes"},
                "desc": {"z": "只列出token本人建立、對象帳號仍有效的註記。可搜尋對象名稱、玩家ID與本人註記文字；其他作者、管理員及被註記者無法代讀。回應no-store。編輯與清除沿用editusernote。","e": "Lists only the caller's notes about active accounts. Search matches subject names, player IDs and the caller's private text. Authors cannot be selected and administrators cannot read another author's notes. Responses use no-store. Edit and clear using editusernote."},
                "auth": AUTHTOKEN,
                "params": [queryparam("page","int","頁碼，預設1，上限1000000。","Page number, default 1, maximum 1000000."),queryparam("limit","int","每頁1至100筆，預設20。","Page size 1 to 100, default 20."),queryparam("keyword","string","選填，最多200字元。未知參數會被拒絕。","Optional search, up to 200 characters. Unknown parameters are rejected.")],
                "response": [R("data.notelist","array","本人的私人註記。","The caller's private notes.",[SUB("targetuserid","int","對象帳號ID。","Subject account ID."),SUB("name","string","對象名稱。","Subject name."),SUB("playerid","string","玩家ID。","Player ID."),SUB("color","string","空字串或完整HEX色碼。","Empty string or full HEX color."),SUB("note","string","完整註記文字。","Full note text.")]),R("data.total","int","搜尋結果總筆數。","Total matching notes."),R("data.page","int","頁碼。","Page number."),R("data.limit","int","每頁筆數。","Page size.")],
                "errors": [ETOKEN,EREQ,ERR("500","ERROR_database_error","註記查詢失敗。","Note query failed.")]
            },
			{
                "id": "getusernotelist","method": "POST","path": "/getusernotelist","title": { "z": "批次讀取自己的私人註記","e": "Read your private account notes" },
                "desc": { "z": "只回傳登入者對指定帳號已建立的註記；不同登入者完全獨立，管理員與被註記者也不能讀取他人的筆記。不存在、已刪除或尚未註記的對象不出現在結果。空清單回空陣列，回應不允許快取。", "e": "Returns only notes written by the authenticated caller. Administrators and note subjects cannot read another author's notes. Missing, deleted and unannotated accounts are omitted. An empty input returns an empty array. Responses use Cache-Control: no-store." },
                "auth": AUTHTOKEN,
                "params": [P("targetuseridlist","array<int>",true,"最多100個正整數帳號ID；拒絕布林值與未知欄位，重複ID會去重。","Up to 100 positive integer account IDs; booleans and unknown fields are rejected. Duplicate IDs are deduplicated.",{"ex": [123,456]})],
                "response": [R("userid","int","目前登入者ID，僅供隱藏對本人的註記入口。","Current caller ID, used to hide self-annotation controls."),R("data","array","本人已建立的私人註記。","The caller's existing private notes.",[
                    SUB("targetuserid","int","對象帳號ID。","Subject account ID."),
                    SUB("color","string","空字串或小寫 #rrggbb。","Empty string or lowercase #rrggbb."),
                    SUB("note","string","完整原文，不含畫面省略處理。","Full original text, without visual truncation.")
                ])],
                "errors": [ETOKEN,EREQ,ERR("500","ERROR_database_error","註記讀取失敗，不等於沒有筆記。","Note storage failed; this does not mean there are no notes.")]
            },
            {
                "id": "editusernote","method": "PUT","path": "/editusernote/{targetuserid}","title": { "z": "儲存或清除自己的私人註記","e": "Save or clear your private account note" },
                "desc": { "z": "註記者固定由Bearer token決定，不能指定他人userid，不需要場次管理權限。每個對象最多一色與文字，可只填其中一項；兩者均空即清除，重複清除仍成功。全空白文字正規化為空字串。相同對象跨場次共用，同時編輯採最後成功儲存者為準。畫面單行以…省略，但API與資料庫保留完整原文；不發公開推播。回應不允許快取。", "e": "The author comes exclusively from the bearer token; an author userid cannot be supplied. Session management permission is not required. Each subject has one optional color and optional text; both empty clears the note idempotently. Whitespace-only text becomes empty. Notes are shared across sessions, and the last successful save wins. UI ellipsis never truncates API or stored text. No public broadcast is sent. Responses use Cache-Control: no-store." },
                "auth": AUTHTOKEN,
                "params": [
                    pathparam("targetuserid","有效且未刪除的其他帳號ID，不可為本人。","Another active account ID; cannot be the caller.","123"),
                    P("color","string",true,"空字串或完整 #RRGGBB；自訂色亦可，儲存時轉小寫。","Empty string or a full #RRGGBB color, normalized to lowercase.",{"ex": "#34d399"}),
                    P("note","string",true,"最多1,000個Unicode code point，保留換行；拒絕NUL、不成對代理碼與未知欄位。","Up to 1,000 Unicode code points, preserving line breaks. NUL, unpaired surrogates and unknown fields are rejected.",{"ex": "下次見面記得打招呼。"})
                ],
                "response": [R("data","object","已儲存的完整註記；清除時color／note皆為空字串。","The saved full note; color and note are empty after clearing.",[
                    SUB("targetuserid","int","對象帳號ID。","Subject account ID."),
                    SUB("color","string","正規化顏色。","Normalized color."),
                    SUB("note","string","完整原文。","Full original text.")
                ])],
                "errors": [ETOKEN,EREQ,ERR("404","ERROR_user_not_found","對象不存在或已刪除。","The subject does not exist or was deleted."),ERR("500","ERROR_database_error","儲存失敗，客戶端應保留草稿以便重試。","Save failed; clients should preserve the draft for retry.")]
            },
            {
                "id": "checkmyplayerid","method": "POST","path": "/checkmyplayerid",
                "title": {"z": "修改 ID 前檢查","e": "Check an ID before confirmation"},
                "desc": {"z": "兩次確認前先檢查本人是否仍可修改、8 位數字首位非 0、不同於目前 ID、未被任何帳號使用。只接受 playerid，不寫入或保留 ID，不消耗修改機會。檢查通過才顯示第一次確認；PUT 送出仍須重新檢查並以唯一索引防止競爭。全部回應 no-store。","e": "Before either confirmation, check the caller still has an unused change, the ID has 8 digits with a nonzero first digit, differs from the current ID and is unused. Accepts playerid only. Does not write, reserve an ID or consume the change. Show the first confirmation only after success. PUT must recheck and enforce uniqueness. Every response is no-store."},
                "auth": AUTHTOKEN,
                "params": [P("playerid","string",true,"要檢查的新 ID。","Candidate ID.")],
                "response": [R("data.playerid","string","通過檢查的新 ID，尚未修改。","Checked candidate; no change has been saved.")],
                "errors": [ETOKEN,EREQ,ERR("409","ERROR_playerid_exist","ID 已被使用。","ID in use."),ERR("409","ERROR_playerid_already_changed","已使用修改機會。","Change already used."),ERR("400","ERROR_playerid_same","與目前 ID 相同。","Same as current ID.")]
            },
            {
    "id": "editmyplayerid",
    "method": "PUT",
    "path": "/editmyplayerid",
    "title": {
        "z": "一次性修改玩家 ID",
        "e": "Change player ID once"
    },
    "desc": {
        "z": "只修改登入者自己。三欄必須相同且為 8 位數字、首位 1–9。前端先呼叫 checkmyplayerid 通過後才呈現兩次確認；最後仍重新檢查，伺服器以列鎖、一次性時間戳與唯一索引防止競爭。相同成功請求可重送，不再消耗機會；所有回應成功時 no-store。QR 使用 PTUSER:帳號id，不隨玩家 ID 改變。",
        "e": "Self only. All three fields must match: 8 digits, first digit 1–9. Clients first pass checkmyplayerid, then show two confirmations. Saving rechecks the ID. A row lock, one-time timestamp and unique index protect concurrent changes. Repeating a successful identical request is idempotent. Successful responses are no-store. QR payloads use PTUSER:account-id and survive player ID changes."
    },
    "auth": AUTHTOKEN,
    "params": [
        {
            "name": "playerid",
            "type": "string",
            "req": true,
            "loc": "body",
            "desc": {
                "z": "新 ID；三欄需一致。",
                "e": "New ID; all three fields must match."
            }
        },
        {
            "name": "confirmplayerid",
            "type": "string",
            "req": true,
            "loc": "body",
            "desc": {
                "z": "新 ID；三欄需一致。",
                "e": "New ID; all three fields must match."
            }
        },
        {
            "name": "confirmagain",
            "type": "string",
            "req": true,
            "loc": "body",
            "desc": {
                "z": "新 ID；三欄需一致。",
                "e": "New ID; all three fields must match."
            }
        }
    ],
    "response": [
        {
            "name": "data.playerid",
            "type": "string",
            "desc": {
                "z": "新 ID。",
                "e": "New ID."
            }
        },
        {
            "name": "data.playeridchangedtime",
            "type": "datetime",
            "desc": {
                "z": "已用掉修改機會的時間。",
                "e": "Time the change was used."
            }
        }
    ],
    "errors": [ETOKEN,EREQ,ERR("409","ERROR_playerid_exist","ID 已被使用。","ID in use."),ERR("409","ERROR_playerid_already_changed","已使用修改機會。","Change already used."),ERR("400","ERROR_playerid_same","與目前 ID 相同。","Same as current ID.")]
},
{
				id: "getuser",method: "GET",path: "/getuser",title: { z: "取得個人資料",e: "Get profile" },
				desc: { z: "取得登入者完整資料，含籌碼色票、籌碼組與近期損益統計。",e: "Get the full profile of the signed-in user, including chip colors, chip sets and recent profit stats." },
				auth: AUTHTOKEN,
				params: [queryparam("includefee","string","帶 false/0 時不計入手續費。","Pass false/0 to exclude fees.")],
				response: [
					R("data","object","使用者資料物件。","The user profile object.",[
						SUB("id","int","使用者 id。","User id."),
						SUB("name","string","顯示名稱。","Display name."),
						SUB("playerid","string","玩家代碼。","Player code."),
                        SUB("playeridchangedtime","datetime|null","null 表示尚未自行修改 ID。","Null means the ID change is unused."),
						R("chipcolors","object[]","籌碼色票陣列。","Chip color tickets.",[SUB("name","string","顏色名稱／面額標籤。","Color/denomination label."),SUB("color","string","HEX 色碼。","HEX color.")]),
						SUB("carddeck","string","牌背皮膚(classic/crimson/midnight)。","Card back skin (classic/crimson/midnight)."),
						SUB("cardback","string","牌背皮膚。尚未分開設定過的帳號會回傳與 carddeck 相同的值。","Card back skin. Accounts that have not set them separately return the same value as carddeck."),
						SUB("cardface","string","牌面皮膚。尚未分開設定過的帳號會回傳與 carddeck 相同的值。","Card face skin. Accounts that have not set them separately return the same value as carddeck."),
						SUB("potmainside","string","回放主池位置(left/right)。","Replay main pot side (left/right)."),
						R("chipset","object[]","籌碼組陣列。","Chip sets.",[SUB("name","string","組合名稱。","Set name."),R("chips","object[]","籌碼陣列。","Chips.",[SUB("shape","string","形狀。","Shape."),SUB("value","int","面額。","Value."),SUB("color","string","顏色。","Color.")])])
					]),
					R("data.todaytotalprofit / weektotalprofit / monthtotalprofit","int","今日／本週／本月損益。","Today / this week / this month profit.",null),
					R("data.lastweekprofit","int[]","近 7 日損益陣列。","Profit for the last 7 days.",null)
				],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "searchusers",method: "GET",path: "/searchusers",title: { z: "搜尋使用者",e: "Search users" },
				desc: { z: "依關鍵字（名稱／playerid／email）搜尋使用者，最多回傳 20 筆；帶 sessionid 時附帶該玩家在場次中的報名／工作人員狀態。",e: "Search users by keyword (name / playerid / email), up to 20 rows; when sessionid is given, each result includes that player's registration / staff status in the session." },
				auth: AUTHTOKEN,
				params: [queryparam("keyword","string","名稱、playerid、email 關鍵字或完整 PTUSER:帳號id（必填）。完整 QR 內容按固定帳號 id 精確查詢；不完整格式回空清單。","Name, playerid, email keyword or complete PTUSER:account-id payload (required). A QR payload resolves the stable account ID exactly; malformed payloads return an empty list."),queryparam("sessionid","string","可選，附帶場次相關狀態。","Optional; attaches session-related status.")],
				response: [R("data","object[]","使用者陣列。","Array of users.",[
					SUB("id","int","使用者 id。","User id."),
					SUB("name","string","名稱。","Name."),
					SUB("playerid","string","玩家代碼。","Player code."),
					SUB("email","string","Email；非管理員（permission < 4）取得的是遮罩格式（前 2 碼***@網域），僅管理員取得完整 email。","Email; non-admins (permission < 4) receive a masked form (first 2 chars***@domain), only admins get the full email."),
					SUB("type","string","帳號身分：player / dealer / floor / assistant。","Account role: player / dealer / floor / assistant."),
					SUB("sessionplayerid","int","在指定場次的報名 id（帶 sessionid 且有報名時）。","Registration id in the given session (when sessionid is set and registered)."),
					SUB("registrationstatus","string","在指定場次的報名狀態（帶 sessionid 時）。","Registration status in the given session (when sessionid is set)."),
					SUB("reentrycount","int","再入次數（帶 sessionid 時）。","Re-entry count (when sessionid is set)."),
					SUB("rebuycount","int","重買次數（帶 sessionid 時）。","Rebuy count (when sessionid is set)."),
					SUB("timerstatus","string","計時器淘汰狀態（帶 sessionid 時）。","Timer elimination status (when sessionid is set)."),
					SUB("isstaff","bool","是否為該場次工作人員。","Whether the user is staff in the session.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "getuserreport",method: "GET",path: "/getuserreport",title: { z: "戰績報表",e: "Performance report" },
				desc: { z: "取得現金桌、限時桌與錦標賽的彙總戰績（場數、買入、損益、ROI、ITM 等）。",e: "Aggregated results for cash, time-limited and tournament play (count, buy-in, profit, ROI, ITM, etc.)." },
				auth: AUTHTOKEN,
				params: [queryparam("type","string","month / year / all。","month / year / all."),queryparam("year","int","年份。","Year."),queryparam("month","int","月份。","Month."),queryparam("includefee","string","是否計入手續費。","Whether to include fees.")],
				response: [
					R("data.cash / tlt / mtt","object","各類型統計。","Per-type stats.",[
						SUB("count","int","場數。","Number of sessions."),
						SUB("buyin","int","總買入。","Total buy-in."),
						SUB("profit","int","損益。","Profit."),
						SUB("roi / itm / ft / top3","mixed","僅 mtt：投報率與名次相關統計。","mtt only: ROI and placement stats.")
					]),
					R("data.profit","int","總損益。","Total profit.",null)
				],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found."),EREQ]
			},
			{
				id: "edituserlanguage",method: "PUT",path: "/edituserlanguage",title: { z: "修改語系",e: "Update language" },
				desc: { z: "更新使用者介面語系。",e: "Update the user's UI language." },
				auth: AUTHTOKEN,
				params: [P("langkey","string",true,"zhtw / en。","zhtw / en.",{ ex: "en" })],
				response: [R("data","string","更新後的語系。","The updated language.",null)],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "editusercardfacemode",method: "PUT",path: "/editusercardfacemode",title: { z: "修改牌面配色",e: "Update card face mode" },
				desc: { z: "設定撲克牌使用兩色或四色花色，跟著帳號保存。",e: "Choose two- or four-color suits. Saved with the account." },
				auth: AUTHTOKEN,params: [P("cardfacemode","string",true,"two / four；其他值視為 four。","two / four; any other value becomes four.",{ ex: "four" })],
				response: [R("data","string","更新後的設定。","The updated setting.",null)],errors: [ETOKEN]
			},
			{
				id: "edituserchipcolors",method: "PUT",path: "/edituserchipcolors",title: { z: "修改籌碼色票",e: "Update chip colors" },
				desc: { z: "更新個人化籌碼顏色設定。",e: "Update personalized chip color settings." },
				auth: AUTHTOKEN,
				params: [P("colors","object[]",true,"色票陣列。","Array of color tickets.",{ fields: [
					SUB("name","string","顏色名稱／面額標籤。","Color name / denomination label."),
					SUB("color","string","HEX 色碼，例如 #ff0000。","HEX color, e.g. #ff0000.")
				],ex: [{ name: "100",color: "#000000" },{ name: "500",color: "#ff0000" }] })],
				response: [R("data","object[]","更新後的色票陣列。","The updated color tickets.",[SUB("name","string","顏色名稱／面額標籤。","Color/denomination label."),SUB("color","string","HEX 色碼。","HEX color.")])],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "editusercarddeck",method: "PUT",path: "/editusercarddeck",title: { z: "修改牌背／牌面皮膚",e: "Update card back / face skin" },
				desc: { z: "更新牌背與牌面的皮膚偏好，供手牌回放與手牌明細讀取。三個參數都可省略：只給 carddeck 是舊行為（牌背與牌面一起換），給 cardback / cardface 則只換那一邊。",e: "Update the card back and card face skin preferences, read by hand replay and hand detail. All three parameters are optional: passing carddeck alone keeps the old behaviour (changes both), while cardback / cardface change only that side." },
				auth: AUTHTOKEN,
				params: [
					P("carddeck","string",false,"classic / crimson / midnight / royal / ocean / sunset / rose / graphite / minimal。給了就牌背與牌面一起換（舊行為）。非法值忽略。","classic / crimson / midnight / royal / ocean / sunset / rose / graphite / minimal. Changes both back and face (legacy behaviour). Invalid values are ignored.",{ ex: "royal" }),
					P("cardback","string",false,"只換牌背。值域同上。","Change the card back only. Same value set as above.",{ ex: "crimson" }),
					P("cardface","string",false,"只換牌面。值域同上。","Change the card face only. Same value set as above.",{ ex: "midnight" })
				],
				response: [
					R("data","string","更新後的 carddeck（舊欄位，舊版前端仍讀這個）。","The updated carddeck (legacy field; older clients still read this).",null),
					R("cardback","string","更新後的牌背皮膚。","The updated card back skin.",null),
					R("cardface","string","更新後的牌面皮膚。","The updated card face skin.",null)
				],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "edituserpotmainside",method: "PUT",path: "/edituserpotmainside",title: { z: "修改主池位置",e: "Update main pot side" },
				desc: { z: "更新手牌回放的主池位置偏好；邊池顯示在反方向。",e: "Update the main pot side preference for hand replay; side pots show on the opposite side." },
				auth: AUTHTOKEN,
				params: [P("potmainside","string",true,"left / right，非法值一律回退 right。","left / right; invalid values fall back to right.",{ ex: "left" })],
				response: [R("data","string","更新後的主池位置。","The updated main pot side.",null)],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "edituserdisplaydefault",method: "PUT",path: "/edituserdisplaydefault",title: { z: "修改大螢幕品牌預設",e: "Update display brand defaults" },
				desc: { z: "更新大螢幕品牌的個人預設值。建立新場次時會帶入這組值當初值，之後在單場修改不會回寫這裡。所有欄位都會正規化，不合法的值一律存成空字串（＝沒有設定）。",e: "Update the personal defaults for display branding. New sessions inherit these as their initial values; editing a single session never writes back here. All fields are normalized; invalid values are stored as an empty string (meaning unset)." },
				auth: AUTHTOKEN,
				params: [
					P("brandname","string",false,"品牌／協會名稱，上限 120 字。","Brand or club name, max 120 characters.",{ ex: "金城撲克協會" }),
					P("brandcolor","string",false,"主色，只接受 #rgb 或 #rrggbb，其他一律存成空字串。","Accent color; only #rgb or #rrggbb accepted, anything else is stored as an empty string.",{ ex: "#a78bfa" }),
					P("brandlogo","string",false,"Logo 圖片網址，只接受 http／https 開頭且長度不超過 255。","Logo image URL; only http/https and at most 255 characters are accepted.",{ ex: "https://example.com/logo.png" }),
					P("displayfields","string",false,"要隱藏的區塊，逗號分隔，只接受 payout / stack / nextblind / marquee。留空代表全部顯示。","Comma-separated blocks to hide; only payout / stack / nextblind / marquee are accepted. Empty means show everything.",{ ex: "payout,marquee" }),
					P("columnorder","string",false,"三欄順序，必須是 payout / center / info 的完整排列，殘缺值一律存成空字串。只在寬度大於 900px 的螢幕生效。","Column order; must be a full permutation of payout / center / info, otherwise stored as an empty string. Only applies above 900px width.",{ ex: "info,center,payout" })
				],
				response: [R("data","object","正規化後實際存入的五個欄位。","The five fields as actually stored after normalization.",null)],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "edituserchipset",method: "PUT",path: "/edituserchipset",title: { z: "修改籌碼組",e: "Update chip sets" },
				desc: { z: "更新個人化籌碼組合（每組含多顆籌碼）。",e: "Update personalized chip sets (each set holds multiple chips)." },
				auth: AUTHTOKEN,
				params: [P("sets","object[]",true,"籌碼組陣列。","Array of chip sets.",{ fields: [
					SUB("name","string","組合名稱。","Set name."),
					SUB("chips","object[]","籌碼陣列 [{ shape, value, color }]。","Chips [{ shape, value, color }].")
				],ex: [{ name: "Tournament",chips: [{ shape: "round",value: 100,color: "#000000" }] }] })],
				response: [R("data","object[]","更新後的籌碼組陣列。","The updated chip sets.",[SUB("name","string","組合名稱。","Set name."),R("chips","object[]","籌碼陣列。","Chips.",[SUB("shape","string","形狀。","Shape."),SUB("value","int","面額。","Value."),SUB("color","string","顏色。","Color.")])])],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "gettoolfavorite",method: "GET",path: "/gettoolfavorite",title: { z: "取得工具最愛",e: "Get tool favorites" },
				desc: { z: "取得登入使用者收藏的小工具頁面清單。",e: "Get the signed-in user's favorite tool page list." },
				auth: AUTHTOKEN,
				params: [],
				response: [R("data","string[]","工具 href 陣列，例如 tool/potodds.html。","Tool href array, e.g. tool/potodds.html.",null)],
				errors: [ETOKEN]
			},
			{
				id: "edittoolfavorite",method: "PUT",path: "/edittoolfavorite",title: { z: "更新工具最愛",e: "Update tool favorites" },
				desc: { z: "更新登入使用者收藏的小工具頁面清單。",e: "Update the signed-in user's favorite tool page list." },
				auth: AUTHTOKEN,
				params: [P("favorites","string[]",true,"工具 href 陣列，允許 tool/*.html、gto.html。","Tool href array; accepts tool/*.html and gto.html.",{ ex: ["tool/potodds.html","tool/icm.html"] })],
				response: [R("data","string[]","更新後的工具 href 陣列。","Updated tool href array.",null)],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "edituser",method: "PUT",path: "/edituser",title: { z: "編輯個人資料",e: "Edit profile" },
				desc: { z: "更新登入者的基本個人資料，只接受 email / name / phone 三個欄位。",e: "Update the signed-in user's basic profile; only email / name / phone are accepted." },
				auth: AUTHTOKEN,
				params: [
					P("email","string",true,"Email。","Email.",{ ex: "alvin@example.com" }),
					P("name","string",true,"顯示名稱。","Display name.",{ ex: "Alvin" }),
					P("phone","string",true,"電話。","Phone.",{ ex: "0912345678" })
				],
				response: [R("data","object","更新後的使用者物件（已排除 token / verifytoken / uid 等敏感欄位）。","The updated user object (sensitive fields token / verifytoken / uid excluded).",[
					SUB("id","int","使用者 id。","User id."),
					SUB("name","string","顯示名稱。","Display name."),
					SUB("email","string","Email。","Email."),
					SUB("phone","string","電話。","Phone."),
					SUB("playerid","string","玩家代碼。","Player code."),
					SUB("permission","int","權限等級。","Permission level.")
				])],
				errors: [ETOKEN,EREQ]
			}
		]
	},
	{
		key: "admin",
		title: { z: "帳號管理（管理員）",e: "User Administration (Admin)" },
		desc: { z: "管理員專用的使用者清單、權限與封鎖管理。",e: "Admin-only user listing, permission and block/ban management." },
		endpoints: [
			{
				id: "getuserlist",method: "GET",path: "/getuserlist",title: { z: "使用者清單",e: "User list" },
				desc: { z: "管理員取得所有未刪除的使用者。",e: "Admin lists all non-deleted users." },
				auth: AUTHADMIN,params: [],
				response: [R("data","object[]","使用者陣列。","Array of users.",[
					SUB("id","int","使用者 id。","User id."),
					SUB("name","string","顯示名稱。","Display name."),
					SUB("email","string","Email。","Email."),
					SUB("permission","int","權限等級。","Permission level."),
					SUB("createtime","string","建立時間。","Creation time."),
					SUB("updatetime","string","更新時間。","Update time.")
				])],
				errors: [ETOKEN,EPERM]
			},
			{
				id: "edituserpermission",method: "PUT",path: "/edituserpermission/{userid}",title: { z: "修改使用者權限",e: "Update user permission" },
				desc: { z: "管理員調整指定使用者的權限等級。",e: "Admin adjusts a user's permission level." },
				auth: AUTHADMIN,
				params: [pathparam("userid","使用者 id。","User id.",7),P("permission","string",true,"權限等級：1~5。","Permission level: 1-5.",{ ex: "4" })],
				response: dataok(),errors: [ETOKEN,EPERM,EREQ]
			},
			{
				id: "blockuser",method: "POST",path: "/blockuser/{userid}",title: { z: "封鎖使用者",e: "Block user" },
				desc: { z: "管理員暫時封鎖使用者一段時間。",e: "Admin temporarily blocks a user for a period." },
				auth: AUTHADMIN,
				params: [pathparam("userid","使用者 id。","User id.",7),P("reason","string",true,"封鎖原因。","Block reason.",{ ex: "violation" }),P("blocktime","string",true,"封鎖到期時間。","Block expiry time.",{ ex: "2026-07-01 00:00" })],
				response: dataok(),errors: [ETOKEN,EPERM,EREQ]
			},
			{
				id: "banuser",method: "POST",path: "/banuser/{userid}",title: { z: "永久封鎖使用者",e: "Ban user" },
				desc: { z: "管理員永久封鎖使用者。",e: "Admin permanently bans a user." },
				auth: AUTHADMIN,
				params: [pathparam("userid","使用者 id。","User id.",7),P("reason","string",true,"封鎖原因。","Ban reason.",{ ex: "severe violation" })],
				response: dataok(),errors: [ETOKEN,EPERM,EREQ]
			},
			{
				id: "unbanuser",method: "POST",path: "/unbanuser/{userid}",title: { z: "解除封鎖",e: "Unban user" },
				desc: { z: "管理員解除使用者的永久封鎖：刪除該使用者在封鎖名單中的紀錄，登入檢查不再判定為封鎖。硬刪除，沒有軟刪欄位。",e: "Admin lifts a permanent ban: the user's row in the ban list is deleted so the login check no longer treats them as banned. A hard delete — the table has no soft-delete column." },
				auth: AUTHADMIN,params: [pathparam("userid","使用者 id。","User id.",7)],
				response: dataok(),errors: [ETOKEN,EPERM]
			},
			{
				id: "deleteuser",method: "DELETE",path: "/deleteuser/{userid}",title: { z: "刪除使用者",e: "Delete user" },
				desc: { z: "管理員軟刪除使用者。",e: "Admin soft-deletes a user." },
				auth: AUTHADMIN,params: [pathparam("userid","使用者 id。","User id.",7)],
				response: dataok(),errors: [ETOKEN,EPERM]
			},
			{
				id: "deleteuseraccount",method: "DELETE",path: "/deleteuseraccount",title: { z: "自行刪除帳號",e: "Delete own account" },
				desc: { z: "使用者刪除自己的帳號。**硬刪除、無法復原**，且只作用在 token 擁有者自己身上（與管理員的 deleteuser 軟刪除別人不同）。自己建立的場次、牌桌、手牌整棵資料樹會真的被刪掉；出現在別人場次裡的歷史手牌與座位列會保留但去識別化；auditlog 與 apilog 屬系統稽核紀錄，保留不刪。",e: "The user deletes their own account. **A hard delete that cannot be undone**, and it only ever affects the token owner (unlike the admin deleteuser, which soft-deletes someone else). The whole tree of sessions, tables and hands they created is really deleted; historical hand and seat rows inside other people's sessions are kept but anonymised; auditlog and apilog are system audit records and are kept." },
				auth: AUTHTOKEN,
				params: [P("confirmtext","string",true,"必須**完全等於**自己的 playerid（純編號，沒有前綴）。不相等就回 ERROR_confirm_text_error，什麼都不會刪。前端已經二次確認，後端仍獨立檢查一次。","Must be **exactly equal** to your own playerid (a plain number, no prefix). Anything else returns ERROR_confirm_text_error and nothing is deleted. The frontend already double-confirms; the backend still checks independently.",{ ex: "10287" })],
				response: dataok(),
				errors: [ETOKEN,ERR("400","ERROR_confirm_text_error","confirmtext 與自己的 playerid 不一致，未執行任何刪除。","confirmtext does not match your own playerid; nothing was deleted."),ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "getauditlog",method: "GET",path: "/getauditlog",title: { z: "操作稽核紀錄",e: "Audit log" },
				desc: { z: "管理員查詢資料操作稽核紀錄，最多回傳 200 筆（依 id 遞減）。",e: "Admin queries data-mutation audit log entries, at most 200 rows (ordered by id descending)." },
				auth: AUTHADMIN,
				params: [
					queryparam("userid","string","依操作者使用者 id 過濾。","Filter by the operator's user id."),
					queryparam("tablename","string","依資料表名稱過濾，例如 user、sessionplayer。","Filter by table name, e.g. user, sessionplayer."),
					queryparam("action","string","依操作類型過濾。","Filter by action type."),
					queryparam("recordid","string","依目標資料列 id 過濾。","Filter by the target row id.")
				],
				response: [R("data","object[]","稽核紀錄陣列。","Array of audit log rows.",[
					SUB("id","int","紀錄 id。","Log id."),
					SUB("userid","int","操作者使用者 id。","Operator user id."),
					SUB("username / useremail / userplayerid","string","操作者姓名／Email／玩家代碼。","Operator name / email / player code."),
					SUB("tablename","string","資料表名稱。","Table name."),
					SUB("recordid","string","目標資料列 id。","Target row id."),
					SUB("action","string","操作類型。","Action type."),
					SUB("createtime","string","發生時間。","Occurred at.")
				])],
				errors: [ETOKEN,EPERM]
			},
			{
				id: "getapilog",method: "GET",path: "/getapilog",title: { z: "API 呼叫紀錄",e: "API call log" },
				desc: { z: "管理員分頁查詢後端 API 呼叫紀錄（由 ApiLogMiddleware 於每次請求寫入）。",e: "Admin paginated query of backend API call log entries (written by ApiLogMiddleware on every request)." },
				auth: AUTHADMIN,
				params: [
					queryparam("userid","string","依使用者 id 過濾。","Filter by user id."),
					queryparam("keyword","string","比對使用者姓名／Email／玩家代碼／API 路徑／方法／IP。","Match against user name / email / player code / API path / method / IP."),
					queryparam("erroronly","string","帶 1 時只列狀態碼非 200 的紀錄（含無狀態碼）。","Pass 1 to list only entries whose status code is not 200 (including missing status codes)."),
					queryparam("page","int","頁碼，預設 1。","Page number, default 1."),
					queryparam("limit","int","每頁筆數，預設 20，上限 200。","Page size, default 20, max 200."),
					queryparam("order","string","排序欄位，只接受 <code>createtime</code> / <code>username</code> / <code>path</code> / <code>statuscode</code>；其他值一律忽略、退回預設（最新的在前）。<b>欄位名走寫死的白名單</b>，不是拿參數去組 SQL。","Sort column; only <code>createtime</code> / <code>username</code> / <code>path</code> / <code>statuscode</code> are accepted. Any other value is ignored and the default (newest first) is used. <b>The column name comes from a hardcoded whitelist</b>, never from the parameter itself."),
					queryparam("direction","string","排序方向，<code>desc</code> 為降冪，其餘一律視為升冪。取不到值的列一律排最後（NULLS LAST），與前端表格一致。","Sort direction; <code>desc</code> for descending, anything else is treated as ascending. Rows with no value always sort last (NULLS LAST), matching the front-end tables.")
				],
				response: [
					R("data.logs","object[]","呼叫紀錄陣列。","Array of API call log rows.",[
						SUB("id","int","紀錄 id。","Log id."),
						SUB("userid","int","呼叫者使用者 id（可為 null）。","Caller user id (nullable)."),
						SUB("username / useremail / userplayerid","string","呼叫者姓名／Email／玩家代碼。","Caller name / email / player code."),
						SUB("path","string","請求路徑。","Request path."),
						SUB("method","string","HTTP 方法。","HTTP method."),
						SUB("statuscode","int","回應狀態碼。","Response status code."),
						SUB("createtime","string","發生時間。","Occurred at.")
					],"limit"),
					R("data.pagination","object","分頁資訊。","Pagination info.",[
						SUB("page","int","目前頁碼。","Current page."),
						SUB("limit","int","每頁筆數。","Page size."),
						SUB("total","int","總筆數。","Total count."),
						SUB("totalpages","int","總頁數。","Total pages."),
						SUB("hasprev","bool","是否有上一頁。","Whether a previous page exists."),
						SUB("hasnext","bool","是否有下一頁。","Whether a next page exists.")
					])
				],
				errors: [ETOKEN,EPERM]
			}
		]
	},

	{
		key: "contact",
		title: { z: "聯絡訊息",e: "Contact Messages" },
		desc: { z: "訪客留言與後台管理回覆。",e: "Visitor messages and admin-side replies." },
		endpoints: [
			{
				id: "newcontactmessage",method: "POST",path: "/newcontactmessage",title: { z: "送出聯絡訊息",e: "Submit contact message" },
				desc: { z: "訪客送出聯絡表單，無需登入（帶 Token 時會關聯到帳號）。同一 IP 每 10 分鐘最多 3 筆（取不到 IP 時改以 email 計數），超限回 429。",e: "Visitors submit the contact form without signing in (a token, if present, links it to the account). Rate limited to 3 per IP per 10 minutes (falls back to counting by email when no IP), returning 429 when exceeded." },
				auth: AUTHOPEN,
				params: [
					P("name","string",true,"姓名（上限 100 字）。","Name (max 100 chars).",{ ex: "Alvin" }),
					P("email","string",true,"Email（需含 @，上限 150 字）。","Email (must contain @, max 150 chars).",{ ex: "alvin@example.com" }),
					P("subject","string",false,"主旨（上限 150 字）。","Subject (max 150 chars).",{ ex: "Question about pricing" }),
					P("message","string",true,"訊息內容（上限 3000 字）。","Message body (max 3000 chars).",{ ex: "Hello, I have a question." })
				],
				response: dataok(),
				errors: [EREQ,ERR("429","ERROR_too_many_requests","同一 IP 10 分鐘內超過 3 筆。","More than 3 submissions from the same IP within 10 minutes."),ERR("500","ERROR_unknow_error_pls_tell_the_admin","伺服器內部錯誤。","Internal server error.")]
			},
			{
				id: "getcontactmessages",method: "GET",path: "/getcontactmessages",title: { z: "聯絡訊息列表",e: "List contact messages" },
				desc: { z: "後台分頁查詢聯絡訊息，可依狀態過濾。",e: "Admin paginated query of contact messages, filterable by status." },
				auth: AUTHADMIN,
				params: [queryparam("page","int","頁碼，預設 1。","Page number, default 1."),queryparam("limit","int","每頁筆數，預設 20，上限 100。","Page size, default 20, max 100."),queryparam("status","string","new / read / done。","new / read / done.")],
				response: [
					R("data.messages","object[]","訊息陣列。","Array of messages.",[
						SUB("id","int","訊息 id。","Message id."),
						SUB("name / email / subject / message","string","送出者與內容。","Sender and content."),
						SUB("status","string","new / read / done。","new / read / done."),
						SUB("username / userplayerid","string","關聯帳號的名稱／玩家代碼（未登入送出為 null）。","Linked account's name / player code (null if submitted anonymously)."),
						SUB("createtime","string","建立時間。","Creation time.")
					],"limit"),
					R("data.pagination","object","分頁資訊。","Pagination info.",[
						SUB("page","int","目前頁碼。","Current page."),
						SUB("limit","int","每頁筆數。","Page size."),
						SUB("total","int","總筆數。","Total count."),
						SUB("totalpages","int","總頁數。","Total pages."),
						SUB("hasprev","bool","是否有上一頁。","Whether a previous page exists."),
						SUB("hasnext","bool","是否有下一頁。","Whether a next page exists.")
					])
				],
				errors: [ETOKEN,EPERM]
			},
			{
				id: "editcontactmessage",method: "PUT",path: "/editcontactmessage/{messageid}",title: { z: "更新訊息狀態",e: "Update message status" },
				desc: { z: "後台變更聯絡訊息的處理狀態。",e: "Admin changes the handling status of a contact message." },
				auth: AUTHADMIN,
				params: [pathparam("messageid","訊息 id。","Message id.",12),P("status","string",true,"new / read / done。","new / read / done.",{ ex: "read" })],
				response: dataok(),errors: [ETOKEN,EPERM,EREQ]
			},
			{
				id: "replycontactmessage",method: "POST",path: "/replycontactmessage/{messageid}",title: { z: "回覆訊息",e: "Reply to message" },
				desc: { z: "後台以 Email 回覆聯絡訊息。",e: "Admin replies to a contact message by email." },
				auth: AUTHADMIN,
				params: [pathparam("messageid","訊息 id。","Message id.",12),P("message","string",true,"回覆內容（上限 5000 字）。","Reply body (max 5000 chars).",{ ex: "Thanks for reaching out." }),P("subject","string",false,"主旨（上限 150 字）。","Subject (max 150 chars).",{ ex: "Re: your question" })],
				response: dataok(),errors: [ETOKEN,EPERM,EREQ]
			}
		]
	},
	{
		key: "type",
		title: { z: "賽事類型",e: "Event Types" },
		desc: { z: "遊戲／買入／結構等賽事模板的增改刪查。",e: "Create, update, delete and read of game / buy-in / structure event templates." },
		endpoints: [
			{
				id: "gettypelist",method: "GET",path: "/gettypelist",title: { z: "類型列表",e: "Type list" },
				desc: { z: "取得登入者的賽事類型，依 game / limit / stack / event 分組。",e: "Get the signed-in user's event types, grouped by game / limit / stack / event." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object","分組後的類型集合。","Grouped type collection.",[
					R("game","object[]","遊戲類型。","Game types.",[SUB("id","int","類型 id。","Type id."),SUB("name","string","名稱。","Name.")]),
					R("limit","object[]","限注類型。","Limit types.",[SUB("id","int","類型 id。","Type id."),SUB("name","string","名稱。","Name.")]),
					R("stack","object[]","籌碼結構類型。","Stack types.",[SUB("id","int","類型 id。","Type id."),SUB("name","string","名稱。","Name.")]),
					R("event","object[]","賽事類型。","Event types.",[SUB("id","int","類型 id。","Type id."),SUB("name","string","名稱。","Name.")])
				])],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "getgametypesettinglist",method: "GET",path: "/getgametypesettinglist",title: { z: "遊戲類型設定列表",e: "Game type settings" },
				desc: { z: "取得全站遊戲類型與流程設定。",e: "Get the site-wide game types and their flow settings." },
				auth: AUTHSUPERADMIN,params: [],
				response: [R("data","object[]","遊戲類型陣列。","Array of game types.",[
					SUB("id","int","類型 id。","Type id."),SUB("code","string","代碼。","Code."),SUB("name","string","名稱。","Name."),
					SUB("description","string","說明。","Description."),SUB("enabled","bool","是否啟用。","Whether enabled."),SUB("flow","object[]","流程步驟。","Flow steps.")
				])],
				errors: [ETOKEN,EPERM]
			},
			{
				id: "savegametypesetting",method: "POST",path: "/savegametypesetting",title: { z: "儲存遊戲類型",e: "Save game type" },
				desc: { z: "帶 id 為修改，沒帶為新增。",e: "Edits when id is sent, creates otherwise." },
				auth: AUTHSUPERADMIN,
				params: [
					P("id","int",false,"要修改的類型 id。","The type id to edit.",null),
					P("code","string",true,"代碼，1～20 個英文大寫或數字。ZZ 為必要的其他類型，一律啟用。","Code: 1–20 uppercase letters or digits. ZZ is the required fallback type and is always enabled.",{ ex: "HE" }),
					P("name","string",true,"名稱。","Name.",{ ex: "Hold'em" }),
					P("description","string",false,"說明。","Description.",{ ex: "" }),
					P("enabled","bool",false,"是否啟用，預設 true。","Whether enabled, default true.",{ ex: true }),
					P("flow","object[]",false,"流程步驟：kind、title、detail、cardcount、actionfrom、condition；留空時套用預設流程。","Flow steps: kind, title, detail, cardcount, actionfrom, condition; the default flow is used when empty.",null)
				],
				response: [R("data.id","int","類型 id。","Type id.",null)],
				errors: [ETOKEN,ERR("400","ERROR_invalid_gametype_code","代碼格式不符。","Invalid code format."),ERR("409","ERROR_duplicate_gametype_code","代碼已存在。","The code already exists."),ERR("404","ERROR_type_not_found","找不到類型。","Type not found."),EREQ,EPERM]
			},
			{
				id: "deletegametypesetting",method: "POST",path: "/deletegametypesetting/{gametypeid}",title: { z: "刪除遊戲類型",e: "Delete game type" },
				desc: { z: "軟刪除遊戲類型；代碼 ZZ 不能刪除。",e: "Soft-delete a game type; code ZZ cannot be deleted." },
				auth: AUTHSUPERADMIN,params: [pathparam("gametypeid","類型 id。","Type id.",3)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_type_not_found","找不到類型。","Type not found."),ERR("400","ERROR_zz_required","ZZ 是必要類型。","ZZ is a required type."),EPERM]
			}
		]
	},
	{
		key: "club",
		title: { z: "協會",e: "Associations" },
		desc: { z: "管理自己的協會，及參與場次後取得的協會私人註解與排序。",e: "Manage owned associations and private notes/order for linked associations." },
		endpoints: [
			{
				id: "getclublist",method: "GET",path: "/getclublist",title: { z: "協會列表",e: "Association list" },
				"desc": { "z": "依本人排序取得自己擁有及已確認／已晉級參與場次的協會。後者自動加入且不重複；名稱、地址連動主辦者，ps 僅本人可見。Cache-Control: no-store。","e": "Get owned associations and associations from confirmed/advanced participation, in personal order. Links are added once. Names and addresses follow the owner; linked ps is private to the caller. Cache-Control: no-store." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object[]","協會陣列。","Array of associations.",[
					SUB("id","int","協會 id。","Association id."),
					SUB("name","string","名稱。","Name."),
					SUB("address","string","地址。","Address."),
					SUB("ps","string","備註。","Notes."),
					SUB("sortorder","int","本人保存的排列順序。","Personal saved display order."),
                    SUB("owned","bool","是否由本人擁有；false 只可編輯私人 ps。","Owned by caller; false allows private ps edits only.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "newclub",method: "POST",path: "/newclub",title: { z: "新增協會",e: "Create association" },
				desc: { z: "建立協會。",e: "Create an association." },
				auth: AUTHTOKEN,
				params: [P("name","string",true,"名稱。","Name.",{ ex: "Royal Flush Club" }),P("address","string",true,"地址。","Address.",{ ex: "Taipei" }),P("ps","string",false,"備註。","Notes.",{ ex: "" })],
				response: dataok(),errors: [ETOKEN,EREQ,EPERM]
			},
			{
				"id": "editcluborder","method": "PUT","path": "/editcluborder","title": { "z": "儲存協會排序","e": "Save association order" },
				"desc": { "z": "重排本人清單內所有有效協會（包含參與取得的協會），不改他人的排序。原清單已改變時回 409，不覆寫新順序。","e": "Reorder all active associations in the caller's list, including linked associations, without changing anyone else's order. A changed original list returns 409." },
				"auth": AUTHTOKEN,
				"params": [P("clubidlist","int[]",true,"完整的新順序，不可重複。","Complete new order, without duplicates."),P("previousidlist","int[]",true,"讀取時的完整原順序。","Complete original order when loaded.")],
				"response": [R("data","object[]","保存後的完整協會清單。","Complete saved association list.")],
				"errors": [ETOKEN,EREQ,EPERM,ERR("409","ERROR_club_order_conflict","清單已更新，請重新載入。","The list changed. Reload it.")]
			},
			{
    "id": "editclubnote",
    "method": "PUT",
    "path": "/editclubnote/{clubid}",
    "title": {
        "z": "編輯私人協會註解",
        "e": "Edit private association note"
    },
    "desc": {
        "z": "只能編輯登入者清單內、由他人擁有的協會私人 ps；不接受 userid、name、address 等其他欄位。主辦者維護的名稱、地址與原備註不受影響。其他帳號及管理員不會讀到本人的私人 ps。自己的協會請使用 editclub。",
        "e": "Edit only private ps for a linked association owned by another account. Other fields such as userid, name and address are rejected. Organizer metadata and notes stay unchanged. Other accounts, including admins, cannot read this private ps. Use editclub for owned associations."
    },
    "auth": AUTHTOKEN,
    "params": [
        {
            "name": "clubid",
            "type": "int",
            "req": true,
            "loc": "path",
            "desc": {
                "z": "協會 id。",
                "e": "Association ID."
            }
        },
        {
            "name": "ps",
            "type": "string",
            "req": true,
            "loc": "body",
            "desc": {
                "z": "私人註解，最多 1,000 字元，可空字串。",
                "e": "Private note, at most 1,000 Unicode characters; empty clears it."
            }
        }
    ],
    "response": [
        {
            "name": "data",
            "type": "string",
            "desc": {
                "z": "成功為空字串；no-store。",
                "e": "Empty on success; no-store."
            }
        }
    ],
    "errors": [ETOKEN,EREQ,EPERM]
},
{
				id: "editclub",method: "PUT",path: "/editclub/{clubid}",title: { z: "編輯協會",e: "Edit association" },
				desc: { z: "更新協會資料。",e: "Update association data." },
				auth: AUTHTOKEN,
				params: [pathparam("clubid","協會 id。","Association id.",3),P("name","string",true,"名稱。","Name.",{ ex: "Royal Flush Club" }),P("address","string",true,"地址。","Address.",{ ex: "Taipei" }),P("ps","string",false,"備註。","Notes.",{ ex: "" })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Association not found."),EREQ,EPERM]
			},
			{
				id: "deleteclub",method: "DELETE",path: "/deleteclub/{clubid}",title: { z: "刪除協會",e: "Delete association" },
				desc: { z: "軟刪除協會。",e: "Soft-delete an association." },
				auth: AUTHTOKEN,params: [pathparam("clubid","協會 id。","Association id.",3)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Association not found."),EPERM]
			}
		]
	},
	{
		key: "follow",
		title: { z: "追隨主辦單位",e: "Following organizers" },
		desc: { z: "追隨主辦單位，可指定只追隨其中某些協會地點。完全私密：主辦單位查不到誰追隨他，也看不到人數。",e: "Follow an organizer, optionally narrowed to specific venues. Fully private: organizers cannot see who follows them or how many." },
		endpoints: [
			{
				id: "getfollowtargetlist",method: "GET",path: "/getfollowtargetlist",title: { z: "可追隨清單",e: "Followable list" },
				desc: { z: "從「使用者本來就看得到的場次」反推可追隨的主辦單位與地點，並帶出目前的追隨狀態。不會列出使用者看不到的東西。",e: "Derives followable organizers and venues from sessions the user can already see, with current follow state. Never lists anything the user cannot see." },
				auth: AUTHTOKEN,
				params: [queryparam("keyword","string","以協會名稱過濾。","Filter by venue name."),queryparam("limit","int","上限 200，預設 100。","Max 200, default 100.")],
				response: [R("data","object","可追隨清單。","Followable list.",[
					SUB("followtargetlist","array","每筆是一個主辦單位，含 clublist 地點清單與 followed / allclubed / notifyed 狀態。","One entry per organizer, with a clublist plus followed / allclubed / notifyed state.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "getfollowlist",method: "GET",path: "/getfollowlist",title: { z: "我的追隨清單",e: "My following list" },
				desc: { z: "以主辦單位為單位回傳自己的追隨設定。不回主辦者姓名。",e: "Returns the caller's follow settings grouped by organizer. Organizer names are never returned." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object","追隨清單。","Following list.",[
					SUB("followlist","array","每筆含 followuserid / allclubed / notifyed / followclubidlist / clublist。","Each entry has followuserid / allclubed / notifyed / followclubidlist / clublist.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "newfollow",method: "POST",path: "/newfollow",title: { z: "設定追隨",e: "Set following" },
				desc: { z: "建立或更新對某位主辦單位的追隨範圍。這是**整組取代**：body 描述的是最終想要的範圍，重送不會產生第二筆。",e: "Create or update the follow scope for one organizer. This replaces the whole scope; resending does not create duplicates." },
				auth: AUTHTOKEN,
				params: [
					P("followuserid","string",true,"主辦單位的 userid。","Organizer user id.",{ ex: "12" }),
					P("allclubed","boolean",false,"true = 全部地點（預設）；false = 只追 clubidlist。","true = all venues (default); false = only clubidlist.",{ ex: true }),
					P("clubidlist","array",false,"allclubed 為 false 時必填，至少一個地點 id。","Required when allclubed is false; at least one venue id.",{ ex: [3] }),
					P("notifyed","boolean",false,"開新場次時要不要通知，預設 true。","Whether to notify on new sessions, default true.",{ ex: true })
				],
				response: [R("data","object","追隨結果。","Follow result.",[
					SUB("followuserid","int","主辦單位的 userid。","Organizer user id."),
					SUB("allclubed","boolean","是否為全部地點。","Whether all venues are followed."),
					SUB("notifyed","boolean","通知是否開啟。","Whether notifications are on.")
				])],
				errors: [ETOKEN,EREQ,ERR("400","ERROR_cannot_follow_self","不能追隨自己。","You cannot follow yourself."),ERR("404","ERROR_follow_target_not_found","查無可追隨的主辦單位（包含看不到那位主辦單位、或指定了他沒有的地點）。","Organizer not found, or the venue does not belong to a session you can see.")]
			},
			{
				id: "editfollow",method: "PUT",path: "/editfollow/{followuserid}",title: { z: "追隨通知開關",e: "Follow notification toggle" },
				desc: { z: "只改通知開關，以主辦單位為單位（他底下每一列都改成同一個值）。",e: "Toggles notifications for one organizer (every row under that organizer is set to the same value)." },
				auth: AUTHTOKEN,
				params: [pathparam("followuserid","主辦單位的 userid。","Organizer user id.",12),P("notifyed","boolean",true,"是否開啟通知。","Whether notifications are on.",{ ex: false })],
				response: [R("data","object","結果。","Result.",[
					SUB("followuserid","int","主辦單位的 userid。","Organizer user id."),
					SUB("notifyed","boolean","通知是否開啟。","Whether notifications are on.")
				])],
				errors: [ETOKEN,EREQ,ERR("404","ERROR_follow_not_found","查無追隨紀錄。","Follow not found.")]
			},
			{
				id: "deletefollow",method: "DELETE",path: "/deletefollow/{followuserid}",title: { z: "取消追隨",e: "Unfollow" },
				desc: { z: "取消追隨這位主辦單位（他底下每一列都軟刪）。",e: "Unfollow this organizer (every row under that organizer is soft-deleted)." },
				auth: AUTHTOKEN,params: [pathparam("followuserid","主辦單位的 userid。","Organizer user id.",12)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_follow_not_found","查無追隨紀錄。","Follow not found.")]
			}
		]
	},
	{
		key: "session",
		title: { z: "場次",e: "Sessions" },
		desc: { z: "場次（賽事／現金桌）的查詢、建立、編輯、複製與關聯設定。",e: "Query, create, edit, copy and link sessions (tournaments / cash games)." },
		endpoints: [
			{
				id: "getsessionlist",method: "GET",path: "/getsessionlist",title: { z: "場次列表",e: "Session list" },
				desc: { z: "分頁查詢場次，支援日期、協會、類型、名稱與快速過濾，並回傳個人統計。",e: "Paginated session query with date, association, type, name and quick filters, plus personal stats." },
				auth: AUTHTOKEN,
				params: [
					queryparam("startdate","string","起始日期。","Start date."),
					queryparam("enddate","string","結束日期。","End date."),
					queryparam("club","string","依協會過濾。","Filter by association."),
					queryparam("gametype","string","依遊戲類型過濾。","Filter by game type."),
					queryparam("name","string","依名稱過濾。","Filter by name."),
					queryparam("quickfilter","string","快速過濾：registerable / owned / joined / followed。","Quick filter: registerable / owned / joined / followed."),
					queryparam("page","int","頁碼，預設 1。","Page number, default 1."),
					queryparam("limit","int","每頁筆數，預設 40。","Page size, default 40."),
					queryparam("order","string","排序欄位，只接受 <code>starttime</code> / <code>name</code> / <code>profit</code>；其他值一律忽略、退回預設（開始時間新的在前）。<b>欄位名走寫死的白名單</b>。刻意不開放「買入」與「名次」—— 那兩欄的顯示值是前端由多個欄位算出來的，用任何單一欄位排都會與畫面不一致。","Sort column; only <code>starttime</code> / <code>name</code> / <code>profit</code> are accepted. Any other value is ignored and the default (newest start time first) is used. <b>The column name comes from a hardcoded whitelist.</b> Buy-in and place are deliberately not sortable — those displayed values are computed on the client from several columns, so ordering by any single column would disagree with what is shown."),
					queryparam("direction","string","排序方向，<code>desc</code> 為降冪，其餘一律視為升冪。取不到值的列一律排最後（NULLS LAST）。","Sort direction; <code>desc</code> for descending, anything else is treated as ascending. Rows with no value always sort last (NULLS LAST).")
				],
				response: [
					R("data.sessions","object[]","場次陣列（每筆另含 myregistration）。","Array of sessions (each also includes myregistration).",sessionfields().concat([R("myregistration","object","登入者在此場次的報名（未報名為 null）。","The signed-in user's registration in this session (null if none).",registrationfields())]),"limit"),
					R("data.stats","object","個人統計。","Personal stats.",[
						SUB("gamecount","int","場數。","Number of games."),
						SUB("totalprofit","int","總損益。","Total profit."),
						SUB("avgduration","int","以場次起訖時間計算的平均分鐘數。同日結束早於開始視為跨午夜、結束加一天；其他倒置或缺失區間不納入平均。沒有有效時段時為 0，場次數與盈虧不受影響。","Average session duration in minutes. A same-date end earlier than the start is treated as overnight (+1 day). Other reversed or missing ranges are excluded. Returns 0 when no valid duration exists; counts and profit are unchanged.")
					]),
					R("data.pagination","object","分頁資訊。","Pagination info.",paginationfields())
				],
				errors: [ETOKEN]
			},
			{
				id: "getsession",method: "GET",path: "/getsession/{sessionid}",title: { z: "取得場次",e: "Get session" },
				desc: { z: "取得單一場次完整資訊，含權限、報名狀態、關聯與計時器設定。",e: "Get a full session, including permissions, registration state, relations and timer settings." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","場次完整物件。","The full session object.",[
					SUB("id","int","場次 id。","Session id."),
					SUB("isown","bool","是否為擁有者。","Whether the caller is the owner."),
					SUB("accessrole","string","存取角色（owner / staff / player…）。","Access role (owner / staff / player…)."),
					R("chips","object[]","籌碼設定。","Chip settings.",chipfields()),
					R("schedule","object","排程設定。","Schedule settings.",[SUB("autostartbytime","bool","是否依時間自動開賽。","Auto-start by time."),SUB("autostarttime","string","自動開賽時間。","Auto-start time.")])
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "newsession",method: "POST",path: "/newsession",title: { z: "新增場次",e: "Create session" },
				desc: { z: "建立新場次（錦標賽或現金桌）。裁判或助理在僱主的協會開主辦場次時，場次歸主辦者並記錄建立人；含完整買入／重買／再入／加買等設定。",e: "Create a new session (tournament or cash game). When a floor or assistant creates a hosted session in an employer's club, it belongs to the organizer and the creator is recorded. Comes with full buy-in / rebuy / reentry / addon settings." },
				auth: AUTHTOKEN,
				params: [
					P("gametype","string",true,"遊戲類型：cash / tournament / limited。","Game type: cash / tournament / limited.",{ ex: "tournament" }),
					P("name","string",true,"場次名稱。","Session name.",{ ex: "Friday Main Event" }),
					P("clubid","string",true,"所屬協會 id。","Owning association id.",{ ex: "3" }),
					P("starttime","string",true,"開始時間。","Start time.",{ ex: "2026-07-01 19:00" }),
					P("endtime","string",true,"結束時間。","End time.",{ ex: "2026-07-01 23:00" }),
					P("place","string",true,"地點。","Place.",{ ex: "Taipei" }),
					P("totalbuyin","string",true,"總買入（顯示用字串）。","Total buy-in (display string).",{ ex: "1000" }),
					P("buyin","int",true,"買入金額。","Buy-in amount.",{ ex: 1000 }),
					P("rebuycount","int",true,"可重買次數。","Allowed rebuy count.",{ ex: 2 }),
					P("rebuybuyin","int",true,"每次重買金額。","Amount per rebuy.",{ ex: 1000 }),
					P("winprice","int",true,"獎金金額。","Prize amount.",{ ex: 5000 }),
					P("winthing","string",true,"獎品。","Prize item.",{ ex: "Trophy" }),
					P("buyinfee","int",false,"買入服務費。","Buy-in fee.",{ ex: 100 }),
					P("chip","int",false,"買入起始籌碼。","Starting chips for buy-in.",{ ex: 30000 }),
					P("rebuyfee","int",false,"重買服務費。","Rebuy fee.",{ ex: 100 }),
					P("rebuychip","int",false,"重買籌碼。","Rebuy chips.",{ ex: 30000 }),
					P("reentrycount","int",false,"可再入次數。","Allowed re-entry count.",{ ex: 1 }),
					P("reentrybuyin","int",false,"再入金額。","Re-entry amount.",{ ex: 1000 }),
					P("reentryfee","int",false,"再入服務費。","Re-entry fee.",{ ex: 100 }),
					P("reentrychip","int",false,"再入籌碼。","Re-entry chips.",{ ex: 30000 }),
					P("addoncount","int",false,"可加買次數。","Allowed add-on count.",{ ex: 1 }),
					P("addonbuyin","int",false,"加買金額。","Add-on amount.",{ ex: 1000 }),
					P("addonfee","int",false,"加買服務費。","Add-on fee.",{ ex: 100 }),
					P("addonchip","int",false,"加買籌碼。","Add-on chips.",{ ex: 30000 }),
					P("guaranteedprize","int",false,"保底獎金。","Guaranteed prize.",{ ex: 100000 }),
					P("maxseat","int",false,"每桌座位數，預設 9。","Seats per table, default 9.",{ ex: 9 }),
					P("linkuser","bool",false,"是否連動使用者帳號。","Whether to link user accounts.",{ ex: true }),
					P("private","bool",false,"是否為私人場次。","Whether the session is private.",{ ex: false }),
					P("owned","bool",false,"是否為主辦牌局（主辦人不參賽）。","Whether it is a hosted session (organizer does not play).",{ ex: false }),
					P("openregistration","bool",false,"是否開放玩家自行報名。","Whether self-registration is open.",{ ex: true }),
					P("unifiedhandrecord","bool",false,"是否啟用統一手牌記錄。","Whether unified hand recording is enabled.",{ ex: false }),
					P("inmoney","bool",false,"是否進入錢圈。","Whether in the money.",{ ex: false }),
					P("inft","bool",false,"是否進入決賽桌。","Whether at the final table.",{ ex: false }),
					P("antemode","string",false,"前注模式：ante / bigblindante，預設 bigblindante。","Ante mode: ante / bigblindante, default bigblindante.",{ ex: "bigblindante" }),
					P("gametypeid","string",false,"遊戲類型模板 id。","Game-type template id.",{ ex: "" }),
					P("limittypeid","string",false,"限注類型模板 id。","Limit-type template id.",{ ex: "" }),
					P("stacktypeid","string",false,"籌碼結構模板 id。","Stack-type template id.",{ ex: "" }),
					P("eventtypeid","string",false,"賽事類型模板 id。","Event-type template id.",{ ex: "" }),
					P("description","string",false,"說明。","Description.",{ ex: "" })
				],
				response: [R("data","int","新建立的場次 id。","The new session id.",null)],
				errors: [ETOKEN,EREQ,EROLE,EPERM]
			},
			{
				id: "copysession",method: "POST",path: "/copysession/{sessionid}",title: { z: "複製場次",e: "Copy session" },
				desc: { z: "複製整個場次，含牌桌、計時器級別、籌碼與獎金結構。",e: "Copy an entire session, including tables, timer levels, chips and prize structure." },
				auth: AUTHOWNER,params: [pathparam("sessionid","來源場次 id。","Source session id.",101)],
				response: [R("data","int","複製出的新場次 id。","The new copied session id.",null)],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "editsession",method: "PUT",path: "/editsession/{sessionid}",title: { z: "編輯場次",e: "Edit session" },
				desc: { z: "完整更新場次設定（欄位同 /newsession）。gametypeid / limittypeid / stacktypeid / eventtypeid 四個模板欄位為部分更新：request 未帶時不會清空既有值。",e: "Fully update session settings (fields identical to /newsession). The four template fields gametypeid / limittypeid / stacktypeid / eventtypeid are patched: when absent from the request the existing values are kept." },
				auth: AUTHFLOOR,params: [pathparam("sessionid","場次 id。","Session id.",101),P("（同 newsession）","mixed",true,"與新增場次相同的欄位集合；gametypeid / limittypeid / stacktypeid / eventtypeid 未帶時不更新。","The same field set as create session; gametypeid / limittypeid / stacktypeid / eventtypeid are left unchanged when omitted.",null)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EREQ,EROLE,EPERM]
			},
			{
				id: "editsessionsettings",method: "PUT",path: "/editsessionsettings/{sessionid}",title: { z: "局部更新設定",e: "Patch session settings" },
				desc: { z: "部分更新場次設定（所有欄位皆為選填），可同時更新籌碼與自動開賽設定。",e: "Partially update session settings (all fields optional); can update chips and auto-start together." },
				auth: AUTHFLOOR,params: [
					pathparam("sessionid","場次 id。","Session id.",101),
					P("name","string",false,"場次名稱。","Session name.",{ ex: "Friday Main Event" }),
					P("buyin","int",false,"買入金額。","Buy-in amount.",{ ex: 1000 }),
					P("antemode","string",false,"前注模式：ante / bigblindante。","Ante mode: ante / bigblindante.",{ ex: "bigblindante" }),
					P("openregistration","bool",false,"是否開放玩家自行報名。","Whether self-registration is open.",{ ex: true }),
					P("chips","object[]",false,"籌碼設定陣列。","Chip settings array.",{ ex: [{ value: 100,color: "#000000" }] }),
					P("autostartbytime","bool",false,"是否依時間自動開賽。屬計時器設定：僅擁有者、管理員或 floor / assistant 可改，dealer 帶此欄位會回 403 ERROR_no_permission。","Whether to auto-start by time. Timer-related: only the owner, admins, or floor / assistant staff may change it; a dealer sending this field gets 403 ERROR_no_permission.",{ ex: false }),
					P("raisecap","int",false,"每街加注次數上限。","Maximum raises per street.",{ ex: 4 }),
					P("ticketenabled","bool",false,"是否可用票券付款。","Whether ticket payment is allowed.",{ ex: false }),
					P("ticketvalue","int",false,"票券價值。","Ticket value.",{ ex: 1000 }),
					P("broadcastopen","bool",false,"是否開放場外轉播。","Whether the public broadcast is open.",{ ex: false }),
					P("broadcastdelay","int",false,"轉播延遲分鐘數。","Broadcast delay in minutes.",{ ex: 5 }),
					P("broadcastshowcard","bool",false,"轉播是否顯示底牌。","Whether the broadcast shows hole cards.",{ ex: true }),
					P("broadcasth4h","bool",false,"是否由裁判逐手放行。開啟當下的既有手牌視為已放行。","Whether hands are released one by one. Hands that already exist when it is turned on count as released.",{ ex: false }),
					P("brandname / brandcolor / brandlogo","string",false,"大螢幕的品牌名稱（最多 120 字）、主色與標誌網址。","Display-screen brand name (up to 120 characters), accent color and logo URL.",null),
					P("displayfields","string",false,"大螢幕要隱藏的區塊。","Blocks hidden on the display screen.",null),
					P("columnorder","string",false,"大螢幕的欄位順序。","Column order on the display screen.",null),
					P("（其餘 /newsession 欄位）","mixed",false,"/newsession 的任一欄位皆可帶入，均為選填。","Any field from /newsession may be sent; all optional.",null)
				],
				response: [R("data","object","更新後的場次物件。","The updated session object.",sessionfields().concat([R("chips","object[]","籌碼設定。","Chip settings.",chipfields()),SUB("autostartbytime","bool","是否依時間自動開賽。","Whether to auto-start by time.")]))],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "editsessionresult",method: "PUT",path: "/editsessionresult/{sessionid}",title: { z: "更新場次結果",e: "Update session result" },
				desc: { z: "登錄場次最終結果（損益、名次、獎品）。",e: "Record the final session result (profit, placement, prize)." },
				auth: AUTHFLOOR,
				params: [
					pathparam("sessionid","場次 id。","Session id.",101),
					P("reentrycount","int",true,"再入次數。","Re-entry count.",{ ex: 0 }),
					P("winprice","int",true,"獎金金額。","Prize amount.",{ ex: 5000 }),
					P("winthing","string",true,"獎品。","Prize item.",{ ex: "Trophy" }),
					P("place","string",true,"名次。","Placement.",{ ex: "1" }),
					P("totalbuyin","string",true,"總買入。","Total buy-in.",{ ex: "1000" }),
					P("inmoney","bool",false,"是否進入錢圈。","Whether in the money.",{ ex: true }),
					P("inft","bool",false,"是否進入決賽桌。","Whether at the final table.",{ ex: true })
				],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EREQ,EPERM]
			},
			{
				id: "searchsessionrelations",method: "GET",path: "/searchsessionrelations/{sessionid}",title: { z: "搜尋可關聯場次",e: "Search linkable sessions" },
				desc: { z: "搜尋同一擁有者底下可建立關聯的場次。",e: "Search sessions under the same owner that can be linked." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionid","場次 id。","Session id.",101),queryparam("keyword","string","名稱或 token。","Name or token."),queryparam("page","int","頁碼，預設 1。","Page number, default 1."),queryparam("limit","int","每頁筆數，預設 10。","Page size, default 10.")],
				response: [R("data","object","搜尋結果。","Search result.",[
					R("sessions","object[]","可關聯場次。","Linkable sessions.",[SUB("id","int","場次 id。","Session id."),SUB("name","string","場次名稱。","Session name."),SUB("token","string","場次 token。","Session token."),SUB("starttime","string","開始時間。","Start time.")],"limit"),
					R("pagination","object","分頁資訊。","Pagination info.",paginationfields())
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "editsessionrelations",method: "PUT",path: "/editsessionrelations/{sessionid}",title: { z: "設定場次關聯",e: "Set session relations" },
				desc: { z: "建立或更新多日／衛星賽關聯。",e: "Create or update multi-day / satellite relations." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionid","場次 id。","Session id.",101),P("relationtype","string",true,"satellite / multiday。","satellite / multiday.",{ ex: "satellite" }),P("direction","string",false,"outgoing / incoming，預設 outgoing。","outgoing / incoming, default outgoing.",{ ex: "outgoing" }),P("targetids","int[]",false,"目標場次 id 陣列。","Array of target session ids.",{ ex: [102,103] })],
				response: [R("data","object","更新後關聯。","Updated relations.",[R("outgoing","object[]","往外關聯場次。","Outgoing linked sessions.",relationsessionfields()),R("incoming","object[]","往內關聯場次。","Incoming linked sessions.",relationsessionfields())])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EREQ,EPERM]
			},
			{
				id: "deletesession",method: "DELETE",path: "/deletesession/{sessionid}",title: { z: "刪除場次",e: "Delete session" },
				desc: { z: "軟刪除場次，並在同一交易內連動軟刪其 seriessession（系列賽關聯）、sessionstaff（場次工作人員）與 sessionplayer（報名）。主辦者與助理可以刪除任何場次；裁判只能刪除沒有報名、入座、手牌、計時或工時紀錄的場次。",e: "Soft-delete a session, and within the same transaction soft-delete its seriessession (series links), sessionstaff (session staff) and sessionplayer (registrations). The organizer and assistants may delete any session; floors may delete only sessions with no registrations, seats, hands, timer activity or work records." },
				auth: AUTHFLOOR,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("403","ERROR_session_not_clean","裁判只能刪除沒有使用紀錄的場次；detail 附可以聯絡的人。","A floor may only delete sessions with no activity; detail says who to contact."),EROLE,EPERM]
			},
			{
				id: "batchcreatesessions",method: "POST",path: "/batchcreatesessions",title: { z: "批量建立多日賽",e: "Batch-create multi-day flights" },
				desc: { z: "一次建立多個 flight 場次（主辦、多日賽），並依 advancement 建立場次間的晉級（multiday）關聯，可選擇同時包成系列賽或附加到既有系列賽。最多 64 個 flight。",e: "Create multiple flight sessions (hosted, multi-day) in one call, link them via multiday relations per advancement, and optionally bundle them into a new series or attach to an existing one. Up to 64 flights." },
				auth: AUTHTOKEN,
				params: [
					P("common","object",true,"套用到所有 flight 的共用設定（clubid、starttime、endtime 為必填；其餘欄位同 /newsession，例如 buyin、rebuycount、chip、chips、maxseat 等）。","Shared settings applied to every flight (clubid, starttime, endtime required; other fields same as /newsession, e.g. buyin, rebuycount, chip, chips, maxseat).",{ ex: { clubid: "3",starttime: "2026-07-01 12:00",endtime: "2026-07-03 23:00",buyin: 1000,chip: 30000 } }),
					P("flights","object[]",true,"flight 陣列，每筆需有唯一的 key 與 name；schedule / starttime / endtime / description 可覆寫 common。最多 64 筆。","Array of flights; each needs a unique key and name. schedule / starttime / endtime / description may override common. Up to 64 items.",{ fields: [
						SUB("key","string","此 flight 在本次請求內的唯一代號，供 advancement 參照。","Unique key for this flight within the request, referenced by advancement."),
						SUB("name","string","場次名稱。","Session name."),
						SUB("schedule","object[]","賽程（級別／中場休息），格式同 /parsestructure 的輸出。","Schedule (levels/breaks), same shape as /parsestructure output."),
						SUB("starttime","string","覆寫 common 的開始時間（選填）。","Overrides common's start time (optional)."),
						SUB("endtime","string","覆寫 common 的結束時間（選填）。","Overrides common's end time (optional)."),
						SUB("description","string","覆寫 common 的說明（選填）。","Overrides common's description (optional).")
					],ex: [{ key: "day1a",name: "Day 1A" },{ key: "day1b",name: "Day 1B" },{ key: "day2",name: "Day 2" }] }),
					P("advancement","object[]",false,"晉級關聯陣列，from 需為 flights 的 key 陣列、to 為單一 key，代表 from 晉級到 to。","Array of advancement edges; from is an array of flight keys, to is a single key meaning from advances to to.",{ fields: [
						SUB("from","string[]","來源 flight key 陣列。","Array of source flight keys."),
						SUB("to","string","目標 flight key。","Target flight key.")
					],ex: [{ from: ["day1a","day1b"],to: "day2" }] }),
					P("seriesid","string",false,"附加到既有系列賽的 id（與 createseries 擇一）。","Id of an existing series to attach to (mutually exclusive with createseries).",{ ex: "" }),
					P("createseries","bool",false,"是否同時建立新系列賽並把所有 flight 加入。","Whether to also create a new series containing all flights.",{ ex: true }),
					P("seriesname","string",false,"新系列賽名稱，預設取第一個 flight 名稱。","New series name; defaults to the first flight's name.",{ ex: "Main Event Series" }),
					P("seriesscoringtype","string",false,"新系列賽計分方式：profit / place / points，預設 profit。","New series scoring type: profit / place / points, default profit.",{ ex: "profit" })
				],
				response: [
					R("data.flights","object","建立結果，key 為 flight key，值為新場次 id。","Creation result, keyed by flight key with the new session id as value.",null),
					R("data.flightcount","int","成功建立的 flight 數。","Number of flights created.",null),
					R("data.linkcount","int","建立的晉級關聯數。","Number of advancement links created.",null),
					R("data.seriesid","int","建立或附加的系列賽 id（無則為 null）。","The created or attached series id (null if none).",null)
				],
				errors: [ETOKEN,EREQ,ERR("400","ERROR_request_data_type_error","flight 數超過 64、key 重複、advancement 參照不存在的 key 等。","More than 64 flights, duplicate keys, or advancement referencing an unknown key, etc."),ERR("404","ERROR_series_not_found","指定附加的系列賽不存在。","The series specified to attach to was not found."),EPERM]
			}
		]
	},
	{
		key: "series",
		title: { z: "系列賽",e: "Series" },
		desc: { z: "把多場次組成系列賽，統計總成績並提供排行榜。",e: "Group multiple sessions into a series, aggregate results and provide a leaderboard." },
		endpoints: [
			{
				id: "getserieslist",method: "GET",path: "/getserieslist",title: { z: "系列賽列表",e: "Series list" },
				desc: { z: "取得系列賽列表：一般使用者看得到自己的與非私人的系列賽，管理員看得到全部。每筆含場次數與檢視者本人的盈虧／成本彙總。",e: "List series: regular users see their own plus non-private series; admins see all. Each row includes the session count and the viewer's own profit/cost aggregate." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object[]","系列賽陣列。","Array of series.",[
					SUB("id","int","系列賽 id。","Series id."),
					SUB("token","string","系列賽流水號。","Series token."),
					SUB("userid","int","建立者使用者 id。","Creator user id."),
					SUB("clubid","int","所屬協會 id。","Owning association id."),
					SUB("name","string","名稱。","Name."),
					SUB("description","string","說明。","Description."),
					SUB("starttime","string","開始時間。","Start time."),
					SUB("endtime","string","結束時間。","End time."),
					SUB("scoringtype","string","計分方式：profit / place / points。","Scoring type: profit / place / points."),
					SUB("private","bool","是否為私人系列賽。","Whether the series is private."),
					SUB("sessioncount","int","場次數。","Number of sessions."),
					SUB("totalprofit","int","檢視者本人的總盈虧。","The viewer's own total profit."),
					SUB("totalcost","int","檢視者本人的總成本。","The viewer's own total cost."),
					SUB("isowner","bool","是否為擁有者或管理員。","Whether the caller is the owner or an admin.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "getseries",method: "GET",path: "/getseries/{seriesid}",title: { z: "取得系列賽",e: "Get series" },
				desc: { z: "取得單一系列賽詳情，含所屬場次清單與彙總成績（以檢視者本人為準）。非擁有者僅能檢視非私人系列賽。",e: "Get a single series, including its session list and aggregate results (from the viewer's own perspective). Non-owners may only view non-private series." },
				auth: AUTHTOKEN,params: [pathparam("seriesid","系列賽 id。","Series id.",5)],
				response: [R("data","object","系列賽完整物件。","The full series object.",[
					SUB("id","int","系列賽 id。","Series id."),
					SUB("name","string","名稱。","Name."),
					SUB("clubname","string","所屬協會名稱。","Owning association name."),
					SUB("isowner","bool","是否為擁有者或管理員。","Whether the caller is the owner or an admin."),
					R("sessions","object[]","所屬場次（含每場 profit / cost）。","Sessions in the series (each with profit / cost).",relationsessionfields().concat([SUB("profit","int","該場盈虧。","This session's profit."),SUB("cost","int","該場成本。","This session's cost.")])),
					R("aggregate","object","彙總成績（以檢視者本人為準）。","Aggregate results (from the viewer's own perspective).",[
						SUB("sessioncount","int","場次數。","Number of sessions."),
						SUB("totalprofit","int","總盈虧。","Total profit."),
						SUB("totalcost","int","總成本。","Total cost."),
						SUB("totalwinprice","int","總獎金。","Total prize."),
						SUB("myentries","int","檢視者本人參賽場次數。","Number of sessions the viewer entered.")
					])
				])],
				errors: [ETOKEN,ERR("404","ERROR_series_not_found","找不到系列賽。","Series not found."),EPERM]
			},
			{
				id: "newseries",method: "POST",path: "/newseries",title: { z: "新增系列賽",e: "Create series" },
				desc: { z: "建立系列賽，可同時指定要加入的場次 id 陣列。",e: "Create a series, optionally with an initial array of session ids to include." },
				auth: AUTHTOKEN,
				params: [
					P("name","string",true,"名稱。","Name.",{ ex: "Summer Series" }),
					P("clubid","string",false,"所屬協會 id。","Owning association id.",{ ex: "3" }),
					P("description","string",false,"說明。","Description.",{ ex: "" }),
					P("starttime","string",false,"開始時間。","Start time.",{ ex: "2026-07-01 00:00" }),
					P("endtime","string",false,"結束時間。","End time.",{ ex: "2026-07-31 23:59" }),
					P("scoringtype","string",false,"計分方式：profit / points / place，預設 profit。","Scoring type: profit / points / place, default profit.",{ ex: "profit" }),
					P("private","bool",false,"是否為私人系列賽。","Whether the series is private.",{ ex: false }),
					P("sessionids","int[]",false,"要加入的場次 id 陣列（僅限本人擁有的場次）。","Array of session ids to include (only sessions owned by the caller).",{ ex: [101,102] })
				],
				response: [R("data","int","新建立的系列賽 id。","The new series id.",null)],
				errors: [ETOKEN,EREQ]
			},
			{
				id: "editseries",method: "PUT",path: "/editseries/{seriesid}",title: { z: "編輯系列賽",e: "Edit series" },
				desc: { z: "更新系列賽基本資料（不含所屬場次，場次請用 /editseriessessions）。",e: "Update series basic info (session membership is managed separately via /editseriessessions)." },
				auth: AUTHTOKEN,
				params: [
					pathparam("seriesid","系列賽 id。","Series id.",5),
					P("name","string",true,"名稱。","Name.",{ ex: "Summer Series" }),
					P("clubid","string",false,"所屬協會 id。","Owning association id.",{ ex: "3" }),
					P("description","string",false,"說明。","Description.",{ ex: "" }),
					P("starttime","string",false,"開始時間。","Start time.",{ ex: "2026-07-01 00:00" }),
					P("endtime","string",false,"結束時間。","End time.",{ ex: "2026-07-31 23:59" }),
					P("scoringtype","string",false,"計分方式：profit / points / place。","Scoring type: profit / points / place.",{ ex: "profit" }),
					P("private","bool",false,"是否為私人系列賽。","Whether the series is private.",{ ex: false })
				],
				response: [R("data","int","系列賽 id。","The series id.",null)],
				errors: [ETOKEN,ERR("404","ERROR_series_not_found","找不到系列賽。","Series not found."),EREQ,EPERM]
			},
			{
				id: "deleteseries",method: "DELETE",path: "/deleteseries/{seriesid}",title: { z: "刪除系列賽",e: "Delete series" },
				desc: { z: "軟刪除系列賽（不影響所屬場次本身）。",e: "Soft-delete a series (does not affect the sessions it contains)." },
				auth: AUTHTOKEN,params: [pathparam("seriesid","系列賽 id。","Series id.",5)],
				response: [R("data","int","系列賽 id。","The series id.",null)],
				errors: [ETOKEN,ERR("404","ERROR_series_not_found","找不到系列賽。","Series not found."),EPERM]
			},
			{
				id: "editseriessessions",method: "PUT",path: "/editseriessessions/{seriesid}",title: { z: "設定系列賽場次",e: "Set series sessions" },
				desc: { z: "把系列賽成員完整取代為指定的場次 id 陣列（僅限本人擁有的場次；不在清單內的既有成員會被移除）。",e: "Replace the series' session membership with the given array of session ids (only sessions owned by the caller; existing members not in the list are removed)." },
				auth: AUTHTOKEN,
				params: [pathparam("seriesid","系列賽 id。","Series id.",5),P("sessionids","int[]",false,"要設定的場次 id 陣列。","Array of session ids to set.",{ ex: [101,102,103] })],
				response: [
					R("data.sessions","object[]","更新後的所屬場次。","Updated session list.",relationsessionfields().concat([SUB("profit","int","該場盈虧。","This session's profit."),SUB("cost","int","該場成本。","This session's cost.")])),
					R("data.aggregate","object","更新後的彙總成績。","Updated aggregate results.",[
						SUB("sessioncount","int","場次數。","Number of sessions."),
						SUB("totalprofit","int","總盈虧。","Total profit."),
						SUB("totalcost","int","總成本。","Total cost."),
						SUB("totalwinprice","int","總獎金。","Total prize.")
					])
				],
				errors: [ETOKEN,ERR("404","ERROR_series_not_found","找不到系列賽。","Series not found."),EPERM]
			},
			{
				id: "getseriesleaderboard",method: "GET",path: "/getseriesleaderboard/{seriesid}",title: { z: "系列賽排行榜",e: "Series leaderboard" },
				desc: { z: "彙總系列賽底下各「主辦」場次的報名玩家成績，依系列賽的計分方式排序。",e: "Aggregate registered-player results across the series' hosted sessions, sorted by the series' scoring type." },
				auth: AUTHTOKEN,params: [pathparam("seriesid","系列賽 id。","Series id.",5),queryparam("page","int","頁碼，預設 1。","Page number, default 1."),queryparam("limit","int","每頁筆數，預設 20。","Page size, default 20.")],
				response: [
					R("data.scoringtype","string","計分方式：profit / place / points。","Scoring type: profit / place / points.",null),
					R("data.leaderboard","object[]","排行榜陣列。","Leaderboard array.",[
						SUB("userid","int","玩家使用者 id。","Player user id."),
						SUB("playername","string","玩家名稱。","Player name."),
						SUB("playerplayerid","string","玩家代碼。","Player code."),
						SUB("entries","int","參賽場次數。","Number of entries."),
						SUB("totalprize","int","總獎金。","Total prize."),
						SUB("totalcost","int","總成本。","Total cost."),
						SUB("totalprofit","int","總盈虧。","Total profit."),
						SUB("cashes","int","進錢圈次數。","Number of cashes."),
						SUB("points","int","積分（scoringtype=points 時使用）。","Points (used when scoringtype=points)."),
						SUB("bestplace","int","最佳名次（可為 null）。","Best placement (nullable)."),
						SUB("rank","int","排名。","Rank.")
					],"limit"),
					R("data.pagination","object","分頁資訊。","Pagination info.",paginationfields())
				],
				errors: [ETOKEN,ERR("404","ERROR_series_not_found","找不到系列賽。","Series not found."),EPERM]
			}
		]
	},
	{
		key: "table",
		title: { z: "牌桌",e: "Tables" },
		desc: { z: "場次內牌桌與在桌玩家的管理。",e: "Manage tables and seated players within a session." },
		endpoints: [
			{
				id: "gettablelist",method: "GET",path: "/gettablelist/{sessionid}",title: { z: "牌桌列表",e: "Table list" },
				desc: { z: "取得某場次下所有牌桌。",e: "Get all tables under a session." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object[]","牌桌陣列。","Array of tables.",[
					SUB("id","int","牌桌 id。","Table id."),
					SUB("sessionid","int","場次 id。","Session id."),
					SUB("no","int","桌號。","Table number."),
					SUB("name","string","桌名。","Table name."),
					SUB("token","string","牌桌分享 token。","Table share token."),
					SUB("firstdealerplace","int","首莊座位。","First-dealer seat."),
					SUB("selfseating","int","自家座位。","Own seat."),
					SUB("lockedseatlist","int[]","鎖定座位號。","Locked seat numbers.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "gettable",method: "GET",path: "/gettable/{tableid}",title: { z: "取得牌桌",e: "Get table" },
				desc: { z: "取得單一牌桌詳情，含座位、在桌玩家、可用玩家、最新手牌與盲注結構。",e: "Get a single table with seating, current players, available players, latest hand and blind structure." },
				auth: AUTHTOKEN,params: [pathparam("tableid","牌桌 id。","Table id.",55)],
				response: [R("data","object","牌桌物件。","The table object.",[
					SUB("lockedseatlist","int[]","鎖定座位號。","Locked seat numbers."),
                    R("seating","object[]","依座位整理的歷史，不含私人註記。","History grouped by seat, without private notes.",[
                        SUB("seat","int","座位號。","Seat number."),
                        R("history","object[]","就座歷史。","Seating history.",[
                            SUB("userid","int|null","關聯帳號ID。","Linked account ID."),
                            SUB("sessionplayerid","int|null","報名ID。","Registration ID."),
                            SUB("player","string","玩家名稱。","Player name."),
                            SUB("type","string","buyin／rebuy／leave。","buyin / rebuy / leave.")
                        ])
                    ]),
                    R("currentplayers","object[]","目前座位與玩家，不包含私人註記。","Current seats and players, without private notes.",[
                        SUB("seatno","int","座位號。","Seat number."),
                        R("player","object|null","空座為null。","Null for an empty seat.",[
                            SUB("userid","int|null","關聯帳號ID，未關聯為null。","Linked account ID, or null when unlinked."),
                            SUB("sessionplayerid","int|null","報名ID。","Registration ID."),
                            SUB("name","string","玩家名稱。","Player name."),
                            SUB("chip","number","籌碼量。","Chip amount.")
                        ])
                    ]),
					R("hand","object","最新手牌。","Latest hand.",handfields()),
					R("blindstructures","object[]","盲注結構。","Blind structures.",[SUB("level","int","級別。","Level."),SUB("smallblind","int","小盲。","Small blind."),SUB("bigblind","int","大盲。","Big blind."),SUB("ante","int","前注。","Ante."),SUB("duration","int","時長（分）。","Duration (minutes).")]),
					R("chips","object[]","籌碼設定。","Chip settings.",chipfields())
				])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),EPERM]
			},
			{
				id: "newtable",method: "POST",path: "/newtable/{sessionid}",title: { z: "新增牌桌",e: "Create table" },
				desc: { z: "在場次下新增一或多張牌桌（可指定編號或範圍）。",e: "Create one or more tables in a session (by number or range)." },
				auth: AUTHOWNER,
				params: [
					pathparam("sessionid","場次 id。","Session id.",101),
					P("no","int",false,"指定單一桌號。","Specific single table number.",{ ex: 1 }),
					P("rangestart","int",false,"批次建立的起始桌號。","Start table number for batch creation.",{ ex: 1 }),
					P("rangeend","int",false,"批次建立的結束桌號。","End table number for batch creation.",{ ex: 5 })
				],
				response: [R("data.count","int","建立的牌桌數量。","Number of tables created.",null)],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EREQ,EPERM]
			},
			{
				id: "edittable",method: "PUT",path: "/edittable/{tableid}",title: { z: "編輯牌桌",e: "Edit table" },
				desc: { z: "更新牌桌編號。",e: "Update the table number." },
				auth: AUTHOWNER,params: [pathparam("tableid","牌桌 id。","Table id.",55),P("no","int",true,"桌號。","Table number.",{ ex: 2 })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),EREQ,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "edittablesetting",method: "PUT",path: "/edittablesetting/{tableid}",title: { z: "牌桌設定",e: "Table setting" },
				desc: { z: "設定牌桌座位數、首莊位置、自家座位與鎖定座位。新增鎖定時，座位必須為空位。",e: "Set the table's seat count, first-dealer position, own seat and locked seats. A newly locked seat must be empty." },
				auth: AUTHOWNER,
				params: [pathparam("tableid","牌桌 id。","Table id.",55),P("maxseat","string",true,"2–10。","2–10.",{ ex: "9" }),P("firstdealerplace","string",true,"首莊座位（1–10）。","First-dealer seat (1–10).",{ ex: "1" }),P("selfseating","string",true,"自家座位（1–10）。","Own seat (1–10).",{ ex: "5" }),P("lockedseatlist","int[]",false,"鎖定座位號陣列；未帶時保留既有設定。","Locked seat numbers; omitted keeps the current setting.",{ ex: [9] })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("409","ERROR_seat_occupied_lock","欲鎖定的座位已有玩家。","A seat being locked is occupied."),EREQ,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "savetableplayers",method: "PUT",path: "/savetableplayers/{tableid}",title: { z: "儲存在桌玩家",e: "Save table players" },
				desc: { z: "整桌覆寫座位上的玩家與籌碼。",e: "Overwrite the whole table's seated players and chips." },
				auth: AUTHOWNER,
				params: [pathparam("tableid","牌桌 id。","Table id.",55),P("players","object[]",true,"在桌玩家陣列。","Array of seated players.",{ fields: [
					SUB("seatno","int","座位號。","Seat number."),
					SUB("sessionplayerid","int","報名玩家 id（可選）。","Registered player id (optional)."),
					SUB("name","string","玩家名稱（可選）。","Player name (optional)."),
					SUB("chip","int","籌碼量（可選）。","Chip amount (optional)."),
					SUB("unknownchip","bool","籌碼未知（可選）。","Chip unknown (optional).")
				],ex: [{ seatno: 1,sessionplayerid: 88,chip: 30000 }] })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_registration_not_found","找不到報名玩家。","Registered player not found."),ERR("409","ERROR_seat_locked","指定座位已鎖定。","The requested seat is locked."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "eliminatetableplayer",method: "POST",path: "/eliminatetableplayer/{tableid}",title: { z: "淘汰在桌玩家",e: "Eliminate table player" },
				desc: { z: "將指定座位／玩家標記為淘汰。",e: "Mark a given seat / player as eliminated." },
				auth: AUTHFLOOR,
				params: [pathparam("tableid","牌桌 id。","Table id.",55),P("sessionplayerid","int",false,"玩家報名 id。","Registered player id.",{ ex: 88 }),P("seatno","int",false,"座位號。","Seat number.",{ ex: 1 })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("404","ERROR_registration_not_found","找不到報名玩家，或玩家不在這張桌。","Registered player not found, or not seated at this table."),EROLE,EPERM]
			},
			{
				id: "movetableplayer",method: "POST",path: "/movetableplayer/{tableid}",title: { z: "移動玩家",e: "Move player" },
				desc: { z: "將玩家移動到同場次的另一張牌桌。帶 targetseatno 就坐到指定座位；沒帶或為 0 時坐到目標桌第一個空位。已坐人、鎖定的座位與已關閉的牌桌都不能移入。連結帳號的場次以 sessionplayerid 指定玩家，其他場次以 seatno 指定。",e: "Move a player to another table in the same session. With targetseatno the player takes that seat; without it (or 0) the first free seat at the target table is used. Occupied or locked seats and closed tables are refused. Account-linked sessions identify the player by sessionplayerid, others by seatno." },
				auth: AUTHFLOOR,
				params: [
					pathparam("tableid","來源牌桌 id。","Source table id.",55),
					P("targettableid","int | \"auto\"",true,"目標牌桌 id。帶 <code>\"auto\"</code> 時，從其他開放牌桌的所有空位隨機抽一個並直接移動，不考慮各桌人數；此時忽略 targetseatno。","Target table id. <code>\"auto\"</code> picks one free seat at random across all other open tables and moves immediately, without balancing headcount; targetseatno is then ignored.",{ ex: 56 }),
					P("targetseatno","int",false,"目標座位號。","Target seat number.",{ ex: 6 }),
					P("sessionplayerid","int",false,"以報名玩家 id 指定要移動的玩家。","Identify the player to move by registration id.",{ ex: 88 }),
					P("seatno","int",false,"以座位號指定要移動的玩家。","Identify the player to move by seat number.",{ ex: 1 })
				],
				response: [R("data.targettableid","int","實際移到的牌桌 id。","The table the player moved to.",null),R("data.targetseatno","int","實際坐下的座位號。","The seat the player took.",null)],errors: [ETOKEN,ERR("400","ERROR_request_data_type_error","目標座位已有人、超出座位數、沒有空位，或來源與目標是同一張桌。","The target seat is taken or out of range, there is no free seat, or source and target are the same table."),ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("409","ERROR_seat_locked","目標座位已鎖定。","The target seat is locked."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("404","ERROR_registration_not_found","找不到報名玩家，或玩家不在這張桌。","Registered player not found, or not seated at this table."),ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed."),EROLE,EPERM]
			},
			{
				id: "mergetableplayers",method: "POST",path: "/mergetableplayers/{tableid}",title: { z: "併桌",e: "Merge tables" },
				desc: { z: "將整桌玩家併入目標牌桌；鎖定座位不計入可用空位。",e: "Merge a whole table into a target table; locked seats do not count as available capacity." },
				auth: AUTHFLOOR,
				params: [pathparam("tableid","來源牌桌 id。","Source table id.",55),P("targettableid","int | \"auto\"",true,"目標牌桌 id。帶 <code>\"auto\"</code> 時，把玩家平均分到其他開放牌桌，座位隨機。","Target table id. <code>\"auto\"</code> spreads the players across the other open tables at random seats.",{ ex: 56 })],
				response: [
					R("data.sourcetableno / sourcetablename","mixed","來源牌桌的桌號與桌名。","Source table number and name.",null),
					R("data.targettableno / targettablename","mixed","目標牌桌的桌號與桌名；auto 時為 null。","Target table number and name; null for auto.",null),
					R("data.moves","object[]","每位玩家的去向。","Where each player went.",[
						SUB("playername","string","玩家名稱。","Player name."),
						SUB("playerid","string","玩家代碼。","Player code."),
						SUB("fromseatno","int","原座位號。","Original seat."),
						SUB("totableno","int","新桌號。","New table number."),
						SUB("totablename","string","新桌名。","New table name."),
						SUB("toseatno","int","新座位號。","New seat.")
					])
				],errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed."),ERR("409","ERROR_table_seat_not_enough","其他開放牌桌的空位不夠，一個人都不會移動。","Not enough free seats at other open tables; nobody is moved."),EROLE,EPERM]
			},
			{
				id: "closetable",method: "POST",path: "/closetable/{tableid}",title: { z: "關閉／重新開放牌桌",e: "Close or reopen a table" },
				desc: { z: "切換牌桌的開放狀態。裁判以上。關閉不刪任何資料；桌上還有玩家時帶 moveplayered，會先隨機移到同場次其他桌，空位不夠就不關閉。重新開放就是把關閉時間清掉。同一個端點負責兩個方向，由 closed 決定。",e: "Toggle whether a table accepts new players. Floor or higher. Closing never deletes data; with moveplayered, seated players first move to random seats at other tables, and nothing closes if seats run out. Reopening simply clears the closed timestamp. One endpoint handles both directions, selected by closed." },
				auth: AUTHFLOOR,
				params: [pathparam("tableid","牌桌 id。","Table id.",55),P("closed","bool",true,"true 關閉、false 重新開放。","true closes the table, false reopens it.",{ ex: true }),P("moveplayered","bool",false,"關閉前先把玩家移到其他桌。","Move players to other tables before closing.",{ ex: true })],
				response: [R("data.closed","bool","切換後的狀態，與送出的 closed 相同。","The resulting state, same as the closed value sent.",null),R("data.movecount","int","移走的玩家數。","Number of players moved.",null)],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("409","ERROR_table_seat_not_enough","其他開放牌桌的空位不夠，一個人都不會移動。","Not enough free seats at other open tables; nobody is moved."),ERR("409","ERROR_club_table_disabled","重新開放時，來源的協會牌桌已停用。","The linked club table is disabled when reopening."),ERR("409","ERROR_club_table_used","重新開放時，同一張協會牌桌正在其他場次使用。","The linked club table is in use by another session when reopening."),EROLE,EPERM]
			},
			{
				id: "deletetable",method: "DELETE",path: "/deletetable/{tableid}",title: { z: "刪除牌桌",e: "Delete table" },
				desc: { z: "只軟刪指定的那張牌桌，不會連動刪除場次其他牌桌或手牌資料。",e: "Soft-deletes only the specified table; other tables and hand data in the session are untouched." },
				auth: AUTHOWNER,params: [pathparam("tableid","牌桌 id。","Table id.",55)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "getsessiontableboard",method: "GET",path: "/getsessiontableboard/{sessionid}",title: { z: "多牌桌總覽看板",e: "Multi-table overview board" },
				desc: { z: "一次回傳該場次所有牌桌的人數、可用空位、鎖定座位與在桌玩家，供多桌總覽看板使用。擁有者、管理員、工作人員或該場玩家皆可讀取。",e: "Return occupancy, available empty seats, locked seats and seated players for every table. Readable by the owner, admins, staff, or registered players." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [
					R("data.sessionid","int","場次 id。","Session id.",null),
					R("data.maxseat","int","每桌座位數。","Seats per table.",null),
					R("data.tablecount","int","牌桌數。","Number of tables.",null),
					R("data.totalplayers","int","在桌玩家總數。","Total seated players.",null),
					R("data.tables","object[]","牌桌陣列。","Array of tables.",[
						SUB("id","int","牌桌 id。","Table id."),
						SUB("no","int","桌號。","Table number."),
						SUB("name","string","桌名。","Table name."),
						SUB("token","string","牌桌 token。","Table token."),
						SUB("maxseat","int","座位數。","Seat count."),
						SUB("occupied","int","已入座人數。","Occupied seats."),
						SUB("empty","int","可用空位數（不含鎖定座位）。","Available empty seats, excluding locked seats."),
						SUB("lockedseatlist","int[]","鎖定座位號。","Locked seat numbers."),
						R("players","object[]","在桌玩家陣列。","Array of seated players.",[
							SUB("seatno","int","座位號。","Seat number."),
							SUB("sessionplayerid","int","報名 id。","Registration id."),
                            SUB("userid","int|null","已關聯的帳號ID，供登入者自行讀取私人註記；無關聯時為null。","Linked account ID for the caller's separate private-note request; null when unlinked."),
							SUB("name","string","玩家名稱。","Player name."),
							SUB("playerid","string","玩家代碼。","Player code."),
							SUB("chip","int","籌碼量。","Chip amount.")
						])
					])
				],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			}
		]
	},
	{
		key: "seating",
		title: { z: "買入／座位記錄",e: "Buy-in / Seating Records" },
		desc: { z: "現金桌的買入、重買、離桌等座位異動記錄。",e: "Cash-game seating changes: buy-in, rebuy, leave, etc." },
		endpoints: [
			{
				id: "newseating",method: "POST",path: "/newseating/{tableid}/{seatno}",title: { z: "新增座位記錄",e: "Create seating record" },
				desc: { z: "新增一筆買入／重買／離桌記錄。買入與重買不可使用鎖定座位；離桌仍可寫入原座位。",e: "Create a buy-in / rebuy / leave record. Buy-ins and rebuys cannot use locked seats; leave records may still reference the original seat." },
				auth: AUTHOWNER,
				params: [
					pathparam("tableid","牌桌 id。","Table id.",55),
					pathparam("seatno","座位號（1～maxseat）。","Seat number (1–maxseat).",5),
					P("type","string",true,"記錄類型：buyin / rebuy / leave。","Record type: buyin / rebuy / leave.",{ ex: "buyin" }),
					P("name","string",true,"玩家名稱。","Player name.",{ ex: "Alvin" }),
					P("time","string",true,"時間。","Time.",{ ex: "2026-07-01 20:30" }),
					P("buyin","int",false,"買入金額（整數）。","Buy-in amount (integer).",{ ex: 1000 }),
					P("chip","int",false,"籌碼量（整數）。","Chip amount (integer).",{ ex: 30000 })
				],
				response: [R("data","int","新建立的座位記錄 id。","The new seating record id.",null)],
				errors: [ETOKEN,ERR("404","ERROR_seating_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),ERR("400","ERROR_request_data_type_error","seatno 非整數或不在 1～maxseat 範圍。","seatno is not an integer or is outside 1–maxseat."),ERR("409","ERROR_seat_locked","座位已鎖定。","The seat is locked."),EREQ,ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed."),EPERM]
			},
			{
				id: "deleteseating",method: "DELETE",path: "/deleteseating/{seatingid}",title: { z: "刪除座位記錄",e: "Delete seating record" },
				desc: { z: "軟刪除座位記錄。僅場次擁有者或管理員可操作。",e: "Soft-delete a seating record. Only the session owner or an admin may call this." },
				auth: AUTHOWNER,params: [pathparam("seatingid","座位記錄 id。","Seating record id.",77)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_seating_not_found / ERROR_table_not_found / ERROR_session_not_found","找不到座位記錄、牌桌或場次。","Seating record, table or session not found."),EPERM]
			}
		]
	},
	{
		key: "registration",
		title: { z: "報名與玩家",e: "Registration & Players" },
		desc: { z: "玩家自行報名，以及主辦方的報名管理、入座與晉級。",e: "Player self-registration, plus organizer-side registration management, seating and advancement." },
		endpoints: [
			{
				id: "registersession",method: "POST",path: "/registersession/{sessionid}",title: { z: "玩家報名",e: "Player register" },
				desc: { z: "玩家自行報名一個開放報名的場次。",e: "A player registers themselves for an open session." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data.id","int","新建立的報名 id。","The new registration id.",null)],
				errors: [ETOKEN,ERR("400","ERROR_session_not_open_for_registration / ERROR_already_registered / ERROR_staff_cannot_register","未開放、已報名或工作人員不可報名等。","Not open, already registered, or staff cannot register."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_cannot_register_own_session","不能報名自己主辦的場次。","You cannot register for your own event."),ERR("400","ERROR_session_ended","場次已結束。","The event has already ended.")]
			},
			{
				id: "unregistersession",method: "POST",path: "/unregistersession/{sessionid}",title: { z: "取消報名",e: "Unregister" },
				desc: { z: "玩家取消自己的報名。",e: "A player cancels their own registration." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "getsessionregistrationlist",method: "GET",path: "/getsessionregistrationlist/{sessionid}",title: { z: "場次報名名單",e: "Session registration list" },
				desc: { z: "主辦方查看場次所有報名，含玩家資訊與財務。",e: "Organizer view of all registrations with player info and finances." },
				auth: AUTHFLOOR,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","名單與統計。","List and stats.",[
					R("stats","object","彙總統計。","Aggregated stats.",[SUB("registered","int","報名人數。","Registered count."),SUB("confirmed","int","報到人數。","Confirmed count."),SUB("advanced","int","晉級人數。","Advanced count."),SUB("total","int","總人數。","Total count."),SUB("totalbuyin","int","總買入。","Total buy-in."),SUB("totalprize","int","總獎金。","Total prize.")]),
					R("tables","object[]","牌桌列表。","Tables.",[SUB("id","int","牌桌 id。","Table id."),SUB("no","int","桌號。","Table number."),SUB("name","string","桌名。","Table name."),SUB("lockedseatlist","int[]","鎖定座位號。","Locked seat numbers.")]),
					R("advancetargets","object[]","可晉級目標。","Advance targets.",[SUB("id","int","場次 id。","Session id."),SUB("name","string","場次名稱。","Session name."),SUB("token","string","場次 token。","Session token.")]),
					R("registrations","object[]","報名陣列。","Registrations.",registrationfields().concat([SUB("playername","string","玩家名稱。","Player name.")]))
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "registersessionplayer",method: "POST",path: "/registersessionplayer/{sessionid}",title: { z: "代為報名／重新入場",e: "Register or re-enter a player" },
				desc: { z: "主辦方或場次工作人員手動將指定玩家加入場次（略過待確認）。玩家重新入場時，note 會更新為本次 buy-in 備註；未提供或空白時清除舊備註。",e: "The organizer or session staff manually adds a player to the session (skipping pending confirmation). On re-entry, note is replaced with the note for this buy-in; an omitted or blank value clears the previous note." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionid","場次 id。","Session id.",101),P("playerid","string",true,"玩家 playerid。","The player's playerid.",{ ex: "P-10293" }),P("note","string",false,"本次 buy-in 備註。重新入場時覆蓋前次備註；留空會清除。","Note for this buy-in. Re-entry replaces the previous note; blank clears it.",{ ex: "現金已收" })],
				response: [R("data.id","int","新建立的報名 id。","The new registration id.",null)],
				errors: [ETOKEN,ERR("400","ERROR_already_registered / ERROR_staff_cannot_register","已報名或不可報名。","Already registered, or cannot register."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_session_not_open_for_registration","場次未開放報名。","The event is not open for registration."),ERR("400","ERROR_cannot_register_own_session","不能報名自己主辦的場次。","You cannot register for your own event."),EPERM]
			},
			{
				id: "advancesessionplayer",method: "PUT",path: "/advancesessionplayer/{sessionplayerid}",title: { z: "晉級玩家",e: "Advance player" },
				desc: { z: "將玩家晉級到關聯的目標場次並帶入籌碼。",e: "Advance a player to a linked target session, carrying chips." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionplayerid","報名 id。","Registration id.",88),P("advancechip","int",false,"帶入的籌碼數。","Chips to carry over.",{ ex: 50000 })],
				response: [R("data","object","晉級結果。","Advance result.",[
					R("target","object","目標場次。","Target session.",relationsessionfields()),
					SUB("advancechip","int","帶入籌碼。","Carried chips."),
					SUB("advancecount","int","晉級人數。","Advance count."),
					SUB("bestchip","int","最高籌碼。","Best chip.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_registration_not_found / ERROR_session_relation_not_found","找不到報名或關聯場次。","Registration or linked session not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "confirmsessionplayer",method: "PUT",path: "/confirmsessionplayer/{sessionplayerid}",title: { z: "確認報到",e: "Confirm check-in" },
				desc: { z: "主辦方確認玩家報到。",e: "Organizer confirms a player's check-in." },
				auth: AUTHFLOOR,params: [pathparam("sessionplayerid","報名 id。","Registration id.",88)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "cancelsessionplayer",method: "PUT",path: "/cancelsessionplayer/{sessionplayerid}",title: { z: "取消報名（主辦）",e: "Cancel registration (organizer)" },
				desc: { z: "主辦方取消一筆報名（未到場），以軟刪除方式處理（保留 deletetime 記錄）。已入座或已淘汰的報名無法取消（回 403）。",e: "Organizer cancels a registration (no-show); handled as a soft delete (deletetime is recorded). Seated or eliminated registrations cannot be cancelled (403)." },
				auth: AUTHFLOOR,params: [pathparam("sessionplayerid","報名 id。","Registration id.",88)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "rebuysessionplayer",method: "PUT",path: "/rebuysessionplayer/{sessionplayerid}",title: { z: "重買",e: "Rebuy" },
				desc: { z: "主辦方為玩家登記一次 rebuy：重買次數 +1、配發新入場序號，費用由財務欄位自動累加。需場次已開啟 rebuy 功能，且玩家狀態須為 confirmed。",e: "Organizer records one rebuy for a player: rebuy count +1, a new entry serial number is assigned, and the fee is added to the finance total automatically. Requires the session to have rebuy enabled and the player's status to be confirmed." },
				auth: AUTHFLOOR,params: [pathparam("sessionplayerid","報名 id。","Registration id.",88)],
				response: [
					R("data.id","int","報名 id。","Registration id.",null),
					R("data.rebuy","bool","恆為 true。","Always true.",null)
				],
				errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("409","ERROR_already_registered","玩家狀態非 confirmed，無法重買。","The player's status is not confirmed, so a rebuy is not allowed."),ERR("409","WARNING_rebuycount_exceeded","已達場次設定的重買次數上限。","The session's rebuy count limit has been reached."),EPERM]
			},
			{
				id: "getcheckininfo",method: "GET",path: "/getcheckininfo/{sessionplayerid}",title: { z: "報到核對資訊",e: "Check-in verification info" },
				desc: { z: "報到核對頁用：查單筆報名的顯示資訊（場次／系列賽／協會名稱、名次、獎金等），供列印收據或報到掃碼核對。允許報名本人、場次擁有者／管理員或該場工作人員查看。",e: "For the check-in verification page: look up a single registration's display info (session/series/club name, placement, prize, etc.), for printing receipts or scan-based check-in verification. Viewable by the registrant themselves, the session owner/admin, or session staff." },
				auth: AUTHTOKEN,params: [pathparam("sessionplayerid","報名 id。","Registration id.",88)],
				response: [R("data","object","報到核對資訊。","Check-in verification info.",[
					SUB("playername","string","玩家名稱。","Player name."),
					SUB("playerplayerid","string","玩家代碼。","Player code."),
					SUB("sessionid","int","場次 id。","Session id."),
					SUB("sessionplayerid","int","報名 id。","Registration id."),
					SUB("sessionname","string","場次名稱。","Session name."),
					SUB("seriestitle","string","所屬系列賽名稱（無則為空字串）。","The owning series' name (empty string if none)."),
					SUB("clubname","string","協會名稱。","Association name."),
					SUB("starttime","string","場次開始時間。","Session start time."),
					SUB("serialno","string","入場序號。","Entry serial number."),
					SUB("status","string","報名狀態。","Registration status."),
					SUB("place","int","名次（可為 null）。","Placement (nullable)."),
					SUB("finalprize","int","最終獎金。","Final prize."),
					SUB("autoprize","int","系統試算獎金。","Auto-calculated prize."),
					SUB("canissue","bool","是否可核發（擁有者／管理員／工作人員檢視時為 true）。","Whether the viewer may issue it (true when viewed by the owner/admin/staff)."),
					SUB("tablename","string","桌號或桌 token。","Table number or table token."),
					SUB("seatno","int","座位號。","Seat number."),
					SUB("buyin","int","買入金額（含服務費）。","Buy-in amount (fee included)."),
					SUB("paymenttype","string","付款方式。","Payment type."),
					SUB("reentrycount","int","再入次數。","Re-entry count."),
					SUB("followedadvanceed","bool","是否沿晉級鏈改顯示較新的場次。掃到前一日的收據且該玩家已晉級時為 true。","True when the lookup followed the multi-day advance chain to a later session (e.g. scanning a Day 1 receipt after the player advanced)."),
					SUB("advancedfrom","string","原本掃到的那一場名稱（followedadvanceed 為 true 時有值）。","Name of the session the scanned receipt belongs to (set when followedadvanceed is true)."),
					SUB("advancedfromsessionid","int","原本掃到的那一場 id。","Session id the scanned receipt belongs to."),
					SUB("currentsessionname","string","目前實際顯示的場次名稱。","Name of the session actually shown."),
					SUB("currentsessionid","int","目前實際顯示的場次 id。","Session id actually shown.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "getcheckininfobyentry",method: "GET",path: "/getcheckininfobyentry/{sessionid}/{entryno}",title: { z: "以入場編號查報到核對資訊",e: "Check-in verification info by entry number" },
				desc: { z: "報到核對頁的手動輸入用：用場次 id 加上收據上印的入場編號（sessionplayer.serialno）查單筆報名，回傳結構與 /getcheckininfo 完全相同。入場編號只在單一場次內唯一，所以一定要帶場次 id。權限與 /getcheckininfo 相同。",e: "For manual input on the check-in verification page: look up a single registration by session id plus the entry number printed on the receipt (sessionplayer.serialno). The response is identical to /getcheckininfo. Entry numbers are unique only within a session, so the session id is required. Permissions match /getcheckininfo." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",99),pathparam("entryno","收據上的入場編號（sessionplayer.serialno）。","The entry number printed on the receipt (sessionplayer.serialno).",7)],
				response: [R("data","object","報到核對資訊，欄位同 /getcheckininfo。","Check-in verification info; same fields as /getcheckininfo.",null)],
				errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到該入場編號的報名。","No registration matches the entry number."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
                "id": "editsessionplayernote","method": "PUT","path": "/editsessionplayernote/{sessionplayerid}",
                "title": { "z": "編輯報名備註","e": "Edit registration note" },
                "desc": { "z": "僅更新該筆報名備註；空字串清除。","e": "Update only this registration's note; an empty string clears it." },
                "auth": AUTHFLOOR,
                "params": [
                    pathparam("sessionplayerid","報名 id。","Registration id.",88),
                    P("note","string",true,"備註，空字串清除。","Note; an empty string clears it.",{ "ex": "現場備註" })
                ],
                "response": [R("data","string","成功時為空字串。","Empty string on success.","")],
                "errors": [ETOKEN,EPERM,ERR("404","ERROR_registration_not_found / ERROR_session_not_found","找不到報名或場次。","Registration or session not found."),ERR("400","ERROR_request_data_type_error","備註必須為字串。","Note must be a string.")]
            },
			{
				id: "editsessionplayerfinance",method: "PUT",path: "/editsessionplayerfinance/{sessionplayerid}",title: { z: "編輯玩家財務",e: "Edit player finance" },
				desc: { z: "更新玩家的買入、重買、獎金與付款方式等財務資訊。",e: "Update a player's buy-in, rebuy, prize and payment information." },
				auth: AUTHFLOOR,
				params: [
					pathparam("sessionplayerid","報名 id。","Registration id.",88),
					P("buyin","int",false,"買入金額。","Buy-in amount.",{ ex: 1000 }),
					P("fee","int",false,"服務費。","Fee.",{ ex: 100 }),
					P("rebuycount","int",false,"重買次數。","Rebuy count.",{ ex: 1 }),
					P("reentrycount","int",false,"再入次數。","Re-entry count.",{ ex: 0 }),
					P("addoncount","int",false,"加買次數。","Add-on count.",{ ex: 0 }),
					P("prize","int",false,"獎金。","Prize.",{ ex: 5000 }),
					P("prizeoverride","int",false,"獎金覆寫值。","Prize override value.",{ ex: 0 }),
					P("ticketvalue","int",false,"票券價值。","Ticket value.",{ ex: 0 }),
					P("place","int",false,"名次。","Placement.",{ ex: 1 }),
					P("paymenttype","string",false,"付款方式。","Payment type.",{ ex: "cash" })
				],
				response: [R("data.warnings","string[]","如 WARNING_rebuycount_exceeded。","e.g. WARNING_rebuycount_exceeded.",null)],
				errors: [ETOKEN,ERR("404","ERROR_registration_not_found","找不到報名。","Registration not found."),EREQ,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "editsessionplayerseat",method: "PUT",path: "/editsessionplayerseat/{sessionplayerid}",title: { z: "指定座位",e: "Assign seat" },
				desc: { z: "指派或更新玩家的牌桌與座位；不可指定鎖定座位。",e: "Assign or update a player's table and seat; locked seats cannot be assigned." },
				auth: AUTHFLOOR,
				params: [
					pathparam("sessionplayerid","報名 id。","Registration id.",88),
					P("tableid","int",false,"牌桌 id。","Table id.",{ ex: 55 }),
					P("seatno","int",false,"座位號。","Seat number.",{ ex: 1 }),
					P("startchip","int",false,"起始籌碼。","Starting chips.",{ ex: 30000 }),
					P("paymenttype","string",false,"付款方式：cash / ticket。","Payment type: cash / ticket.",{ ex: "cash" }),
					P("prizeoverride","int",false,"獎金覆寫值；未帶時保留。","Prize override; kept when omitted.",{ ex: 0 }),
					P("ticketvalue","int",false,"票券價值；未帶時保留。","Ticket value; kept when omitted.",{ ex: 0 })
				],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_registration_not_found / ERROR_table_not_found","找不到報名或牌桌。","Registration or table not found."),ERR("400","ERROR_player_eliminated / ERROR_already_registered","玩家已淘汰或座位衝突。","Player eliminated, or seat conflict."),ERR("409","ERROR_seat_locked","座位已鎖定。","The seat is locked."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "randomizesessionplayerseats",method: "PUT",path: "/randomizesessionplayerseats/{sessionid}",title: { z: "隨機排座",e: "Randomize seats" },
				desc: { z: "為玩家隨機分配座位（單桌、平衡或指定）；所有模式都會排除鎖定座位。",e: "Randomly assign seats (single-table, balanced or selected); every mode excludes locked seats." },
				auth: AUTHFLOOR,
				params: [
					pathparam("sessionid","場次 id。","Session id.",101),
					P("tableid","int",false,"單桌模式的牌桌 id。","Table id for single-table mode.",{ ex: 55 }),
					P("tableids","int[]",false,"指定要排座的牌桌集合。","The set of tables to seat.",{ ex: [55,56] }),
					P("playerids","int[]",false,"指定要排座的玩家集合。","The set of players to seat.",{ ex: [88,89] }),
					P("mode","string",false,"排座模式：unseated / selected / balanced。","Seating mode: unseated / selected / balanced.",{ ex: "balanced" }),
					P("startchip","int",false,"起始籌碼。","Starting chips.",{ ex: 30000 })
				],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_session_not_found / ERROR_table_not_found","找不到場次或牌桌。","Session or table not found."),EREQ,ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed."),EPERM]
			},
			{
				id: "applysessionplayericm",method: "PUT",path: "/applysessionplayericm/{sessionid}",title: { z: "套用 ICM 分配獎金",e: "Apply ICM payouts" },
				desc: { z: "依在場玩家的目前籌碼與獎金設定計算 ICM，並寫入每位玩家的獎金覆寫值。18 人以內為精確計算，超過為近似值。",e: "Compute ICM from the remaining players' chips and the prize setup, then write each player's prize override. Exact up to 18 players, approximate above that." },
				auth: AUTHFLOOR,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data.count","int","更新的玩家數。","Number of players updated.",null)],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_icm_no_player","沒有在場玩家。","No active players."),ERR("400","ERROR_icm_chip_missing","有在場玩家缺少籌碼數。","An active player has no chip count."),ERR("400","ERROR_icm_no_prize","沒有可分配的獎金。","No prize to allocate."),EPERM]
			}
		]
	},
	{
		key: "staff",
		title: { z: "工作人員",e: "Staff" },
		desc: { z: "發牌員／裁判／助理等工作人員的邀請與管理。",e: "Invite and manage staff such as dealers / floor / assistants." },
		endpoints: [
			{
				id: "getstafflist",method: "GET",path: "/getstafflist",title: { z: "工作人員列表",e: "Staff list" },
				desc: { z: "主辦方列出所有工作人員，依角色分組。",e: "Organizer lists all staff, grouped by role." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object","依角色分組。","Grouped by role.",[
					R("dealer","object[]","發牌員列表。","Dealer list.",stafffields()),
					R("floor","object[]","裁判列表。","Floor list.",stafffields()),
					R("assistant","object[]","助理列表。","Assistant list.",stafffields())
				])],
				errors: [ETOKEN,ERR("404","ERROR_user_not_found","找不到使用者。","User not found.")]
			},
			{
				id: "newstaff",method: "POST",path: "/newstaff",title: { z: "邀請工作人員",e: "Invite staff" },
				desc: { z: "主辦方邀請工作人員（寄送驗證信）。",e: "Organizer invites a staff member (sends a verification email)." },
				auth: AUTHTOKEN,
				params: [P("playerid","string",true,"受邀者 playerid。","Invitee's playerid.",{ ex: "P-10293" }),P("role","string",true,"dealer / floor / assistant。","dealer / floor / assistant.",{ ex: "dealer" })],
				response: [R("data","object","受邀者資訊。","Invitee info.",[
					SUB("staffname","string","姓名。","Name."),
					SUB("staffplayerid","string","玩家代碼。","Player code.")
				])],
				errors: [ETOKEN,ERR("400","ERROR_staff_self_invite / ERROR_staff_role_mismatch / ERROR_staff_already_invited","不可邀請自己、角色不符或已邀請。","Cannot invite self, role mismatch, or already invited."),EREQ]
			},
			{
				id: "deletestaff",method: "DELETE",path: "/deletestaff/{staffid}",title: { z: "移除工作人員",e: "Remove staff" },
				desc: { z: "主辦方移除工作人員。",e: "Organizer removes a staff member." },
				auth: AUTHTOKEN,params: [pathparam("staffid","工作人員關聯 id。","Staff relation id.",6)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_staff_not_found","找不到工作人員。","Staff not found."),EPERM]
			},
			{
				id: "verifystaff",method: "GET",path: "/verifystaff/{verifytoken}",title: { z: "確認受邀",e: "Confirm invitation" },
				desc: { z: "工作人員透過信件中的連結確認邀請。",e: "Staff confirms the invitation via the link in the email." },
				auth: AUTHPATHTOKEN,params: [pathparam("verifytoken","驗證 token。","Verification token.","a1b2c3")],
				response: [R("data","string","already_active / user_staff_verified / session_staff_verified。","already_active / user_staff_verified / session_staff_verified.",null)],
				errors: [ERR("400","ERROR_verifytoken_invalid","驗證 token 無效。","Verification token invalid.")]
			},
			{
				id: "getsessionstafflist",method: "GET",path: "/getsessionstafflist/{sessionid}",title: { z: "場次工作人員",e: "Session staff" },
				desc: { z: "列出某場次的工作人員，依角色分組。",e: "List a session's staff, grouped by role." },
				auth: AUTHOWNER,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","依角色分組。","Grouped by role.",[
					R("dealer","object[]","發牌員列表。","Dealer list.",stafffields()),
					R("floor","object[]","裁判列表。","Floor list.",stafffields()),
					R("assistant","object[]","助理列表。","Assistant list.",stafffields())
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "newsessionstaff",method: "POST",path: "/newstaff/{sessionid}",title: { z: "指派場次工作人員",e: "Assign session staff" },
				desc: { z: "主辦方為特定場次指派工作人員。",e: "Organizer assigns staff to a specific session." },
				auth: AUTHOWNER,
				params: [pathparam("sessionid","場次 id。","Session id.",101),P("playerid","string",true,"受邀者 playerid。","Invitee's playerid.",{ ex: "P-10293" }),P("role","string",true,"dealer / floor / assistant。","dealer / floor / assistant.",{ ex: "dealer" })],
				response: [R("data","object","受邀者資訊。","Invitee info.",[SUB("staffname","string","員工名稱。","Staff name."),SUB("staffplayerid","string","員工玩家代碼。","Staff player code.")])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_staff_already_invited","已邀請。","Already invited."),EREQ,ERR("400","ERROR_staff_self_invite","不能邀請自己。","You cannot invite yourself."),ERR("400","ERROR_staff_role_mismatch","帳號類型與要指派的角色不符。","The account type does not match the role."),EPERM]
			},
			{
				id: "deletesessionstaff",method: "DELETE",path: "/deletesessionstaff/{sessionstaffid}",title: { z: "移除場次工作人員",e: "Remove session staff" },
				desc: { z: "從場次移除工作人員。",e: "Remove staff from a session." },
				auth: AUTHOWNER,params: [pathparam("sessionstaffid","場次工作人員 id。","Session-staff id.",6)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_staff_not_found / ERROR_session_not_found","找不到工作人員或場次。","Staff or session not found."),EPERM]
			},
			{
				id: "startstaffshift",method: "POST",path: "/startstaffshift",title: { z: "上班卡",e: "Start shift" },
				desc: { z: "開始一個班。**班是個人層級的，不綁場次** —— 場次歸屬等上桌時才帶入。開班的同時會開第一段工作；如果這個人當下已經被指派在某張桌上（先排班後打卡），第一段就直接帶那一場。省略 staffuserid 代表替自己打卡，必須帶目前位置，由後端判斷是否在協會的打卡範圍內；主辦與同僱主的助理可以代打，不需要位置，來源會標成 owner / assistant。",e: "Start a shift. A shift belongs to a person, not a session — session attribution is applied when they are assigned to a table. Starting a shift also opens the first work segment; if the person is already assigned to a table, that segment carries the session. Omit staffuserid to clock yourself in, which requires your location inside a club punch area; the employer and same-employer assistants may clock others in, and the source is recorded as owner / assistant." },
				auth: AUTHTOKEN,
				params: [P("staffuserid","int",false,"目標員工 user id。省略代表自己。","Target staff user id. Omit for yourself.",{ ex: 42 }),P("latitude","float",false,"本人打卡必填：目前緯度。","Required when clocking yourself: latitude.",{ ex: 25.05 }),P("longitude","float",false,"本人打卡必填：目前經度。","Required when clocking yourself: longitude.",{ ex: 121.52 }),P("clubid","int",false,"範圍重疊時指定協會。","Club to use when areas overlap.",{ ex: 3 }),P("ps","string",false,"代打原因。","Reason when clocking someone else in.",{ ex: "手機無法定位" })],
				response: [R("data","object","開班結果。","Shift result.",[
					SUB("shiftid","int","班 id。","Shift id."),
					SUB("staffuserid","int","員工 user id。","Staff user id."),
					SUB("sessionid","int","第一段的場次歸屬，可能是 null（還沒上桌）。","Session of the first segment; may be null."),
					SUB("startsource","string","誰按的：self / owner / assistant / admin。","Who pressed it: self / owner / assistant / admin.")
				])],
				errors: [ETOKEN,ERR("409","ERROR_staff_already_clockedin","已經有一個班沒下班。","There is already an open shift."),ERR("400","ERROR_location_required","本人打卡沒有帶位置。","No location sent."),ERR("403","ERROR_punch_out_of_range","不在打卡範圍內。","Outside the punch area."),ERR("409","ERROR_punch_range_unset","協會還沒設定範圍。","No punch area set."),ERR("409","ERROR_punch_club_required","範圍重疊，要指定 clubid。","Areas overlap; send clubid."),ERR("403","ERROR_staff_unemployed","沒有受僱於這個協會的主辦者。","Not hired by this club's organizer."),EPERM]
			},
			{
				id: "breakstaffshift",method: "POST",path: "/breakstaffshift",title: { z: "休息卡",e: "Start break" },
				desc: { z: "開始休息。關掉目前那一段工作，**班還開著** —— 「休息中」的定義就是「班開著但沒有未結束的段」，不另外開 status 欄。休息時間不算工時。**還在牌桌上時不能休息**，要先由助理換下。",e: "Go on break. Closes the current work segment while the shift stays open — being on break is defined as having an open shift with no open segment, rather than a separate status column. Break time is not counted as work. A person still at a table cannot go on break until an assistant swaps them out." },
				auth: AUTHTOKEN,params: [P("staffuserid","int",false,"目標員工 user id。","Target staff user id.",{ ex: 42 })],
				response: [R("data","object","休息結果。","Break result.",[SUB("staffuserid","int","員工 user id。","Staff user id."),SUB("worklogid","int","被關掉的工作段 id。","Closed segment id."),SUB("endsource","string","誰按的。","Who pressed it.")])],
				errors: [ETOKEN,ERR("400","ERROR_staff_not_clockedin","還沒上班。","Not clocked in."),ERR("400","ERROR_staff_already_onbreak","已經在休息中。","Already on break."),ERR("409","ERROR_staff_on_table","還在牌桌上，要先由助理換下。","Still at a table; an assistant must swap them out first."),EPERM]
			},
			{
				id: "resumestaffshift",method: "POST",path: "/resumestaffshift",title: { z: "結束休息",e: "Resume from break" },
				desc: { z: "休息結束，開新的一段。場次歸屬取當下的上桌指派 —— 休息期間沒被移走的話就接回原本那一場。",e: "End the break and open a new segment. Session attribution comes from the current table assignment, so an unchanged assignment resumes the same session." },
				auth: AUTHTOKEN,params: [P("staffuserid","int",false,"目標員工 user id。","Target staff user id.",{ ex: 42 })],
				response: [R("data","object","回來結果。","Resume result.",[SUB("shiftid","int","班 id。","Shift id."),SUB("staffuserid","int","員工 user id。","Staff user id."),SUB("sessionid","int","新段的場次歸屬，可能是 null。","Session of the new segment; may be null."),SUB("startsource","string","誰按的。","Who pressed it.")])],
				errors: [ETOKEN,ERR("400","ERROR_staff_not_clockedin","還沒上班。","Not clocked in."),ERR("400","ERROR_staff_not_onbreak","現在不是休息中。","Not currently on break."),EPERM]
			},
			{
				id: "endstaffshift",method: "POST",path: "/endstaffshift",title: { z: "下班卡",e: "End shift" },
				desc: { z: "結束一個班。本人打下班卡必須在上班協會的打卡範圍內，而且已經被換下牌桌；離開後由助理補打。關段 + 關班 + 離桌包在同一個交易裡。帶 endtime 就是**補下班卡**（忘了打時用），**指定時間需要不是本人的權限**：本人只能用當下時間，不能挑。系統允許跨日、也不自動收班，所以這條補救路徑是必要的。",e: "End a shift. Clocking yourself out requires being inside the club punch area and off the table; after leaving, an assistant does it. The segment, shift and table assignment close in one transaction. Passing endtime backfills a forgotten clock-out; specifying a time requires operating on someone else, since a person may only clock themselves out at the current time. Shifts may span days and are never auto-closed, so this path matters." },
				auth: AUTHTOKEN,
				params: [P("staffuserid","int",false,"目標員工 user id。","Target staff user id.",{ ex: 42 }),P("latitude","float",false,"本人打卡必填：目前緯度。","Required when clocking yourself: latitude.",{ ex: 25.05 }),P("longitude","float",false,"本人打卡必填：目前經度。","Required when clocking yourself: longitude.",{ ex: 121.52 }),P("clubid","int",false,"範圍重疊時指定協會。","Club to use when areas overlap.",{ ex: 3 }),P("endtime","string",false,"YYYY-MM-DD HH:MM:SS，補登用；必須晚於上班時間且不能是未來。","YYYY-MM-DD HH:MM:SS for backfilling; must be after the shift start and not in the future.",{ ex: "2026-08-06 23:00:00" })],
				response: [R("data","object","下班結果。","End result.",[SUB("shiftid","int","班 id。","Shift id."),SUB("staffuserid","int","員工 user id。","Staff user id."),SUB("endsource","string","誰按的。","Who pressed it."),SUB("backfilled","boolean","是不是補登的。","Whether this was a backfill.")])],
				errors: [ETOKEN,ERR("400","ERROR_staff_not_clockedin","還沒上班。","Not clocked in."),ERR("400","ERROR_worklog_time_invalid","補登時間早於上班時間或落在未來。","Backfill time is before the shift start or in the future."),ERR("400","ERROR_location_required","本人打卡沒有帶位置。","No location sent."),ERR("403","ERROR_punch_out_of_range","不在打卡範圍內。","Outside the punch area."),ERR("409","ERROR_punch_range_unset","協會還沒設定範圍。","No punch area set."),ERR("409","ERROR_punch_club_required","範圍重疊，要指定 clubid。","Areas overlap; send clubid."),ERR("409","ERROR_staff_on_table","還在牌桌上，要先由助理換下。","Still at a table; an assistant must swap them out first."),EPERM]
			},
			{
				id: "getstaffshiftstatus",method: "GET",path: "/getstaffshiftstatus",title: { z: "目前打卡狀態",e: "Current shift status" },
				desc: { z: "回傳「未上班 / 工作中 / 休息中」三種狀態之一，以及本班的分段明細與累計。前端三顆按鈕（上班、休息或回來、下班）要顯示哪一顆全靠這一支。",e: "Returns one of three states — off, working, onbreak — along with this shift's segments and running total. The client uses it to decide which of the three buttons (start, break/resume, end) to show." },
				auth: AUTHTOKEN,params: [P("staffuserid","int",false,"查誰的狀態。省略代表自己。","Whose status to read. Omit for yourself.",{ ex: 42 })],
				response: [R("data","object","目前狀態。","Current status.",[
					SUB("state","string","off / working / onbreak。","off / working / onbreak."),
					SUB("shiftid","int","班 id，未上班時為 null。","Shift id; null when off."),
					SUB("shiftminute","int","本班累計工作分鐘（不含休息）。","Worked minutes this shift, excluding breaks."),
					SUB("segmentlist","object[]","本班的分段明細。","Segments of this shift."),
					SUB("table","object","目前值班的牌桌，沒有就是 null。","Current table, or null."),
					SUB("selfed","boolean","查的是不是自己。","Whether the target is the caller.")
				])],
				errors: [ETOKEN,EPERM]
			},
			{
				id: "getstaffworkstatus",method: "GET",path: "/getstaffworkstatus/{sessionid}",title: { z: "場次員工現場狀態",e: "Session staff live status" },
				desc: { z: "回傳該場次每位有效員工的打卡狀態、目前在哪一張桌、以及累計時數與金額。員工來源是 sessionstaff 與 userstaff 的聯集，同一人以 sessionstaff 優先。計費以 30 分鐘為單位無條件進位。發牌員只會看到自己；時薪與金額只回給主辦者和本人。",e: "Dealers see only themselves; rate and amount are returned only to the organizer and the person concerned. Returns each active staff member's clock status, current table, accumulated minutes and amount for the session. Staff are the union of sessionstaff and userstaff, with sessionstaff taking precedence. Billing rounds up to 30-minute units." },
				auth: AUTHOWNERSTAFF,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","現場狀態。","Live status.",[
					SUB("stafflist","object[]","每位員工一列，含 staffname / role / workinged / ontableed / totalminute / billingminute / amount / selfstarted。","One row per staff member: staffname / role / workinged / ontableed / totalminute / billingminute / amount / selfstarted."),
					SUB("tablemap","object","以 tableid 為鍵的在桌員工索引，前端直接對進桌卡。","Table-id keyed index of on-duty staff, for direct lookup by table card."),
					SUB("canmanage","boolean","呼叫者能不能替別人操作。","Whether the caller may operate on others.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "assignstafftable",method: "POST",path: "/assignstafftable/{tableid}",title: { z: "員工上桌",e: "Assign staff to table" },
				desc: { z: "把員工指派到某一張牌桌值班，**只有助理以上可以操作**，對方必須已上班且不在休息中。原本在別桌的會在同一個交易裡先下桌再上新桌（換桌）。一個人同時只能在一張桌，由資料庫唯一索引擋死；但**一桌同角色可以並存**（交接時新舊發牌員短暫重疊），偵測到重疊時不擋，改在回應帶 warningcode 由前端確認。角色一律取自聘用關係，不從 body 取。",e: "Assign a staff member to a table. Assistant or higher only, and the person must be on shift and not on break. If they are already at another table, the old assignment is closed and the new one opened in the same transaction. A person can only be at one table at a time, enforced by a unique index; however two people may share the same role on one table (handover), in which case the request still succeeds and returns a warningcode for the client to confirm. The role always comes from the employment record, never from the body." },
				auth: AUTHASSISTANT,
				params: [pathparam("tableid","牌桌 id。","Table id.",7),P("staffuserid","int",true,"目標員工 user id。","Target staff user id.",{ ex: 42 }),P("replaceed","boolean",false,"true 時把該桌同角色的舊值班段關掉（真正換人）。","When true, close the existing same-role assignment on that table.",{ ex: false })],
				response: [R("data","object","上桌結果。","Assignment result.",[
					SUB("tableid","int","牌桌 id。","Table id."),
					SUB("staffuserid","int","員工 user id。","Staff user id."),
					SUB("role","string","取自聘用關係的角色。","Role from the employment record."),
					SUB("worklogid","int","對應的工時列 id，可為 null。","Related work-log id; may be null."),
					SUB("movedfromtableid","int","從哪一桌換過來，沒換就是 null。","Table moved from, or null."),
					SUB("warningcode","string","tablestaffoverlap 代表同角色並存；空字串代表沒有警告。","tablestaffoverlap means a same-role overlap; empty string means no warning."),
					SUB("occupiedname","string","並存時對方的名字。","The other person's name when overlapping.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),ERR("404","ERROR_staff_not_found","此人不是該場次的有效員工。","Not an active staff member of this session."),ERR("409","ERROR_staff_already_ontable","已經在這張桌了。","Already assigned to this table."),ERR("400","ERROR_staff_not_clockedin","還沒上班。","Not clocked in."),ERR("409","ERROR_staff_onbreak","正在休息。","On break."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed.")]
			},
			{
				id: "releasestafftable",method: "POST",path: "/releasestafftable/{tablestaffid}",title: { z: "員工下桌",e: "Release staff from table" },
				desc: { z: "結束一段值班，只有助理以上可以操作。**不影響工時** —— 離桌不等於下班（可能只是去休息或支援別的事）。要結束工時請打下班卡。",e: "End a table assignment (assistant or higher). This does not touch the work log — leaving a table is not the same as ending a shift. Use clock-out to end the shift." },
				auth: AUTHASSISTANT,params: [pathparam("tablestaffid","值班段 id。","Table-assignment id.",12)],
				response: [R("data","object","下桌結果。","Release result.",[
					SUB("tablestaffid","int","值班段 id。","Table-assignment id."),
					SUB("staffuserid","int","員工 user id。","Staff user id."),
					SUB("endsource","string","誰按的。","Who pressed it.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_tablestaff_not_found","找不到未結束的值班段。","No open table assignment found."),EROLE,EPERM]
			},
			{
				id: "getsessionstaffwork",method: "GET",path: "/getsessionstaffwork/{sessionid}",title: { z: "單場工時明細",e: "Session work detail" },
				desc: { z: "回傳某場次的每一段工時，含每人小計與全場合計。不分頁（單場的段數量級小）。主辦、管理員與助理看得到全部；其他員工只看得到自己的（不回 403，現場員工想知道自己做了幾小時是合理的）。**進行中的段不計金額** —— 否則報表每次重整數字都在跳。",e: "Returns every work segment for a session, with per-staff subtotals and a session total. Not paginated (a single session has few segments). Owners, admins and assistants see everything; other staff see only their own rows (no 403 — it is reasonable for on-site staff to check their own hours). Open segments are not billed, otherwise the totals would change on every refresh." },
				auth: AUTHOWNERSTAFF,
				params: [pathparam("sessionid","場次 id。","Session id.",101),P("staffuserid","int",false,"只看某位員工。","Filter to one staff member.",{ ex: 42 }),P("order","string",false,"starttime / staffname / actualminute / amount。","starttime / staffname / actualminute / amount.",{ ex: "starttime" }),P("direction","string",false,"asc / desc。","asc / desc.",{ ex: "desc" })],
				response: [R("data","object","明細與小計。","Detail and subtotals.",[
					SUB("loglist","object[]","逐段明細，含 actualminute / billingminute / amount / workinged / crossdayed / selfstarted。","Per-segment rows with actualminute / billingminute / amount / workinged / crossdayed / selfstarted."),
					SUB("staffsummarylist","object[]","每人小計。","Per-staff subtotals."),
					SUB("total","object","全場合計，含 actualminute / amount / logcount / openedcount。","Session totals: actualminute / amount / logcount / openedcount."),
					SUB("canmanage","boolean","呼叫者能不能替別人操作。","Whether the caller may operate on others.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "getstaffworkreport",method: "GET",path: "/getstaffworkreport",title: { z: "跨場次工時累計",e: "Staff hours report" },
				desc: { z: "跨場次的工時與金額累計，後端分頁。日期用**半開區間**（enddate 後端加一天），所以迄日當天的資料會被包含進來。金額**逐段進位後再加總** —— 先加總再進位會少算，因為每一段各自進位到 30 分鐘。",e: "Cross-session hours and amounts with server-side pagination. Dates use a half-open range (the backend adds one day to enddate), so records on the end date are included. Amounts are rounded up per segment and then summed — summing first and rounding once would under-count, because each segment rounds up to its own 30-minute unit." },
				auth: AUTHTOKEN,
				params: [P("viewmode","string",false,"owner（我聘用的員工，預設）/ self（我自己的工時）。","owner (staff I hired, default) / self (my own hours).",{ ex: "owner" }),P("groupby","string",false,"staff / session / log。","staff / session / log.",{ ex: "staff" }),P("startdate","string",false,"YYYY-MM-DD。","YYYY-MM-DD.",{ ex: "2026-08-01" }),P("enddate","string",false,"YYYY-MM-DD，**含當天**。","YYYY-MM-DD, inclusive.",{ ex: "2026-08-31" }),P("staffuserid","int",false,"只看某位員工。","Filter to one staff member.",{ ex: 42 }),P("sessionid","int",false,"只看某場次。","Filter to one session.",{ ex: 101 }),P("page","int",false,"頁碼，預設 1。","Page number, default 1.",{ ex: 1 }),P("limit","int",false,"每頁筆數，預設 20。","Rows per page, default 20.",{ ex: 20 }),P("order","string",false,"排序欄位：starttime / staffname / actualminute / amount；其他值忽略，預設新的在前。","Sort column: starttime / staffname / actualminute / amount; other values are ignored, newest first by default.",{ ex: "starttime" }),P("direction","string",false,"desc 為降冪，其餘為升冪。","desc for descending, anything else ascending.",{ ex: "desc" })],
				response: [R("data","object","累計結果。","Report result.",[
					SUB("list","object[]","依 groupby 決定欄位；分組時含 logcount / openedcount / actualminute / amount / firsttime / lasttime。","Columns depend on groupby; grouped rows include logcount / openedcount / actualminute / amount / firsttime / lasttime."),
					SUB("groupby","string","實際採用的分組方式。","The grouping actually applied."),
					SUB("viewmode","string","實際採用的檢視身分。","The view mode actually applied."),
					SUB("pageminute","int","本頁總分鐘。","Total minutes on this page."),
					SUB("pageamount","int","本頁總金額。","Total amount on this page."),
					SUB("pagination","object","page / limit / total / totalpages / hasprev / hasnext。","page / limit / total / totalpages / hasprev / hasnext.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "editstaffworklog",method: "PUT",path: "/editstaffworklog/{worklogid}",title: { z: "修正工時",e: "Edit work log" },
				desc: { z: "修正或補登一段工時。**只有場次擁有者與管理員**可以呼叫，助理不行 —— 按打卡鍵是記錄現況，改時間與時薪是改錢，兩件事的權限不該一樣。改過 hourlyrate 的那一列 ratesource 會變成 manual。改時間時會做區間重疊檢查（partial unique index 只擋得住「兩段都未結束」，擋不了兩段已結束的區間重疊）。",e: "Edit or backfill a work segment. Only the session owner and admins may call this — assistants may not. Pressing a clock button records what is happening; changing times and rates changes money, and those should not share a permission level. Changing hourlyrate sets ratesource to manual. Changing times runs an overlap check, because the partial unique index only prevents two open segments, not two overlapping closed ones." },
				auth: AUTHOWNER,
				params: [pathparam("worklogid","工時列 id。","Work-log id.",9),P("starttime","string",false,"YYYY-MM-DD HH:MM:SS。","YYYY-MM-DD HH:MM:SS.",{ ex: "2026-08-06 09:00:00" }),P("endtime","string",false,"YYYY-MM-DD HH:MM:SS，不能晚於現在。","YYYY-MM-DD HH:MM:SS; cannot be in the future.",{ ex: "2026-08-06 17:30:00" }),P("hourlyrate","int",false,"覆寫這一段的時薪。","Override the rate for this segment.",{ ex: 600 }),P("ps","string",false,"備註。","Note.",{ ex: "" })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_worklog_not_found","找不到工時列。","Work log not found."),ERR("400","ERROR_worklog_time_invalid","起訖順序不對或補到未來。","Start/end order is wrong, or the time is in the future."),ERR("409","ERROR_worklog_time_overlap","與同一人的其他工時段重疊。","Overlaps another segment for the same staff member."),EPERM]
			},
			{
				id: "deletestaffworklog",method: "DELETE",path: "/deletestaffworklog/{worklogid}",title: { z: "刪除工時",e: "Delete work log" },
				desc: { z: "軟刪一段工時。權限同修正：只有場次擁有者與管理員。會寫 auditlog。",e: "Soft-delete a work segment. Same permission as editing: session owner and admins only. Writes an audit-log entry." },
				auth: AUTHOWNER,params: [pathparam("worklogid","工時列 id。","Work-log id.",9)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_worklog_not_found","找不到工時列。","Work log not found."),EPERM]
			},
			{
				id: "editstaffrate",method: "PUT",path: "/editstaffrate/{staffid}",title: { z: "設定全域時薪",e: "Set default hourly rate" },
				desc: { z: "設定某位長期聘用員工的預設時薪（userstaff）。**不會回改任何既有的工時紀錄** —— 時薪是在打卡當下快照的，這正是快照的用意。傳 null 或空字串代表清除設定（NULL＝沒設定，0＝真的無給職，兩者不同）。",e: "Set the default hourly rate for a long-term hire (userstaff). Existing work records are never rewritten — the rate is snapshotted at clock-in, which is the whole point. Send null or an empty string to clear it (NULL means unset, 0 means genuinely unpaid; they are different)." },
				auth: AUTHTOKEN,params: [pathparam("staffid","userstaff 列 id。","userstaff row id.",3),P("hourlyrate","int",false,"時薪；null 或空字串代表清除。","Hourly rate; null or empty clears it.",{ ex: 600 })],
				response: [R("data","object","更新後的值。","Updated value.",[SUB("hourlyrate","number","時薪，可能是 null。","Hourly rate; may be null.")])],
				errors: [ETOKEN,ERR("404","ERROR_staff_not_found","找不到聘用關係。","Employment record not found."),EPERM]
			},
			{
				id: "editsessionstaffrate",method: "PUT",path: "/editsessionstaffrate/{sessionstaffid}",title: { z: "設定單場時薪",e: "Set session hourly rate" },
				desc: { z: "設定某場次的時薪覆寫（sessionstaff）。解析順序是 sessionstaff → userstaff → 0。傳 null 代表清除覆寫、回去沿用全域預設。同樣不回改既有工時紀錄。",e: "Set a per-session rate override (sessionstaff). Resolution order is sessionstaff then userstaff then 0. Send null to clear the override and fall back to the global default. Existing work records are likewise never rewritten." },
				auth: AUTHOWNER,params: [pathparam("sessionstaffid","sessionstaff 列 id。","sessionstaff row id.",4),P("hourlyrate","int",false,"時薪；null 代表清除覆寫。","Hourly rate; null clears the override.",{ ex: 800 })],
				response: [R("data","object","更新後的值。","Updated value.",[SUB("hourlyrate","number","時薪，可能是 null。","Hourly rate; may be null.")])],
				errors: [ETOKEN,ERR("404","ERROR_staff_not_found / ERROR_session_not_found","找不到指派或場次。","Assignment or session not found."),EPERM]
			}
		]
	},
	{
		key: "venue",
		title: { z: "場地牌桌與發牌員控制",e: "Venue Tables & Dealer Control" },
		desc: { z: "協會牌桌、現場桌況與人力、打卡範圍。角色由高到低：主辦者、助理、裁判、發牌員。",e: "Club tables, live floor and staff, and the punch area. Roles from high to low: organizer, assistant, floor, dealer." },
		endpoints: [
			{
				id: "getvenuelist",method: "GET",path: "/getvenuelist",title: { z: "可進入的協會",e: "Accessible clubs" },
				desc: { z: "列出自己擁有、受僱或單場受聘的協會與角色。limited 代表只在單一場次受聘。",e: "Clubs you own or work at, with your role. limited means hired for single sessions only." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object[]","協會清單。","Club list.",[
					SUB("id","int","協會 id。","Club id."),
					SUB("name","string","協會名稱。","Club name."),
					SUB("ownername","string","主辦者名稱。","Organizer name."),
					SUB("role","string","owner / assistant / floor / dealer。","owner / assistant / floor / dealer."),
					SUB("limited","bool","是否只在單一場次受聘。","Whether hired for single sessions only.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "getvenueboard",method: "GET",path: "/getvenueboard/{clubid}",title: { z: "現場桌況與人力",e: "Live floor and staff" },
				desc: { z: "裁判以上。回傳進行中場次的牌桌、座位、已停用牌桌、已淘汰玩家，以及發牌員本班時間段。時間段以「幾分鐘前」表示。",e: "Floor or higher. Tables, seats, disabled tables, eliminated players and each dealer's shift segments, expressed as minutes ago." },
				auth: AUTHTOKEN,params: [pathparam("clubid","協會 id。","Club id.",3)],
				response: [R("data","object","現場資料。","Floor data.",[
					SUB("club","object","名稱、連續發牌上限 dealinglimit、打卡半徑 punchradius、configured 是否已設定範圍。","Name, dealinglimit, punchradius and configured."),
					SUB("role / clubrole","string","在這個畫面與協會層級的角色。","Your role here and at club level."),
					SUB("contact / owner","object","可聯絡的人 {role,name}。","Who to contact {role,name}."),
					SUB("sessionlist","object[]","場次；含 tablelist（seatlist）、closedlist、outlist。","Sessions with tablelist (seatlist), closedlist and outlist."),
					SUB("stafflist","object[]","發牌員；state 為 off / table / idle / rest，含 segmentlist。","Dealers; state is off / table / idle / rest, with segmentlist.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Club not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact.")]
			},
			{
				id: "getclubtablelist",method: "GET",path: "/getclubtablelist/{clubid}",title: { z: "協會牌桌列表",e: "Club tables" },
				desc: { z: "員工（含發牌員）可看。",e: "Any staff member, including dealers." },
				auth: AUTHTOKEN,params: [pathparam("clubid","協會 id。","Club id.",3)],
				response: [R("data","object[]","協會牌桌。","Club tables.",[
					SUB("id","int","協會牌桌 id。","Club table id."),
					SUB("no","int","桌號。","Table number."),
					SUB("seatlimit","int","座位數。","Seats."),
					SUB("disabled","bool","是否停用。","Whether disabled."),
					SUB("sessionid / sessionname","int / string","使用中的場次，沒有時為 null。","Session using it, or null.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Club not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact.")]
			},
			{
				id: "newclubtable",method: "POST",path: "/newclubtable/{clubid}",title: { z: "新增協會牌桌",e: "Add club tables" },
				desc: { z: "助理以上。一次新增一段連續桌號，任何一個重複就整批不新增。",e: "Assistant or higher. Adds a continuous range; nothing is added if any number is taken." },
				auth: AUTHTOKEN,params: [pathparam("clubid","協會 id。","Club id.",3),P("startno","int",true,"起始桌號。","First number.",{ ex: 1 }),P("endno","int",true,"結束桌號。","Last number.",{ ex: 6 }),P("seatlimit","int",true,"座位數。","Seats.",{ ex: 9 })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Club not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_club_table_duplicate","桌號重複；detail.nolist 列出重複的號碼。","Number taken; detail.nolist lists them.")]
			},
			{
				id: "editclubtable",method: "PUT",path: "/editclubtable/{clubtableid}",title: { z: "修改或停用協會牌桌",e: "Edit or disable a club table" },
				desc: { z: "助理以上。帶 no、seatlimit 修改，或帶 disabled 停用／啟用。",e: "Assistant or higher. Send no and seatlimit to edit, or disabled to switch it." },
				auth: AUTHTOKEN,params: [pathparam("clubtableid","協會牌桌 id。","Club table id.",12),P("no","int",false,"桌號。","Table number.",{ ex: 3 }),P("seatlimit","int",false,"座位數。","Seats.",{ ex: 9 }),P("disabled","bool",false,"是否停用。","Whether disabled.",{ ex: false })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_club_table_not_found","找不到協會牌桌。","Club table not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_club_table_used","使用中的協會牌桌不能修改；detail.sessionname 是哪一場。","The club table is in use; detail.sessionname names the session."),ERR("409","ERROR_club_table_duplicate","桌號重複。","Number taken.")]
			},
			{
				id: "deleteclubtable",method: "DELETE",path: "/deleteclubtable/{clubtableid}",title: { z: "刪除協會牌桌",e: "Delete a club table" },
				desc: { z: "助理以上。過去場次的紀錄保留。",e: "Assistant or higher. Past session records are kept." },
				auth: AUTHTOKEN,params: [pathparam("clubtableid","協會牌桌 id。","Club table id.",12)],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_club_table_not_found","找不到協會牌桌。","Club table not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_club_table_used","使用中的協會牌桌不能修改；detail.sessionname 是哪一場。","The club table is in use; detail.sessionname names the session.")]
			},
			{
				id: "addclubtable",method: "POST",path: "/addclubtable/{sessionid}",title: { z: "把協會牌桌加入場次",e: "Add club tables to a session" },
				desc: { z: "裁判以上。同一場停用過的桌會重新開放原本那一張；場次已有同桌號且未關聯的牌桌會直接關聯，不另開新桌。",e: "Floor or higher. A table disabled earlier in the same session is reopened; an open, unlinked table with the same number is linked instead of creating a new one." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101),P("clubtableidlist","int[]",true,"協會牌桌 id 清單。","Club table ids.",{ ex: [12, 13] })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("404","ERROR_club_table_not_found","找不到協會牌桌。","Club table not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_club_table_used","使用中的協會牌桌不能修改；detail.sessionname 是哪一場。","The club table is in use; detail.sessionname names the session."),ERR("409","ERROR_club_table_disabled","協會牌桌已停用。","The club table is disabled."),ERR("409","ERROR_club_table_duplicate","場次已有相同桌號。","The session already has that table number.")]
			},
			{
				id: "lockseat",method: "PUT",path: "/lockseat/{tableid}",title: { z: "鎖定或解除座位",e: "Lock or unlock a seat" },
				desc: { z: "裁判以上。鎖定的座位不會排入玩家。",e: "Floor or higher. Locked seats are never filled." },
				auth: AUTHTOKEN,params: [pathparam("tableid","牌桌 id。","Table id.",55),P("seatno","int",true,"座位號。","Seat number.",{ ex: 8 }),P("locked","bool",true,"true 鎖定、false 解除。","true locks, false unlocks.",{ ex: true })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_seat_occupied_lock","座位上有玩家。","The seat is occupied."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found.")]
			},
			{
				id: "returntableplayer",method: "POST",path: "/returntableplayer/{tableid}",title: { z: "放回已淘汰的玩家",e: "Return an eliminated player" },
				desc: { z: "裁判以上。restore 復原淘汰，不收費、籌碼不變；reentry 再入場，依場次設定收費並計入獎池。",e: "Floor or higher. restore undoes the elimination at no cost; reentry charges per the session settings and counts toward the prize pool." },
				auth: AUTHTOKEN,params: [pathparam("tableid","牌桌 id。","Table id.",55),P("sessionplayerid","int",false,"報名 id。","Registration id.",{ ex: 88 }),P("name","string",false,"沒有報名 id 時用名稱。","Name when there is no registration id.",{ ex: "Kevin" }),P("seatno","int",true,"座位號。","Seat number.",{ ex: 5 }),P("action","string",true,"restore / reentry。","restore / reentry.",{ ex: "restore" })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("409","ERROR_player_not_eliminated","玩家不在已淘汰名單。","The player is not eliminated."),ERR("409","ERROR_reentry_unavailable","已截止或次數用完。","Closed or used up."),ERR("409","ERROR_seat_locked","座位已鎖定。","The seat is locked."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_table_closed","目標牌桌已關閉。","The target table is closed."),ERR("409","ERROR_already_registered","座位已有人，或玩家已在場上。","The seat is taken, or the player is already seated.")]
			},
			{
				id: "editclubsetting",method: "PUT",path: "/editclubsetting/{clubid}",title: { z: "修改協會設定",e: "Edit club settings" },
				desc: { z: "只有主辦者。連續發牌上限與打卡範圍可以分開送；座標不會在任何 API 回傳。",e: "Organizer only. Send the dealing limit and punch area separately if needed; coordinates are never returned." },
				auth: AUTHTOKEN,params: [pathparam("clubid","協會 id。","Club id.",3),P("dealinglimit","int",false,"連續發牌上限，10–240 分鐘。","Dealing limit, 10–240 minutes.",{ ex: 60 }),P("punchradius","int",false,"打卡半徑，100–500 公尺。","Punch radius, 100–500 m.",{ ex: 200 }),P("latitude","float",false,"協會緯度。","Club latitude.",{ ex: 25.05 }),P("longitude","float",false,"協會經度。","Club longitude.",{ ex: 121.52 })],
				response: dataok(),
				errors: [ETOKEN,ERR("404","ERROR_club_not_found","找不到協會。","Club not found."),ERR("403","ERROR_role_required","角色不足；detail 會附需要的角色、你的角色與可聯絡的人。","Role too low; detail lists the needed role, your role and who to contact."),ERR("400","ERROR_request_data_type_error","數值超出範圍。","Value out of range.")]
			},
			{
				id: "getdealercontrol",method: "GET",path: "/getdealercontrol",title: { z: "發牌員控制資料",e: "Dealer control data" },
				desc: { z: "只有本人的資料：目前狀態、本班時間段，以及上班協會的牌桌列表。不含其他發牌員。",e: "Only your own data: state, this shift's segments and the club's tables. Never includes other dealers." },
				auth: AUTHTOKEN,params: [],
				response: [R("data","object","本人的狀態。","Your status.",[
					SUB("state","string","off / table / idle / rest / unemployed。","off / table / idle / rest / unemployed."),
					SUB("shift","object","本班，未上班時為 null。","This shift; null when off."),
					SUB("club / clublist","object / object[]","目前協會與可打卡的協會。","Current club and the clubs you can clock in at."),
					SUB("tablelist","object[]","協會牌桌；mined 代表自己在這桌。","Club tables; mined marks your table."),
					SUB("contact","object","可聯絡的人 {role,name}。","Who to contact {role,name}.")
				])],
				errors: [ETOKEN]
			},
			{
				id: "checkpunchrange",method: "POST",path: "/checkpunchrange",title: { z: "確認打卡範圍",e: "Check the punch area" },
				desc: { z: "回傳目前位置離各協會多遠、是否在範圍內。只回距離，不回協會座標；送出的位置不會保存。",e: "Distance from each club and whether you're inside. Returns distance only, never coordinates; the submitted location is not stored." },
				auth: AUTHTOKEN,params: [P("latitude","float",true,"緯度。","Latitude.",{ ex: 25.05 }),P("longitude","float",true,"經度。","Longitude.",{ ex: 121.52 })],
				response: [R("data","object[]","各協會的距離。","Distance per club.",[
					SUB("clubid / name / ownername","int / string / string","協會。","Club."),
					SUB("configured","bool","是否已設定打卡範圍。","Whether an area is set."),
					SUB("radius / distance","int / float","半徑與距離（公尺）。","Radius and distance in metres."),
					SUB("inranged","bool","是否在範圍內。","Whether inside.")
				])],
				errors: [ETOKEN,ERR("400","ERROR_location_required","沒有帶位置。","No location sent.")]
			},
			{
				id: "requeststaff",method: "POST",path: "/requeststaff",title: { z: "請助理或主辦者處理",e: "Ask an assistant or the organizer" },
				desc: { z: "以站內通知送出。內容由後端組成；同樣的請求一分鐘內只送一次。",e: "Sent as an in-app notification written by the server. Identical requests are limited to one per minute." },
				auth: AUTHTOKEN,params: [P("kind","string",true,"dealerchange / relief / startproxy / endproxy / punchrange / clubtable / clubsetting。","dealerchange / relief / startproxy / endproxy / punchrange / clubtable / clubsetting.",{ ex: "relief" }),P("tableid","int",false,"dealerchange 用。","For dealerchange.",{ ex: 55 }),P("staffuserid","int",false,"dealerchange 建議換上的人。","Suggested dealer for dealerchange.",{ ex: 42 }),P("clubid","int",false,"協會 id。","Club id.",{ ex: 3 })],
				response: [R("data","object","通知對象。","Who was notified.",[
					SUB("role","string","assistant / owner。","assistant / owner."),
					SUB("name","string","名稱。","Name.")
				])],
				errors: [ETOKEN,ERR("429","ERROR_request_duplicate","剛剛已通知過。","Already notified."),ERR("404","ERROR_club_not_found","找不到協會。","Club not found."),ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),ERR("404","ERROR_tablestaff_not_found","目前不在任何牌桌上。","Not currently at a table."),ERR("404","ERROR_staff_not_found","找不到這位人員。","Staff member not found."),ERR("400","ERROR_staff_not_clockedin","對方目前沒有上班。","The staff member is not clocked in."),ERR("403","ERROR_staff_unemployed","沒有受僱於這個協會的主辦者。","Not hired by this club's organizer.")]
			}
		]
	},
	{
		key: "timer",
		title: { z: "賽事計時器",e: "Tournament Timer" },
		desc: { z: "錦標賽計時器狀態、級別結構、獎金與在線玩家。",e: "Tournament timer state, level structure, prizes and live players." },
		endpoints: [
			{
				id: "gettimer",method: "GET",path: "/gettimer/{sessionid}",title: { z: "取得計時器",e: "Get timer" },
				desc: { z: "取得計時器狀態（盲注結構、獎金、目前級別、運行狀態）。公開場次免 Token。",e: "Get timer state (blind structure, prizes, current level, run state). Public sessions need no token." },
				auth: { z: "公開場次免 Token；私人場次需 Bearer Token 且具存取權。",e: "Public sessions need no token; private sessions require a Bearer token with access." },
				params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","計時器資料。","Timer data.",[
					SUB("sessionid","int","場次 id。","Session id."),
					R("state","object","計時器狀態。","Timer state.",timerstatefields()),
					SUB("updatetime","string","最後更新時間。","Last update time.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "savetimer",method: "PUT",path: "/savetimer/{sessionid}",title: { z: "儲存計時器",e: "Save timer" },
				desc: { z: "更新計時器設定與運行狀態（盲注表、獎金、玩家）。若寫入內容會改到結構欄位（schedule / payouts / config 相關欄位），需具備結構權限：擁有者、管理員或 floor / assistant（不看 client 傳的 action）。並發寫入衝突（版本不符重試失敗）會回 ERROR_timer_save_conflict。",e: "Update timer settings and run state (blind table, prizes, players). Writes touching structural fields (schedule / payouts / config-related fields) require structure permission: the owner, admins, or floor / assistant staff (regardless of the client-sent action). A concurrent-write conflict (version-retry exhausted) returns ERROR_timer_save_conflict." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionid","場次 id。","Session id.",101),P("state","object",true,"完整計時器狀態。","The full timer state.",{ ex: { running: false,currentlevel: 1,blindstructures: [] } }),P("action","string",false,"toggle / item-change / reset / struct-edit。","toggle / item-change / reset / struct-edit.",{ ex: "toggle" })],
				response: [R("data","object","更新後的計時器狀態。","The updated timer state.",timerstatefields())],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("400","ERROR_request_data_not_found","缺少 state。","Missing state."),ERR("400","ERROR_timer_save_conflict","並發寫入衝突，請重新載入後再儲存。","Concurrent write conflict; reload and save again."),EPERM]
			},
			{
				id: "gettimerplayers",method: "GET",path: "/gettimerplayers/{sessionid}",title: { z: "計時器玩家",e: "Timer players" },
				desc: { z: "取得連動玩家清單（含淘汰狀態與名次）。公開場次免 Token。",e: "Get the linked player list (with elimination status and placement). Public sessions need no token." },
				auth: { z: "公開場次免 Token；私人場次需 Bearer Token 且具存取權。",e: "Public sessions need no token; private sessions require a Bearer token with access." },
				params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object[]","玩家陣列。","Array of players.",[
					SUB("status","string","淘汰狀態。","Elimination status."),
					SUB("place","int","名次。","Placement."),
					SUB("playername","string","玩家名稱。","Player name.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "edittimerplayer",method: "PUT",path: "/edittimerplayer/{sessionid}/{timerplayerid}",title: { z: "淘汰／復活玩家",e: "Eliminate / restore player" },
				desc: { z: "在計時器中淘汰或復活一名玩家。",e: "Eliminate or restore a player in the timer." },
				auth: AUTHFLOOR,
				params: [pathparam("sessionid","場次 id。","Session id.",101),pathparam("timerplayerid","計時器玩家 id。","Timer player id.",2),P("action","string",true,"eliminate 淘汰 / restore 復原 / place 修改名次。","eliminate / restore / place (change the placement).",{ ex: "eliminate" }),P("place","int",false,"action 為 place 時的名次；留空會清除名次。","Placement when action is place; empty clears it.",{ ex: 3 })],
				response: [R("data","object","更新後的計時器狀態。","The updated timer state.",timerstatefields())],
				errors: [ETOKEN,ERR("404","ERROR_timer_player_not_found","找不到玩家。","Player not found."),ERR("400","ERROR_request_data_not_found","缺少 action。","Missing action."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "updatetimerplaces",method: "PUT",path: "/updatetimerplaces/{sessionid}",title: { z: "重算名次",e: "Recalculate placements" },
				desc: { z: "依淘汰順序重算所有已淘汰玩家的名次，會覆蓋手動修改的名次。未連結帳號的場次不做變更。",e: "Recalculate placements for all eliminated players by elimination order, overwriting manual changes. Sessions without linked accounts are left unchanged." },
				auth: AUTHFLOOR,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object","更新後的計時器狀態。","The updated timer state.",timerstatefields())],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "parsestructure",method: "POST",path: "/parsestructure",title: { z: "解析賽事結構",e: "Parse tournament structure" },
				desc: { z: "把貼上的盲注結構文字（或截圖）解析成級別／休息結構。優先用免費規則解析，必要時以 AI 兜底（需設定 AI 金鑰）。mode 為 session 時另解析起始籌碼、買入、開賽時間等場次 metadata。需登入。",e: "Parse pasted blind-structure text (or a screenshot) into a level / break schedule. Free rule-based parsing first, falling back to AI when needed (requires an AI key). When mode is session, it also extracts session metadata such as starting stack, buy-in and start time. Login required." },
				auth: AUTHTOKEN,
				params: [
					P("text","string",false,"盲注結構文字；無 image 時必填。","Blind-structure text; required when no image is given.",{ ex: "1  100/200  20min\n2  200/400  20min\nBreak 10min" }),
					P("image","string",false,"結構截圖（base64 或 data URL，png／jpeg／webp）；有 image 時改走視覺 AI。","A structure screenshot (base64 or data URL, png/jpeg/webp); when present, vision AI is used instead.",{ ex: "data:image/png;base64,iVBORw0KGgo..." }),
					P("mode","string",false,"auto（規則優先、必要時 AI）／ai（強制 AI）／session（整場匯入，含 metadata）。預設 auto。","auto (rules first, AI if needed) / ai (force AI) / session (full import with metadata). Default auto.",{ ex: "auto" })
				],
				response: [
					R("data.schedule","object[]","解析出的級別／休息陣列。","Parsed level / break array.",[
						SUB("type","string","level / break。","level / break."),
						SUB("sb","int","小盲（level 時）。","Small blind (for level)."),
						SUB("bb","int","大盲（level 時）。","Big blind (for level)."),
						SUB("ante","int","前注（level 時）。","Ante (for level)."),
						SUB("dur","int","時長（分）。","Duration (minutes).")
					]),
					R("data.count","int","結構筆數。","Number of schedule items.",null),
					R("data.source","string","解析來源：rule / ai / none。","Parse source: rule / ai / none.",null),
					R("data.aiavailable","bool","後端是否已設定 AI 金鑰。","Whether the backend has an AI key configured.",null),
					R("data.startingStack / buyin / startTime / regCloseLevel / regCloseEndTime","mixed","mode=session 時另回傳的場次 metadata。","Extra session metadata returned when mode=session.",null)
				],
				errors: [ETOKEN,ERR("400","ERROR_request_data_not_found","request body 非合法 JSON，或 text／image 皆缺、圖片格式或大小不符。","Request body is not valid JSON, or both text and image are missing, or the image type/size is invalid."),ERR("429","ERROR_too_many_requests","呼叫太頻繁，請稍後再試。","Too many requests. Try again later.")]
			}
		]
	},
	{
		key: "hand",
		title: { z: "手牌記錄",e: "Hand Records" },
		desc: { z: "手牌的記錄、查詢、編輯與牌局上下文／時間銀行。",e: "Record, query and edit hands, plus hand context / time bank." },
		endpoints: [
			{
				id: "gethandcontext",method: "GET",path: "/gethandcontext/{tableid}",title: { z: "牌局上下文",e: "Hand context" },
				desc: { z: "取得記錄手牌所需的完整上下文：座位圖、計時器級別、籌碼、最新手牌與下一個莊家。",e: "Get the full context needed to record a hand: seat map, timer level, chips, latest hand and next dealer." },
				auth: AUTHTOKEN,params: [pathparam("tableid","牌桌 id。","Table id.",55),queryparam("quickcapture","string","帶 1 時回傳私人手牌速記所需的精簡資料。","Send 1 to get the smaller payload used by private quick capture.")],
				response: [R("data","object","上下文資料。","Context data.",[
					R("session","object","場次資訊。","Session info.",sessionfields()),
					R("table","object","牌桌資訊。","Table info.",[SUB("id","int","牌桌 id。","Table id."),SUB("no","int","桌號。","Table number."),SUB("name","string","桌名。","Table name."),SUB("token","string","牌桌 token。","Table token."),SUB("firstdealerplace","int","首莊座位。","First-dealer seat."),SUB("selfseating","int","自家座位。","Own seat.")]),
					R("seatmap","object[]","座位圖。","Seat map.",[SUB("seatno","int","座位號。","Seat number."),SUB("sessionplayerid","int","報名玩家 id。","Registered player id."),SUB("name","string","玩家名稱。","Player name."),SUB("chip","int","籌碼量。","Chip amount.")]),
					R("timerlevel","object","目前計時器級別。","Current timer level.",[SUB("level","int","級別。","Level."),SUB("smallblind","int","小盲。","Small blind."),SUB("bigblind","int","大盲。","Big blind."),SUB("ante","int","前注。","Ante."),SUB("duration","int","時長（分）。","Duration (minutes).")]),
					R("chips","object[]","籌碼設定。","Chip settings.",chipfields()),
					R("latesthand","object","最新手牌。","Latest hand.",handfields()),
					SUB("nextdealer","int","下一個莊家座位。","Next dealer seat.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),EPERM]
			},
			{
				id: "gettimebank",method: "GET",path: "/gettimebank/{tableid}",title: { z: "取得時間銀行",e: "Get time bank" },
				desc: { z: "取得牌桌的時間銀行狀態與預設值。",e: "Get a table's time-bank state and defaults." },
				auth: AUTHTOKEN,params: [pathparam("tableid","牌桌 id。","Table id.",55)],
				response: [R("data","object","時間銀行。","Time bank.",[
					R("state","object","目前狀態。","Current state.",[SUB("enabled","bool","是否啟用。","Whether enabled."),SUB("seatno","int","座位號。","Seat number."),SUB("durationseconds","int","秒數。","Seconds."),SUB("running","bool","是否運行中。","Whether running.")]),
					R("defaults","object","預設值。","Defaults.",[SUB("durationseconds","int","預設秒數。","Default seconds."),SUB("count","int","可用次數。","Available count.")])
				])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),EPERM]
			},
			{
				id: "savetimebank",method: "PUT",path: "/savetimebank/{tableid}",title: { z: "儲存時間銀行",e: "Save time bank" },
				desc: { z: "更新牌桌的時間銀行狀態。",e: "Update a table's time-bank state." },
				auth: AUTHRECORD,
				params: [pathparam("tableid","牌桌 id。","Table id.",55),P("state","object",true,"時間銀行狀態。","Time-bank state.",{ fields: [
					SUB("enabled","bool","是否啟用。","Whether enabled."),
					SUB("seatno","int","座位號。","Seat number."),
					SUB("durationseconds","int","秒數。","Seconds.")
				],ex: { enabled: true,seatno: 5,durationseconds: 30 } })],
				response: [R("data","object","時間銀行。","Time bank.",[R("state","object","目前狀態。","Current state.",[SUB("enabled","bool","是否啟用。","Whether enabled."),SUB("seatno","int","座位號。","Seat number."),SUB("durationseconds","int","秒數。","Seconds.")]),R("defaults","object","預設值。","Defaults.",[SUB("durationseconds","int","預設秒數。","Default seconds."),SUB("count","int","可用次數。","Available count.")])])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),EREQ,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "gethandlist",method: "GET",path: "/gethandlist/{tableid}",title: { z: "牌桌手牌列表",e: "Table hand list" },
				desc: { z: "查詢牌桌手牌，支援座位、玩家、日期等過濾。",e: "Query a table's hands with seat, player and date filters." },
				auth: AUTHTOKEN,
				params: [
					pathparam("tableid","牌桌 id。","Table id.",55),
					queryparam("seatno","string","依座位號過濾。","Filter by seat number."),
					queryparam("userid","string","依使用者 id 過濾。","Filter by user id."),
					queryparam("playerid","string","依玩家代碼過濾。","Filter by player code."),
					queryparam("datefrom","string","起始日期。","Start date."),
					queryparam("dateto","string","結束日期。","End date."),
					queryparam("tableid","string","覆寫路徑中的牌桌 id。","Overrides the table id in the path."),
					queryparam("quickcapture","string","帶 1 時只回傳自己在這張桌的手牌速記，每筆為 { id, createtime, cards, reviewed }，並忽略其他過濾條件。","Send 1 to list only your own quick captures at this table as { id, createtime, cards, reviewed }; other filters are ignored.")
				],
				response: [R("data","object[]","手牌陣列。","Array of hands.",[
					R("seatingdata","object[]","座位資料。","Seating data.",[SUB("seatno","int","座位號。","Seat number."),SUB("name","string","玩家名稱。","Player name."),SUB("chip","int","籌碼量。","Chip amount."),SUB("sessionplayerid","int","報名玩家 id。","Registered player id.")]),
					R("bittingdata","object[]","下注資料。","Betting data.",[SUB("seatno","int","座位號。","Seat number."),SUB("street","string","街道：preflop / flop / turn / river。","Street: preflop / flop / turn / river."),SUB("action","string","動作：fold / call / raise / check / allin。","Action: fold / call / raise / check / allin."),SUB("amount","int","金額。","Amount.")]),
					SUB("quicknetchange","object","快速結果紀錄；以座位號字串為鍵，值為淨增減整數，明確的 0 也代表有參與。","Quick result map keyed by seat-number strings; values are signed integer net changes, and an explicit 0 still counts as participation."),
					R("result","object","結果。","Result.",[SUB("winners","int[]","贏家座位號。","Winning seat numbers."),R("winnerprice","object","各贏家分得彩池；以座位號為鍵。","Pot won by each winner, keyed by seat number.",[SUB("<贏家座位號>","int","該座位分得的彩池。","Pot won by that seat.")])]),
					SUB("canedit","bool","是否可編輯。","Whether editable.")
				])],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),EPERM]
			},
			{
				id: "getsessionhandlist",method: "GET",path: "/getsessionhandlist/{sessionid}",title: { z: "場次手牌列表",e: "Session hand list" },
				desc: { z: "查詢整個場次的手牌，可依座位過濾。",e: "Query a whole session's hands, filterable by seat." },
				auth: AUTHTOKEN,
				params: [pathparam("sessionid","場次 id。","Session id.",101),queryparam("seatno","string","座位過濾。","Seat filter.")],
				response: [R("data","object[]","手牌陣列。","Array of hands.",handfields())],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "gethand",method: "GET",path: "/gethand/{handid}",title: { z: "取得手牌",e: "Get hand" },
				"desc": { "z": "取得單一手牌完整詳情。統一紀錄場次中，已入座的登入者另取得自己的 myseatno、myhandcard 與 myhandnote；不會取得其他人的私人底牌筆記。未入座或非統一紀錄時，這三欄依序為 null、空物件與空字串。","e": "Get a single hand in full. For unified recording, seated callers also receive their own myseatno, myhandcard and myhandnote, without another player's private cards or notes. These fields are null, an empty object and an empty string for unseated callers or non-unified sessions." },
				auth: AUTHTOKEN,params: [pathparam("handid","手牌 id。","Hand id.",9001)],
				response: [R("data","object","手牌完整物件。","The full hand object.",handfields().concat([R("seatinglist","object[]","各座位玩家與籌碼。","Players and chips per seat.",[SUB("seatno","int","座位號。","Seat number."),SUB("name","string","玩家名稱。","Player name."),SUB("chip","int","籌碼量。","Chip amount.")]),R("bittingdata","object[]","下注動作。","Betting actions.",[SUB("seatno","int","座位號。","Seat number."),SUB("street","string","街道。","Street."),SUB("action","string","動作。","Action."),SUB("amount","int","金額。","Amount.")]),SUB("winners","int[]","贏家座位號。","Winning seat numbers.")]))],
				errors: [ETOKEN,ERR("404","ERROR_hand_not_found / ERROR_session_not_found","找不到手牌或場次。","Hand or session not found."),EPERM]
			},
			{
				id: "newhand",method: "POST",path: "/newhand/{tableid}",title: { z: "新增手牌",e: "Create hand" },
				desc: { z: "建立一筆手牌記錄（座位、下注動作、攤牌與贏家）。底池金額由伺服器依各座位的下注累加，不接受用戶端指定。",e: "Create a hand record (seating, betting actions, showdown and winner). Pot amounts are computed server-side from each seat's bets and cannot be set by the client." },
				auth: AUTHRECORD,
				params: [
					pathparam("tableid","牌桌 id。","Table id.",55),
					P("dealerseat","int",true,"莊家座位。","Dealer seat.",{ ex: 1 }),
					P("selfseating","int",true,"自家座位。","Own seat.",{ ex: 5 }),
					P("seatinglist","object[]",true,"各座位玩家與籌碼。","Players and chips per seat.",{ fields: [
						SUB("seatno","int","座位號。","Seat number."),
						SUB("name","string","玩家名稱。","Player name."),
						SUB("chip","int","籌碼量。","Chip amount.")
					],ex: [{ seatno: 1,name: "Bob",chip: 30000 },{ seatno: 5,name: "Me",chip: 28000 }] }),
					P("recordtype","string",false,"hand / quickhand / stackadjustment / brokenhand；quickhand 是以淨增減為主的結果紀錄。","hand / quickhand / stackadjustment / brokenhand; quickhand is a result record centered on net changes.",{ ex: "hand" }),
					P("exceptiontype","string",false,"recordtype 非 hand 時必填。","Required when recordtype is not hand.",{ ex: "" }),
					P("handcard","object",false,"自家底牌 { card1, card2 }。","Own hole cards { card1, card2 }.",{ ex: { card1: "As",card2: "Kd" } }),
					P("boardcard","object",false,"公共牌 { flop, turn, river }。","Board { flop, turn, river }.",{ ex: { flop: ["Qs","Js","2c"],turn: "",river: "" } }),
					P("runlist","array",false,"run it twice 以上時各 board 的資料，每筆為 { board, winner, winnerprice }；winner / winnerprice 與最外層同樣以座位號為索引。不傳則視為單一 board，行為與之前完全相同。board 數不限。","Per-board data when running it twice or more. Each entry is { board, winner, winnerprice }; winner and winnerprice are seat-indexed like the top-level ones. Omit for a single board (unchanged behaviour). The number of boards is not capped.",{ ex: [{ board: { flop: ["Qs","Js","2c"],turn: "8d",river: "3h" },winner: [],winnerprice: [] }] }),
					P("bittingdata","object",false,"各街下注動作資料。","Per-street betting action data.",{ ex: {} }),
					P("showdowndata","object",false,"各座位攤牌資料。","Per-seat showdown data.",{ ex: {} }),
					P("winner","object",false,"贏家資料。","Winner data.",{ ex: {} }),
					P("winnerprice","object",false,"各贏家分得的彩池。","Pot won by each winner.",{ ex: {} }),
					P("adjustments","object",false,"籌碼調整資料（stackadjustment 用）。","Chip-adjustment data (for stackadjustment).",{ ex: {} }),
					P("quicknetchange","object",false,"quickhand 專用；以座位號字串為鍵，值是帶正負號的整數，0 代表有參與且持平。明確值會優先作為該座位結果，牌局細節可不填。","For quickhand only; keys are seat-number strings and values are signed integers. 0 means played and broke even. Explicit values determine that seat's result, while hand details may be omitted.",{ ex: { "1": 800,"2": -800,"3": 0 } }),
					P("smallblind","int",false,"小盲。","Small blind.",{ ex: 100 }),
					P("bigblind","int",false,"大盲。","Big blind.",{ ex: 200 }),
					P("ante","int",false,"前注。","Ante.",{ ex: 200 }),
					P("bigblindante","int",false,"大盲前注。","Big blind ante.",{ ex: 0 }),
					P("gametype","string",false,"遊戲類型代碼。","Game type code.",{ ex: "HE" }),
					P("emptybutton","bool",false,"莊家位是否為空位。","Whether the button seat is empty.",{ ex: false }),
					P("deadsmallblind","bool",false,"是否為死小盲。","Whether the small blind is dead.",{ ex: false }),
					P("actionsjson","array",false,"動作精靈的原始步驟，供之後編輯時還原。","Raw steps from the hand wizard, used to restore it when editing.",{ ex: [] }),
					P("familydata","object",false,"換牌與棄牌類遊戲的額外資料。","Extra data for draw and discard games.",{ ex: {} }),
					P("quickcapture","object",false,"私人手牌速記：{ clientkey, fieldlist, rivals, rivalnumber, actionlist }，僅限德州撲克。帶此欄位時忽略其他欄位；clientkey 為 UUID，重送同一個不會重複建立。","Private quick capture: { clientkey, fieldlist, rivals, rivalnumber, actionlist }, Hold'em only. Other fields are ignored when present; clientkey is a UUID, so resending the same one does not create a duplicate.",null),
					P("levelid","int",false,"計時器級別 id。","Timer level id.",{ ex: 3 }),
					P("ps","string",false,"備註。","Notes.",{ ex: "" }),
					P("note","string",false,"私人筆記。","Private note.",{ ex: "" }),
					P("blindlevel","string",false,"級別標籤。","Level label.",{ ex: "L3" })
				],
				response: [R("data.id","int","新建立的手牌 id。","The new hand id.",null)],
				errors: [ETOKEN,ERR("404","ERROR_table_not_found / ERROR_session_not_found","找不到牌桌或場次。","Table or session not found."),EREQ,EPERM]
			},
			{
				id: "editmyhandcard",method: "PUT",path: "/editmyhandcard/{handid}",title: { z: "編輯自家手牌",e: "Edit my hole cards" },
				desc: { z: "玩家於統一記錄模式下編輯自己的底牌。",e: "A player edits their own hole cards in unified-record mode." },
				auth: AUTHTOKEN,
				params: [pathparam("handid","手牌 id。","Hand id.",9001),P("handcard","object",true,"底牌。","Hole cards.",{ fields: [
					SUB("card1","string","第一張牌，例如 As。","First card, e.g. As."),
					SUB("card2","string","第二張牌，例如 Kd。","Second card, e.g. Kd.")
				],ex: { card1: "As",card2: "Kd" } }),P("note","string",false,"備註。","Notes.",{ ex: "" })],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_hand_not_found","找不到手牌。","Hand not found."),EREQ,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "edithand",method: "PUT",path: "/edithand/{handid}",title: { z: "編輯手牌",e: "Edit hand" },
				desc: { z: "更新手牌的備註、盲注、牌面與動作。該桌最新一手或 quickhand 帶 seatinglist 時會整手重寫，欄位與 /newhand 相同；較舊的手牌只更新下列不影響籌碼的欄位。手牌速記只有建立者能改。",e: "Update a hand's notes, blinds, board and actions. When the table's latest hand, or a quickhand, is sent with seatinglist, the whole hand is rewritten using the same fields as /newhand; older hands only update the fields below, which do not affect chips. Quick captures can only be edited by their creator." },
				auth: AUTHHANDEDIT,
				params: [
					pathparam("handid","手牌 id。","Hand id.",9001),
					P("quicknetchange","object",false,"quickhand 的座位淨增減對照；讀取與編輯會保留明確的零值。","Seat net-change map for quickhand; reads and edits preserve explicit zero values.",{ ex: { "1": 800,"2": -800,"3": 0 } }),
					P("ps","string",false,"備註。","Notes.",{ ex: "" }),
					P("note","string",false,"私人筆記。","Private note.",{ ex: "" }),
					P("blindlevel","string",false,"級別標籤。","Level label.",{ ex: "L3" }),
					P("smallblind","int",false,"小盲。","Small blind.",{ ex: 100 }),
					P("bigblind","int",false,"大盲。","Big blind.",{ ex: 200 }),
					P("ante","int",false,"前注。","Ante.",{ ex: 200 }),
					P("bigblindante","int",false,"大盲前注。","Big blind ante.",{ ex: 0 }),
					P("seatinglist","object[]",false,"帶此欄位代表整手重寫，其餘欄位同 /newhand。","Sending this rewrites the whole hand; the other fields are the same as /newhand.",null),
					P("quickcapture","object",false,"改寫手牌速記內容，格式同 /newhand。","Rewrites a quick capture; same shape as /newhand.",null),
					P("quickcapturereview","object",false,"手牌速記的復盤 { analysis, range, mental, lesson }，不可與 quickcapture 同時送。","Quick-capture review { analysis, range, mental, lesson }; cannot be sent together with quickcapture.",null),
					P("levelid","int",false,"計時器級別 id。","Timer level id.",{ ex: 3 }),
					P("handcard","object",false,"自家底牌 { card1, card2 }。","Own hole cards { card1, card2 }.",{ ex: { card1: "As",card2: "Kd" } }),
					P("boardcard","object",false,"公共牌 { flop, turn, river }。","Board { flop, turn, river }.",{ ex: { flop: ["Qs","Js","2c"],turn: "",river: "" } }),
					P("runlist","array",false,"run it twice 以上時各 board 的資料，每筆為 { board, winner, winnerprice }；winner / winnerprice 與最外層同樣以座位號為索引。不傳則視為單一 board，行為與之前完全相同。board 數不限。","Per-board data when running it twice or more. Each entry is { board, winner, winnerprice }; winner and winnerprice are seat-indexed like the top-level ones. Omit for a single board (unchanged behaviour). The number of boards is not capped.",{ ex: [{ board: { flop: ["Qs","Js","2c"],turn: "8d",river: "3h" },winner: [],winnerprice: [] }] }),
					P("actionsjson","object",false,"各街下注動作（JSON）。","Per-street betting actions (JSON).",{ ex: {} })
				],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_hand_not_found","找不到手牌。","Hand not found."),ERR("400","ERROR_request_data_not_found","request body 非合法 JSON。","Request body is not valid JSON."),ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("404","ERROR_table_not_found","找不到牌桌。","Table not found."),EPERM]
			},
			{
				id: "deletehand",method: "DELETE",path: "/deletehand/{handid}",title: { z: "刪除手牌",e: "Delete hand" },
				desc: { z: "軟刪除手牌及其座位與下注資料。一般手牌只允許刪除同桌最新一筆（quickhand 例外）；還原淘汰玩家時，原座位必須仍空著且未被鎖定。",e: "Soft-delete a hand and related seating/betting data. Only the latest table hand may be deleted (quickhand is exempt); restoring an eliminated player requires the original seat to remain empty and unlocked." },
				auth: AUTHHANDEDIT,params: [pathparam("handid","手牌 id。","Hand id.",9001)],
				response: dataok(),errors: [ETOKEN,ERR("404","ERROR_hand_not_found / ERROR_session_not_found","找不到手牌或場次。","Hand or session not found."),ERR("400","ERROR_only_latest_hand_deletable","只能刪除同桌最新一筆手牌。","Only the table's latest hand may be deleted."),ERR("500","ERROR_database_error","資料庫交易失敗。","Database transaction failed."),EPERM]
			},
			{
				id: "getbroadcasthandlist",method: "GET",path: "/getbroadcasthandlist/{sessionid}",title: { z: "轉播手牌列表",e: "Broadcast hand list" },
				desc: { z: "場外轉播用的唯讀手牌列表，新的在前。只限已開放轉播、開啟統一手牌紀錄、可關聯玩家的非私人主辦場次。會套用延遲、底牌遮罩或逐手放行，不含手牌速記。",e: "Read-only hand list for the public broadcast, newest first. Only for non-private hosted sessions with broadcast open, unified hand recording on and accounts linked. Applies the delay, hole-card masking or hand-by-hand release. Quick captures are excluded." },
				auth: AUTHOPEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [
					R("data","object[]","手牌陣列。","Array of hands.",handfields()),
					R("session","object","場次的轉播設定，與 data 同層。","The session's broadcast settings, next to data.",[
						SUB("id","int","場次 id。","Session id."),SUB("name","string","場次名稱。","Session name."),SUB("maxseat","int","每桌座位數。","Seats per table."),
						SUB("broadcastdelay","int","延遲分鐘數。","Delay in minutes."),SUB("broadcastshowcard","bool","是否顯示底牌。","Whether hole cards are shown."),SUB("broadcasth4h","bool","是否逐手放行。","Whether hands are released one by one."),
						SUB("chips","object[]","籌碼面額與顏色。","Chip denominations and colors.")
					])
				],
				errors: [ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),ERR("403","ERROR_no_permission","場次沒有開放公開轉播。","The session has no public broadcast.")]
			},
			{
				id: "getbroadcastcontrol",method: "GET",path: "/getbroadcastcontrol/{sessionid}",title: { z: "轉播控制狀態",e: "Broadcast control state" },
				desc: { z: "取得逐手放行的進度與各手牌狀態。",e: "Get the hand-by-hand release progress and the state of each hand." },
				auth: AUTHOWNERSTAFF,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [
					R("data.total / released / pending","int","總手數、已放行與待放行手數。","Total, released and pending hands.",null),
					R("data.h4h","bool","是否開啟逐手放行。","Whether hand-by-hand release is on.",null),
					R("data.nexthand","object","下一手待放行的手牌；沒有時為 null。","The next hand to release; null when there is none.",null),
					R("data.hands","object[]","各手牌的順序 order 與是否已放行 released。","Each hand with its order and released flag.",null)
				],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "broadcastrelease",method: "PUT",path: "/broadcastrelease/{sessionid}",title: { z: "放行轉播手牌",e: "Release broadcast hands" },
				desc: { z: "推進或退回已放行的手數，並通知觀眾端重新載入。",e: "Advance or step back the released count and tell viewers to reload." },
				auth: AUTHOWNERSTAFF,params: [pathparam("sessionid","場次 id。","Session id.",101),P("action","string",false,"advance 推進一手（預設）/ back 退回一手 / all 全部放行。","advance one hand (default) / back one hand / all.",{ ex: "advance" })],
				response: [R("data.released / total / pending","int","已放行、總手數與待放行手數。","Released, total and pending hands.",null)],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
			{
				id: "getsessionchips",method: "GET",path: "/getsessionchips/{sessionid}",title: { z: "場次籌碼面額",e: "Session chip denominations" },
				desc: { z: "取得場次的籌碼面額與顏色設定，供手牌回放上色使用。",e: "Get the session's chip denominations and colors, for coloring hand replay." },
				auth: AUTHTOKEN,params: [pathparam("sessionid","場次 id。","Session id.",101)],
				response: [R("data","object[]","籌碼設定陣列。","Array of chip settings.",chipfields())],
				errors: [ETOKEN,ERR("404","ERROR_session_not_found","找不到場次。","Session not found."),EPERM]
			},
		]
	},
	{
		key: "notification",
		title: { z: "通知中心",e: "Notifications" },
		desc: { z: "站內通知的列表、未讀數、已讀與刪除。",e: "List, unread count, mark-as-read and delete for in-app notifications." },
		endpoints: [
			{
				id: "getnotificationlist",method: "GET",path: "/getnotificationlist",title: { z: "通知列表",e: "Notification list" },
				desc: { z: "分頁查詢登入者的站內通知，可依標題／內容關鍵字過濾。",e: "Paginated query of the signed-in user's in-app notifications, filterable by title/message keyword." },
				auth: AUTHTOKEN,
				params: [
					queryparam("page","int","頁碼，預設 1。","Page number, default 1."),
					queryparam("limit","int","每頁筆數，預設 20，上限 200。","Page size, default 20, max 200."),
					queryparam("keyword","string","比對標題／內容。","Match against title/message.")
				],
				response: [
					R("data.list","object[]","通知陣列。","Array of notifications.",[
						SUB("id","int","通知 id。","Notification id."),
						SUB("userid","int","接收者使用者 id。","Recipient user id."),
						SUB("sessionid","int","關聯場次 id（可為 null）。","Related session id (nullable)."),
						SUB("type","string","通知類型。","Notification type."),
						SUB("title","string","標題。","Title."),
						SUB("message","string","內容。","Message body."),
						SUB("readed","bool","是否已讀。","Whether it has been read."),
						SUB("createtime","string","建立時間。","Creation time.")
					],"limit"),
					R("data.pagination","object","分頁資訊。","Pagination info.",[
						SUB("page","int","目前頁碼。","Current page."),
						SUB("limit","int","每頁筆數。","Page size."),
						SUB("total","int","總筆數。","Total count."),
						SUB("totalpages","int","總頁數。","Total pages."),
						SUB("hasprev","bool","是否有上一頁。","Whether a previous page exists."),
						SUB("hasnext","bool","是否有下一頁。","Whether a next page exists.")
					])
				],
				errors: [ETOKEN]
			},
			{
				id: "getnotificationunreadcount",method: "GET",path: "/getnotificationunreadcount",title: { z: "未讀通知數",e: "Unread notification count" },
				desc: { z: "取得登入者未讀通知數，供導覽列小紅點使用。",e: "Get the signed-in user's unread notification count, for a navbar badge." },
				auth: AUTHTOKEN,params: [],
				response: [R("data.unread","int","未讀通知數。","Unread notification count.",null)],
				errors: [ETOKEN]
			},
			{
				id: "readnotification",method: "PUT",path: "/readnotification/{notificationid}",title: { z: "標記已讀",e: "Mark as read" },
				desc: { z: "把單一通知標記為已讀。",e: "Mark a single notification as read." },
				auth: AUTHTOKEN,params: [pathparam("notificationid","通知 id。","Notification id.",1)],
				response: dataok(),errors: [ETOKEN]
			},
			{
				id: "readallnotification",method: "PUT",path: "/readallnotification",title: { z: "全部標記已讀",e: "Mark all as read" },
				desc: { z: "把登入者所有未讀通知標記為已讀。",e: "Mark all of the signed-in user's unread notifications as read." },
				auth: AUTHTOKEN,params: [],
				response: dataok(),errors: [ETOKEN]
			},
			{
				id: "deletenotification",method: "DELETE",path: "/deletenotification/{notificationid}",title: { z: "刪除通知",e: "Delete notification" },
				desc: { z: "軟刪除單一通知。",e: "Soft-delete a single notification." },
				auth: AUTHTOKEN,params: [pathparam("notificationid","通知 id。","Notification id.",1)],
				response: dataok(),errors: [ETOKEN]
			},
			{
				id: "getpushstatus",method: "GET",path: "/getpushstatus",title: { z: "裝置推播狀態",e: "Push status" },
				desc: { z: "取得推播是否可用、訂閱用公鑰，以及目前帳號已開啟推播的裝置數。",e: "Get push availability, the public key for subscribing, and how many devices this account has enabled." },
				auth: AUTHTOKEN,params: [],
				response: [
					R("data.available","bool","伺服器是否可以送出推播。","Whether the server can send push notifications.",null),
					R("data.publickey","string","瀏覽器訂閱時使用的 VAPID 公鑰。","The VAPID public key used by the browser to subscribe.",null),
					R("data.devicecount","int","已訂閱的裝置數。","Number of subscribed devices.",null)
				],
				errors: [ETOKEN]
			},
			{
				id: "savepushsubscription",method: "POST",path: "/savepushsubscription",title: { z: "開啟裝置推播",e: "Save push subscription" },
				desc: { z: "儲存瀏覽器產生的推播訂閱。同一個裝置重新訂閱時，舊的訂閱會失效。",e: "Save the push subscription created by the browser. Subscribing again on the same device replaces the old one." },
				auth: AUTHTOKEN,
				params: [
					P("endpoint","string",true,"瀏覽器提供的推播網址。","The push URL provided by the browser.",{ ex: "<push-endpoint>" }),
					P("keys","object",true,"瀏覽器提供的金鑰。","Keys provided by the browser.",{ fields: [SUB("p256dh","string","加密公鑰。","Encryption public key."),SUB("auth","string","驗證碼。","Auth secret.")],ex: { p256dh: "<p256dh>",auth: "<auth>" } })
				],
				response: dataok(),errors: [ETOKEN,ERR("400","ERROR_push_subscription_invalid","訂閱資料缺漏或網址不受支援。","Subscription data is missing or the URL is not supported.")]
			},
			{
				id: "deletepushsubscription",method: "DELETE",path: "/deletepushsubscription",title: { z: "關閉裝置推播",e: "Delete push subscription" },
				desc: { z: "移除自己這個裝置的推播訂閱。找不到時也回成功。",e: "Remove your subscription for this device. Succeeds even when none is found." },
				auth: AUTHTOKEN,params: [P("endpoint","string",true,"要移除的推播網址。","The push URL to remove.",{ ex: "<push-endpoint>" })],
				response: dataok(),errors: [ETOKEN]
			},
			{
				id: "testpushnotification",method: "POST",path: "/testpushnotification",title: { z: "測試推播",e: "Send test push" },
				desc: { z: "送一則測試推播到自己所有已開啟的裝置。",e: "Send a test push to all of your enabled devices." },
				auth: AUTHTOKEN,params: [],
				response: [R("data.sent","int","成功送出的裝置數。","Number of devices reached.",null)],
				errors: [ETOKEN,ERR("503","ERROR_push_send_failed","沒有任何裝置送達。","No device could be reached.")]
			}
		]
	},
	{
		key: "tool",
		title: { z: "撲克工具",e: "Poker Tools" },
		desc: { z: "勝率解算與攤牌贏家判定等開放運算端點。",e: "Open compute endpoints such as equity solving and showdown winner resolution." },
		endpoints: [
			{
				id: "equity",
				method: "POST",
				path: "/equity",
				title: { z: "勝率解算器",e: "Equity solver" },
				desc: { z: "輸入 2~15 手明確手牌、（可選的）公共牌與（可選的）燒牌/棄牌，回傳每一手的勝率、outs 與牌力狀態。支援德州撲克 (HE)、奧馬哈 (OM)、5 張奧馬哈 (O5)、奧馬哈高低 (O8)、5 張奧馬哈高低 / Big O (BO)、短牌 (SD，36 張牌)。高低分池的兩種牌型（O8、BO）回傳的 win / tie 語意不同，見下方說明。無需登入：Token 選填，未帶時走速率限制（同一 IP 每 60 秒最多 12 次，超限回 429），帶了有效 Token 則略過限流。",e: "Provide 2–15 known hands, an optional board and optional burn/muck (dead) cards to get each hand's equity, outs and status. Supports Hold'em (HE), Omaha (OM), 5-card Omaha (O5), Omaha Hi-Lo (O8), 5-card Omaha Hi-Lo / Big O (BO) and Short Deck (SD, 36 cards). For the two split-pot types (O8, BO) the meaning of win / tie differs — see the notes below. No login required: the token is optional — without one the call is rate limited (at most 12 per IP per 60 seconds, returning 429 when exceeded); a valid token skips the rate limit." },
				auth: AUTHOPEN,
				params: [
					P("gametype","string",true,"<code>HE</code> 德州（每手 2 張）、<code>OM</code> 奧馬哈（每手 4 張）、<code>O5</code> 5 張奧馬哈（每手 5 張）、<code>O8</code> 奧馬哈高低（每手 4 張、高低分池）、<code>BO</code> 5 張奧馬哈高低 Big O（每手 5 張、高低分池）、<code>SD</code> 短牌（每手 2 張、36 張牌、點數 6~A）。其餘值預設以 HE 處理。","<code>HE</code> Hold'em (2 cards each), <code>OM</code> Omaha (4 each), <code>O5</code> 5-card Omaha (5 each), <code>O8</code> Omaha Hi-Lo (4 each, split pot), <code>BO</code> 5-card Omaha Hi-Lo / Big O (5 each, split pot), <code>SD</code> Short Deck (2 each, 36-card deck, ranks 6~A). Other values default to HE.",{ ex: "HE" }),
					P("handlist","string[][]",true,"2~15 手，每手是牌字串陣列（HE/SD 2 張、OM/O8 4 張、O5/BO 5 張）。牌不可重複。亦相容舊欄位 <code>hands</code>。實際可解算手數仍受牌堆限制（手數 × 每手張數 + 公共牌 + 燒牌不得超過牌堆）。","2–15 hands, each an array of card strings (HE/SD 2, OM/O8 4, O5/BO 5). No duplicate cards. The legacy field <code>hands</code> is also accepted. The solvable hand count is still bounded by the deck (hands × cards-per-hand + board + dead must fit the deck).",{ ex: [["As","Ah"],["Ks","Kh"]] }),
					P("board","object",false,"公共牌物件，可空字串、可只填部分；合計最多 5 張。","The board object; values may be empty strings or partial; up to 5 cards total.",{ fields: [
						SUB("flop","string[]","翻牌 3 張，例如 [\"Qs\",\"Js\",\"2c\"]。","Flop, 3 cards, e.g. [\"Qs\",\"Js\",\"2c\"]."),
						SUB("turn","string","轉牌 1 張，可空字串。","Turn, 1 card, may be empty."),
						SUB("river","string","河牌 1 張，可空字串。","River, 1 card, may be empty.")
					],ex: { flop: ["Qs","Js","2c"],turn: "",river: "" } }),
					P("boardlist","object[]",false,"多次發牌時的 1～2 組公共牌，每組格式同 board；帶此欄位時忽略 board。","One or two boards for run-it-twice, each shaped like board; board is ignored when present.",null),
					P("rangelist","string[][][]",false,"以範圍計算：2～15 位玩家，每位是 1～1326 組底牌組合。帶此欄位時不需要 handlist，也不回傳 outs。","Range mode: 2–15 players, each a list of 1–1326 hole-card combos. handlist is not needed and outs are not returned.",null),
					P("dead","string[]",false,"燒牌 / 棄牌（dead cards）牌字串陣列，可空。這些牌會從牌堆移除，不會出現在任何一手的 outs，也會計入勝率計算。不可與手牌或公共牌重複。亦相容欄位 <code>deadlist</code>。","Burn / muck (dead) cards, an array of card strings, may be empty. These are removed from the deck, never appear in any hand's outs, and are accounted for in equity. Must not duplicate hand or board cards. The field <code>deadlist</code> is also accepted.",{ ex: ["5s","Jd"] })
				],
				notes: [
					{ title: { z: "牌字串格式",e: "Card-string format" },body: { z: "點數 <span class=\"font-mono text-emerald-300\">A K Q J T 9 8 7 6 5 4 3 2</span>（10 用 T）＋花色 <span class=\"font-mono text-emerald-300\">s h d c</span>，例如 As、Td、9h。短牌 (SD) 僅接受點數 6~A。",e: "Rank <span class=\"font-mono text-emerald-300\">A K Q J T 9 8 7 6 5 4 3 2</span> (10 is T) + suit <span class=\"font-mono text-emerald-300\">s h d c</span>, e.g. As, Td, 9h. Short Deck (SD) only accepts ranks 6~A." } },
					{ title: { z: "短牌 (SD) 牌力",e: "Short Deck (SD) ranking" },body: { z: "36 張牌（移除 2~5）。僅同花 &gt; 葫蘆有別於標準，其餘照標準（順子仍 &gt; 三條）；最小順子為 A-6-7-8-9。",e: "36-card deck (2~5 removed). Only flush &gt; full house differs from standard; otherwise standard (straight still &gt; trips); the lowest straight is A-6-7-8-9." } },
					{ title: { z: "高低分池（O8 / BO）",e: "Split pot (O8 / BO)" },body: { z: "底池拆成高牌與低牌兩半。低牌採 8-or-better：五張點數都 8 或更小（A 算 1）且不重複，同樣受奧馬哈「底牌剛好 2 張 + 公共牌剛好 3 張」限制，高低兩邊可各挑不同組合。沒有任何一家湊得出合格低牌時，整池歸高牌贏家。此時回傳的 <code>win</code> 是平均分池份額、<code>tie</code> 是通吃率；<code>bestcardlist</code> 只給高牌那五張，低牌那五張走 <code>lowcardlist</code>，低池贏家看 <code>lowwinnered</code>。",e: "The pot splits into a high half and a low half. The low uses 8-or-better: five distinct ranks all 8 or lower (A counts as 1), still subject to the Omaha rule of exactly 2 hole + 3 board cards, and the high and low may use different combinations. When nobody qualifies for low, the whole pot goes to the high winner. In this mode <code>win</code> is the average pot share and <code>tie</code> is the scoop rate; <code>bestcardlist</code> covers the high five only — the low five come back in <code>lowcardlist</code>, and low-pot winners are flagged by <code>lowwinnered</code>." } },
					{ title: { z: "燒牌 / 棄牌（dead）",e: "Burn / muck (dead)" },body: { z: "<code>dead</code> 內的牌會在計算前從牌堆移除：因此不會被當成任一手的 out（例如燒掉 <span class=\"font-mono text-emerald-300\">5s</span>，則所有手的 outs/chopoutlist 都不會出現 5s），剩餘牌的抽樣與精算也會排除它們，等同於把那幾張牌「拿出牌堆」。",e: "Cards in <code>dead</code> are removed from the deck before computing: they never count as an out for any hand (e.g. burning <span class=\"font-mono text-emerald-300\">5s</span> means 5s appears in no hand's outs/chopoutlist), and remaining-card sampling/enumeration excludes them — effectively pulling those cards out of the deck." } }
				],
				response: [
					R("data.results / data.resultlist","object[]","兩者內容相同，可擇一使用；每一手一個物件。","Identical content, use either; one object per hand.",[
						SUB("index","int","對應 request handlist 的索引（0 起算）。","Index into the request handlist (0-based)."),
						SUB("gametype","string","本次計算的遊戲類型。","The game type used."),
						SUB("win","float","獲勝勝率（0~100，兩位小數）。<b>高低分池（O8 / BO）時改為「平均分池份額」</b>——包含只拿一半底池的情況。","Win equity (0–100, two decimals). <b>For split-pot types (O8 / BO) this is the average share of the pot</b>, including halves."),
						SUB("tie","float","平手勝率（0~100）。敗率 = 100 − win − tie。<b>高低分池（O8 / BO）時改為「通吃率」</b>（高低兩半都拿下的比例），此時 win 與 tie 不互斥，兩者相加沒有意義。","Tie equity (0–100). Lose = 100 − win − tie. <b>For split-pot types (O8 / BO) this is the scoop rate</b> (taking both halves); win and tie are then not mutually exclusive and must not be summed."),
						SUB("outs / outlist","string[]","使該手成為「唯一最佳」的下一張牌。","Next cards that make this hand the sole best."),
						SUB("chopoutlist","string[]","使該手變成「並列最佳（打平）」的下一張牌。","Next cards that make this hand tie for best."),
						SUB("bested","bool","目前公共牌下是否為（並列）最佳高牌。","Whether it is the (tied) best high hand on the current board."),
						SUB("bestcardlist","string[]","目前最佳 5 張牌組合（公共牌 ≥3 張才有）。","The current best 5-card combo (only with board ≥3)."),
						SUB("lowwinnered","bool","是否為（並列）最佳合格低牌，即低池贏家。<b>僅高低分池（O8 / BO）且公共牌滿 5 張時才可能為 true</b>；其餘牌型、公共牌未發完、或這手湊不出合格低牌，一律 false。","Whether it is the (tied) best qualifying low, i.e. a low-pot winner. <b>Only ever true for split-pot types (O8 / BO) with a full 5-card board</b>; false for all other game types, incomplete boards, or hands with no qualifying low."),
						SUB("lowcardlist","string[]","該手的最佳合格低牌 5 張組合；<code>lowwinnered</code> 之外的手若湊得出合格低牌也會回傳，湊不出或非高低分池時為空陣列。","The hand's best qualifying low 5-card combo; also returned for hands that qualify for low without winning it. Empty array when the hand has no qualifying low or the type is not split-pot."),
						SUB("status","string","牌力狀態，見下方。","Hand status, see below.")
					],6)
				],
				statuslist: [
					{ name: "need_flop",desc: { z: "尚未發翻牌（公共牌少於 3 張）且無法判斷 out。",e: "Flop not dealt yet (board < 3) and outs cannot be determined." } },
					{ name: "ahead",desc: { z: "目前公共牌下已是唯一最佳手。",e: "Currently the sole best hand on the board." } },
					{ name: "win",desc: { z: "已鎖定獨贏（勝率 100%、無平手）。",e: "Locked to win (100% win, no tie)." } },
					{ name: "tie_only",desc: { z: "已確定只能平分（平手 100%）。",e: "Can only chop (100% tie)." } },
					{ name: "out",desc: { z: "落後但有單張 out 可超前（見 outs/outlist）。",e: "Behind but has single-card outs to take the lead (see outs/outlist)." } },
					{ name: "chop_out",desc: { z: "無超前 out，但有單張可打平（見 chopoutlist）。",e: "No outs to take the lead, but single cards can chop (see chopoutlist)." } },
					{ name: "runner_runner",desc: { z: "翻牌圈無單張 out，但有連續兩張（後門）可超前。",e: "No single-card out on the flop, but a backdoor (two running cards) can take the lead." } },
					{ name: "drawing_dead",desc: { z: "無任何牌可超前（聽死牌）。",e: "No card can take the lead (drawing dead)." } }
				],
				errors: [
					ERR("401","ERROR_token_not_found / ERROR_token_error","有帶 <code>Authorization</code> 但 Token 無效；完全不帶 Token 不會有此錯誤（視為匿名，改走限流）。","Sent an <code>Authorization</code> header but the token is invalid; omitting the header entirely does not trigger this — the call is treated as anonymous and rate limited instead."),
					ERR("400","ERROR_request_data_not_found","request body 非合法 JSON。","Request body is not valid JSON."),
					ERR("400","ERROR_request_data_type_error","手數不在 2~15、張數不符、牌重複（含與燒牌/棄牌重複）或運算失敗。","Hand count outside 2–15, wrong card count, duplicate cards (including against dead cards), or computation failed."),
					ERR("429","ERROR_too_many_requests","匿名（未帶 Token）呼叫時，同一 IP 60 秒內超過 12 次。帶有效 Token 則不受此限。","More than 12 anonymous (token-less) calls from the same IP within 60 seconds; calls with a valid token are exempt.")
				],
				requestexample: 'POST /backendapi/equity\nAuthorization: Bearer <token>   (選填 optional：帶了可略過限流 / skips the rate limit)\nContent-Type: application/json\n\n{\n  "gametype": "HE",\n  "handlist": [["As","Ah"], ["Ks","Kh"]],\n  "board": { "flop": ["Qs","Js","2c"], "turn": "", "river": "" },\n  "dead": ["5s","Jd"]\n}',
				responseexample: '{\n  "success": true,\n  "data": {\n    "resultlist": [\n      {\n        "index": 0, "gametype": "HE",\n        "win": 91.2, "tie": 0.0,\n        "outs": [], "outlist": [], "chopoutlist": [],\n        "bested": true, "bestcardlist": ["As","Ah","Qs","Js","2c"],\n        "lowwinnered": false, "lowcardlist": [],\n        "status": "ahead"\n      },\n      {\n        "index": 1, "gametype": "HE",\n        "win": 8.8, "tie": 0.0,\n        "outs": ["Ks","Kc","Kd","Th","Td"],\n        "chopoutlist": [], "bested": false,\n        "bestcardlist": ["Ks","Kh","Qs","Js","2c"],\n        "status": "out"\n      }\n    ],\n    "results": [ "...與 resultlist 相同..." ]\n  }\n}'
			},
			{
				id: "solvehandwinner",method: "POST",path: "/solvehandwinner",title: { z: "攤牌贏家判定",e: "Showdown winner" },
				desc: { z: "依公共牌與各座位攤牌的底牌，計算贏家座位。需至少 3 張公共牌。",e: "Compute the winning seat(s) from the board and each seat's shown hole cards. At least 3 board cards are required." },
				auth: AUTHTOKEN,
				params: [
					P("boardcard","object",true,"公共牌（≥3 張）。","The board (≥3 cards).",{ fields: [
						SUB("flop","string[]","翻牌 3 張，例如 [\"Ah\",\"Kd\",\"7s\"]。","Flop, 3 cards, e.g. [\"Ah\",\"Kd\",\"7s\"]."),
						SUB("turn","string","轉牌 1 張，可空字串。","Turn, 1 card, may be empty."),
						SUB("river","string","河牌 1 張，可空字串。","River, 1 card, may be empty.")
					],ex: { flop: ["Ah","Kd","7s"],turn: "2c",river: "9h" } }),
					P("handcard","object",false,"自家底牌（Hold em 2 張；Omaha 用 card1~card4；Omaha5 用 card1~card5）。","Own hole cards (Holdem 2; Omaha card1-card4; Omaha5 card1-card5).",{ fields: [
						SUB("card1","string","第一張牌，例如 As。","First card, e.g. As."),
						SUB("card2","string","第二張牌，例如 Kc。","Second card, e.g. Kc."),
						SUB("card3","string","第三張牌（Omaha 起）。","Third card (Omaha and up)."),
						SUB("card4","string","第四張牌（Omaha 起）。","Fourth card (Omaha and up).")
					],ex: { card1: "As",card2: "Kc" } }),
					P("selfseating","int",false,"自家座位號。","Own seat number.",{ ex: 5 }),
					P("showdowndata","object",false,"各座位攤牌資料；以座位號為鍵（shown 為 true 才計入）。","Per-seat showdown data, keyed by seat number (only counted when shown is true).",{ fields: [
						R("<座位號>","object","以座位號為鍵的攤牌物件。","Showdown object keyed by seat number.",[SUB("card1","string","第一張牌。","First card."),SUB("card2","string","第二張牌。","Second card."),SUB("card3","string","第三張牌（Omaha 起）。","Third card (Omaha and up)."),SUB("card4","string","第四張牌（Omaha 起）。","Fourth card (Omaha and up)."),SUB("shown","bool","是否亮牌（true 才計入）。","Whether shown (only counted when true).")])
					],ex: { "1": { card1: "Qh",card2: "Qc",shown: true },"3": { card1: "Ad",card2: "Kh",shown: true } } })
				],
				response: [
					R("data.winners","int[]","贏家座位號陣列（可能多人平分）。","Winning seat numbers (multiple seats may chop).",null),
					R("data.results","object[]","各座位的牌力分數與底牌。","Per-seat hand score and hole cards.",[
						SUB("seatno","int","座位號。","Seat number."),
						SUB("score","int","牌力分數（越大越強）。","Hand score (higher is stronger)."),
						SUB("handname","string","牌型名稱，例如 Two Pair。","Hand name, e.g. Two Pair."),
						SUB("cards","string[]","用於比牌的底牌。","Hole cards used for comparison.")
					])
				],
				errors: [ETOKEN,ERR("400","ERROR_request_data_not_found / ERROR_request_data_type_error","資料缺失或運算失敗。","Data missing or computation failed.")]
			},
			{
				id: "solvepreflopspot",method: "POST",path: "/solvepreflopspot",title: { z: "翻牌前自訂尺寸節點解算",e: "Preflop custom-size spot solver" },
				desc: { z: "建議範圍參考的行動線打了非標準加注尺寸時，現場求解「面對這一注的人 vs 下注者」的兩人子賽局：面對者棄牌／跟注／全下，面對者全下後下注者棄牌／跟注。用 169 類起手牌勝率矩陣與翻後實現率模型，不計牌的阻擋效應。無需登入，與 /solveflop 共用速率限制。",e: "When the range tool's action line uses a non-standard raise size, solves the heads-up subgame between the player facing the bet and the bettor: fold/call/all-in for the responder, then fold/call for the bettor. Uses the 169-class equity matrix and the postflop realization model, without card removal. No login required; shares the /solveflop rate limit." },
				auth: AUTHOPEN,
				params: [
					P("dead","number",false,"雙方以外已在底池的籌碼（BB）。","Chips already in the pot from other players (BB).",{ ex: 1.5 }),
					P("herocommitted","number",false,"面對者已投入（BB）。","Chips the responder has already put in (BB).",{ ex: 3 }),
					P("villainbet","number",true,"下注者總共下到多少（BB），須大於 herocommitted。","The bettor's total bet (BB); must exceed herocommitted.",{ ex: 100 }),
					P("stack","number",false,"有效籌碼（BB），預設 100。","Effective stack (BB), default 100.",{ ex: 100 }),
					P("heroip","bool",false,"面對者翻後是否有位置。","Whether the responder is in position postflop.",{ ex: false }),
					P("herorange","object",false,"面對者範圍 {手牌: 0~1 權重}，省略＝全範圍。","Responder range {hand: weight 0–1}; omitted means every hand.",{ ex: { "AA": 1,"AKs": 0.5 } }),
					P("villainrange","object",false,"下注者範圍 {手牌: 權重}，省略＝全範圍。","Bettor range {hand: weight}; omitted means every hand.",{ ex: { "AA": 1,"KK": 1 } }),
					P("villainwidth","number",false,"大於 0 時忽略 villainrange，改用依勝率排序的前 N% 牌。","When above 0, ignores villainrange and uses the top N% of hands by equity.",{ ex: 15 })
				],
				response: [
					R("data.raise / call","string[]","主要動作為全下／跟注的手牌（頻率最高的動作）。","Hands whose main action is all-in / call.",null),
					R("data.frequencymap","object","面對者每類手牌的 fold / call / raise 百分比（raise＝全下）。","Responder fold / call / raise percentages per hand class (raise means all-in).",null),
					R("data.villaincall","object","面對全下時下注者每類手牌的跟注百分比。","Bettor call percentage per hand class when facing the all-in.",null),
					R("data.villaincombo / villainpercent","number","實際採用的下注者範圍 combo 數與佔 1326 的比例。","Combo count of the bettor range used, and its share of 1326.",null),
					R("data.allin","bool","下注者這一注是否已全下。","Whether the bet is already all-in.",null),
					R("data.iteration","int","迭代次數。","Iterations run.",null)
				],
				errors: [ERR("400","ERROR_request_data_type_error","參數缺漏或格式不符。","A parameter is missing or invalid."),ERR("429","ERROR_too_many_requests","呼叫太頻繁，請稍後再試。","Too many requests. Try again later.")]
			},
			{
				id: "solveflop",method: "POST",path: "/solveflop",title: { z: "翻牌 GTO 解算器",e: "Flop GTO solver" },
				desc: { z: "輸入翻牌（3 張公共牌）與雙方範圍，以 CFR 近似計算 OOP／IP 的 GTO 策略與 EV。為控制運算量，雙方各最多 1000 個 combo、下注尺寸最多 4 檔、迭代次數夾在 100~1500。無需登入，但與 /solvenextstreet 共用速率限制：同一 IP 每 60 秒最多 6 次求解，超限回 429。",e: "Provide a flop (3 board cards) and both ranges to approximate GTO strategies and EV for OOP/IP via CFR. To bound compute, each side is capped at 1000 combos, bet sizes at 4 tiers, and iterations clamped to 100–1500. No login required, but rate limited (shared with /solvenextstreet): at most 6 solves per IP per 60 seconds, returning 429 when exceeded." },
				auth: AUTHOPEN,
				params: [
					P("board","string[]",true,"翻牌 3 張，不可重複，例如 [\"As\",\"Kd\",\"7c\"]。","Flop, 3 distinct cards, e.g. [\"As\",\"Kd\",\"7c\"].",{ ex: ["As","Kd","7c"] }),
					P("ooprange","string",true,"OOP（先行動方）範圍字串，例如 \"AA-QQ,AKs\"。","OOP (out-of-position) range string, e.g. \"AA-QQ,AKs\".",{ ex: "AA-QQ,AKs,AQs" }),
					P("iprange","string",true,"IP（後行動方）範圍字串。","IP (in-position) range string.",{ ex: "JJ-99,AJs,KQs" }),
					P("pot","number",false,"底池大小，預設 10。","Pot size, default 10.",{ ex: 10 }),
					P("stack","number",false,"有效籌碼，預設為 pot×10（SPR 10）。","Effective stack, default pot×10 (SPR 10).",{ ex: 100 }),
					P("betsizes","number[]",false,"下注尺寸（佔底池比例），最多 4 檔；相容舊欄位 betsize。預設 [0.66]。","Bet sizes as pot fractions, up to 4 tiers; the legacy field betsize is accepted. Default [0.66].",{ ex: [0.33,0.66,1] }),
					P("raise","bool",false,"是否允許一次加注，預設 true。","Whether one raise is allowed, default true.",{ ex: true }),
					P("raisemult","number",false,"加注倍數，預設 3.0。","Raise multiplier, default 3.0.",{ ex: 3 }),
					P("iters","int",false,"CFR 迭代次數，夾在 100~1500，預設 600。","CFR iterations, clamped to 100–1500, default 600.",{ ex: 600 }),
					P("shortdeck","bool",false,"是否為短牌（36 張）。","Whether to use a short deck (36 cards).",{ ex: false }),
					P("oopweight / ipweight","object",false,"翻前帶下來的起始頻率，例如 {\"55\": 0.4}；帶了之後沒列出的牌視為 0。","Starting frequencies carried from preflop, e.g. {\"55\": 0.4}; hands not listed count as 0.",null),
					P("thirdranges","string[]",false,"其他還在底池的玩家範圍，最多 7 家；帶此欄位時為多人近似解。","Ranges of other players still in the pot, up to 7; this gives an approximate multiway solution.",null)
				],
				response: [
					R("data.board","string[]","回傳實際使用的翻牌。","The flop actually used.",null),
					R("data.pot / stack","number","底池與有效籌碼。","Pot and effective stack.",null),
					R("data.betsizes","number[]","實際採用的下注尺寸檔位。","The bet-size tiers actually used.",null),
					R("data.raise","bool","是否允許加注。","Whether raising is allowed.",null),
					R("data.iters","int","實際迭代次數。","Iterations actually run.",null),
					R("data.oopcombos / ipcombos","int","雙方範圍展開後的 combo 數。","Combo counts after expanding each range.",null),
					R("data.evoop / evip","number","OOP／IP 的期望值（以底池為單位）。","Expected value for OOP/IP (in pot units).",null),
					R("data.nodes","object","各決策節點的策略；以節點名稱為鍵。","Per-node strategies, keyed by node name.",[
						SUB("player","string","行動方：OOP / IP。","Acting player: OOP / IP."),
						SUB("actions","string[]","該節點可用動作。","Available actions at the node."),
						SUB("cells","object","各起手組合的動作頻率彙整。","Aggregated action frequencies per starting combo."),
						SUB("ev","object","各起手組合的動作 EV 彙整。","Aggregated action EV per starting combo.")
					])
				],
				errors: [ERR("400","ERROR_request_data_not_found","request body 非合法 JSON。","Request body is not valid JSON."),ERR("400","ERROR_request_data_type_error","翻牌張數／牌面不合法，或範圍為空、超過 1000 combo、下注尺寸不合法等。","Invalid flop cards, an empty range, over 1000 combos, or invalid bet sizes, etc."),ERR("429","ERROR_too_many_requests","同一 IP 60 秒內超過 6 次求解（與 /solvenextstreet 共用額度）。","More than 6 solves from the same IP within 60 seconds (quota shared with /solvenextstreet).")]
			},
			{
				id: "solvenextstreet",method: "POST",path: "/solvenextstreet",title: { z: "轉牌／河牌現場求解",e: "Turn/river live solve" },
				desc: { z: "承接前一街（3 或 4 張公共牌）的路徑走法，以到達機率為起點，針對使用者實際點出的下一張牌現場重新求解一次（不會把所有可能的下一張牌都算完）。無需登入，但與 /solveflop 共用速率限制：同一 IP 每 60 秒最多 6 次求解，超限回 429。",e: "Continues from the previous street's action path (3 or 4 board cards), using the reach probabilities as a starting point to re-solve live for the specific next card the user picked (does not exhaustively solve every possible next card). No login required, but rate limited (shared with /solveflop): at most 6 solves per IP per 60 seconds, returning 429 when exceeded." },
				auth: AUTHOPEN,
				params: [
					P("board","string[]",true,"前一街的公共牌，3（翻牌）或 4（轉牌）張，不可重複。","The previous street's board, 3 (flop) or 4 (turn) distinct cards.",{ ex: ["As","Kd","7c"] }),
					P("newcard","string",true,"使用者點出的下一張牌，不可與 board 重複。","The next card the user picked; must not duplicate board.",{ ex: "2h" }),
					P("ooprange","string",true,"OOP（先行動方）範圍字串。","OOP (out-of-position) range string.",{ ex: "AA-QQ,AKs,AQs" }),
					P("iprange","string",true,"IP（後行動方）範圍字串。","IP (in-position) range string.",{ ex: "JJ-99,AJs,KQs" }),
					P("path","string[]",true,"前一街走到終局的動作路徑（例如 [\"check\",\"bet66\",\"call\"]），用來還原到達機率。","The action path to the previous street's terminal node (e.g. [\"check\",\"bet66\",\"call\"]), used to recover reach probabilities.",{ ex: ["check","bet66","call"] }),
					P("pot","number",false,"前一街開局底池，預設 10。","Pot at the start of the previous street, default 10.",{ ex: 10 }),
					P("stack","number",false,"有效籌碼，預設為 pot×10（SPR 10）。","Effective stack, default pot×10 (SPR 10).",{ ex: 100 }),
					P("betsizes","number[]",false,"下注尺寸（佔底池比例），最多 4 檔；相容舊欄位 betsize。預設 [0.66]。","Bet sizes as pot fractions, up to 4 tiers; the legacy field betsize is accepted. Default [0.66].",{ ex: [0.33,0.66,1] }),
					P("raise","bool",false,"是否允許一次加注，預設 true。","Whether one raise is allowed, default true.",{ ex: true }),
					P("raisemult","number",false,"加注倍數，預設 3.0。","Raise multiplier, default 3.0.",{ ex: 3 }),
					P("iters","int",false,"CFR 迭代次數，夾在 100~1500，預設 600。","CFR iterations, clamped to 100–1500, default 600.",{ ex: 600 }),
					P("shortdeck","bool",false,"是否為短牌（36 張牌）模式。","Whether short-deck (36-card) mode is used.",{ ex: false }),
					P("oopweight / ipweight","object",false,"前一街帶下來的權重，例如 {\"AsKs\": 0.4}；沒帶時全部為 1。","Weights carried from the previous street, e.g. {\"AsKs\": 0.4}; all 1 when omitted.",null)
				],
				response: [
					R("data.board","string[]","加上 newcard 後的新公共牌。","The new board after adding newcard.",null),
					R("data.pot / stack","number","新一街的底池與有效籌碼。","Pot and effective stack for the new street.",null),
					R("data.betsizes","number[]","實際採用的下注尺寸檔位。","The bet-size tiers actually used.",null),
					R("data.raise","bool","是否允許加注。","Whether raising is allowed.",null),
					R("data.iters","int","實際迭代次數。","Iterations actually run.",null),
					R("data.oopcombos / ipcombos","int","雙方範圍展開後的 combo 數（已排除與新公共牌衝突者）。","Combo counts after expanding each range (cards conflicting with the new board removed).",null),
					R("data.evoop / evip","number","OOP／IP 的期望值（以底池為單位）。","Expected value for OOP/IP (in pot units).",null),
					R("data.ooprange / iprange","string","原始範圍字串（供下一次呼叫延續）。","The original range strings (for chaining into the next call).",null),
					R("data.nodes","object","各決策節點的策略；以節點名稱為鍵。","Per-node strategies, keyed by node name.",[
						SUB("player","string","行動方：OOP / IP。","Acting player: OOP / IP."),
						SUB("actions","string[]","該節點可用動作。","Available actions at the node."),
						SUB("cells","object","各起手組合的動作頻率彙整。","Aggregated action frequencies per starting combo."),
						SUB("ev","object","各起手組合的動作 EV 彙整。","Aggregated action EV per starting combo.")
					])
				],
				errors: [ERR("400","ERROR_request_data_not_found","request body 非合法 JSON。","Request body is not valid JSON."),ERR("400","ERROR_request_data_type_error","公共牌／新牌不合法、路徑無法還原到達機率、範圍為空或超過 1000 combo 等。","Invalid board/new card, the path fails to recover reach probabilities, an empty range, or over 1000 combos, etc."),ERR("429","ERROR_too_many_requests","同一 IP 60 秒內超過 6 次求解（與 /solveflop 共用額度）。","More than 6 solves from the same IP within 60 seconds (quota shared with /solveflop).")]
			},
			{
				id: "solvemultiway",method: "POST",path: "/solvemultiway",title: { z: "多人翻後求解",e: "Multiway postflop solve" },
				desc: { z: "2～6 人進到翻後時的單一條街求解，每位玩家都輪流決策（過牌、下注、跟注、蓋牌、一次加注）。各家手牌依牌力分組後做近似 CFR，所以同一組的牌打法相同，三人以上是近似解。下一條街由呼叫端把各家沿路的頻率乘進 weight 再呼叫一次。無需登入，與 /solveflop 共用速率限制：同一 IP 每 60 秒最多 6 次求解，超限回 429。",e: "Solves one street when 2–6 players see the flop; every player acts (check, bet, call, fold, one raise). Hands are bucketed by strength and solved with approximate CFR, so hands in one bucket play alike and 3+ way results are approximate. For the next street the caller multiplies each player's path frequencies into weight and calls again. No login required; rate limited together with /solveflop: at most 6 solves per IP per 60 seconds, returning 429 when exceeded." },
				auth: AUTHOPEN,
				params: [
					P("board","string[]",true,"公共牌，3～5 張，不可重複。","Board cards, 3–5 distinct cards.",{ ex: ["Ah","6s","2c"] }),
					P("players","object[]",true,"翻後行動順序的玩家（2～6 位）：seat 位置名、range 範圍字串、weight 權重（169 格或 combo 為鍵，0～1，可省略）。","Players in postflop order (2–6): seat name, range string, and optional weight keyed by hand class or combo (0–1).",{ ex: [{ "seat": "BB","range": "22+,A2s+" },{ "seat": "UTG","range": "77+,ATs+" },{ "seat": "BTN","range": "22+,A9s+" }] }),
					P("pot","number",true,"這條街開始時的底池（BB）。","Pot at the start of this street (BB).",{ ex: 6.5 }),
					P("stack","number",false,"有效籌碼，預設 pot×10。","Effective stack, default pot×10.",{ ex: 98 }),
					P("betsizes","number[]",false,"下注尺寸（佔底池比例），最多 3 檔，預設 [0.66]。","Bet sizes as pot fractions, up to 3 tiers, default [0.66].",{ ex: [0.33,0.66] }),
					P("raise","bool",false,"是否允許一次加注（3 倍），預設 true。","Whether one 3x raise is allowed, default true.",{ ex: true }),
					P("iters","int",false,"CFR 迭代次數，夾在 50～600，預設 300；另有 45 秒時間上限。","CFR iterations, clamped to 50–600, default 300; also capped at 45 seconds.",{ ex: 300 })
				],
				response: [
					R("data.multiway","bool","固定為 true。","Always true.",null),
					R("data.root","string","起始節點名稱。","Name of the root node.",null),
					R("data.seats","string[]","玩家位置（翻後行動順序）。","Player seats in postflop order.",null),
					R("data.iters / bucket / sample","int","實際迭代次數、每人分組數、有效抽樣數。","Iterations run, buckets per player, and valid samples.",null),
					R("data.startweight","object","各位置每個 combo 的起始權重（給下一條街相乘用）。","Starting weight of each combo per seat (for chaining to the next street).",null),
					R("data.nodes","object","各決策節點；以節點名稱為鍵。","Decision nodes keyed by name.",[
						SUB("seat","string","行動的位置。","Seat to act."),
						SUB("actions","string[]","可用動作。","Available actions."),
						SUB("children","object","每個動作的去向：to 為下一個節點名；終局時 to 為 null，並附 pot、stack、active（剩下的位置）。","Where each action leads: to is the next node name; at a terminal to is null with pot, stack and active (remaining seats)."),
						SUB("cells / ev","object","各起手牌的動作頻率與 EV 彙整。","Aggregated action frequency and EV per hand class."),
						SUB("combos","object","每個 combo 的動作頻率。","Action frequency per combo.")
					])
				],
				errors: [ERR("400","ERROR_request_data_not_found","request body 非合法 JSON。","Request body is not valid JSON."),ERR("400","ERROR_request_data_type_error","公共牌不合法、玩家數不在 2～6、範圍為空或下注尺寸不合法。","Invalid board, player count outside 2–6, an empty range, or invalid bet sizes."),ERR("429","ERROR_too_many_requests","同一 IP 60 秒內超過 6 次求解。","More than 6 solves from the same IP within 60 seconds.")]
			},
			{
				id: "queuepreflopsolve",method: "POST",path: "/queuepreflopsolve",title: { z: "排入翻前多街試算",e: "Queue a multi-street preflop solve" },
				desc: { z: "輸入 2–9 位玩家的半盲籌碼向量，建立翻前至河牌的背景試算。固定使用三個種子；工作與檢查點保存在測試機。相同模型版本、籌碼向量及求解設定會共用快取。",e: "Submit a half-blind stack vector for 2–9 players to run a background preflop-to-river solve. Three fixed seeds are used; jobs and checkpoints persist on the test server. Identical model versions, stack vectors and solve settings share a cache." },
				auth: AUTHOPEN,
				params: [
					P("stacklist","number[]",true,"依翻前座位順序排列的有效籌碼，需 2–9 個值，範圍 1–300 bb、間距 0.5 bb。九人桌順序為 UTG、UTG1、MP、LJ、HJ、CO、BTN、SB、BB。","Effective stacks in preflop seat order: 2–9 values from 1–300 bb in 0.5 bb increments. Nine-player order is UTG, UTG1, MP, LJ, HJ, CO, BTN, SB, BB.",{ ex: [30,25,35,20,40,22,32,19,28] }),
					P("iterationsperseed","int",false,"每個固定種子的迭代數，100–50,000，預設 1,000。","Iterations per fixed seed, 100–50,000; defaults to 1,000.",{ ex: 1000 }),
					P("abstraction","string",false,"翻後牌面策略鍵：exact 或 coarse，預設 exact。","Postflop card-state key: exact or coarse; defaults to exact.",{ ex: "exact" }),P("matchup","string",false,"只限 2 位玩家：後位 3-bet 對前位開池，例如 COvUTG。","Two players only: a later-position 3-bettor versus an earlier-position opener, e.g. COvUTG.",{ ex: "COvUTG" })
				],
				response: [
					R("data.jobid","string","可供狀態查詢的工作 id。","Job id for status lookup.",null),
					R("data.state","string","queued、running 或 complete。","queued, running or complete.",null),
					R("data.progresspercent","int","工作進度百分比。","Job progress percentage.",null),
					R("data.cachehit","bool","是否命中相同設定的結果快取。","Whether a result cache for the same settings was used.",null)
				],
				errors: [ERR("400","ERROR_request_data_type_error","籌碼向量、迭代數或牌面抽象設定不合法。","Invalid stack vector, iteration count or card abstraction."),ERR("429","ERROR_too_many_requests","每 IP 佇列上限或全站待處理工作上限已滿。","Per-IP quota or the global pending-job limit has been reached.")]
			},
			{
				"id": "cancelpreflopsolve","method": "POST","path": "/cancelpreflopsolve/{jobid}","title": { "z": "停止翻前多街試算","e": "Cancel a multi-street preflop solve" },
				"desc": { "z": "排隊中的工作會立即停止；執行中的工作會在最多 32 次迭代或評估樣本內檢查停止要求，保留已提交檢查點但不產生完成範圍。只接受建立工作時相同來源 IP。","e": "Queued jobs stop immediately. Running jobs check the request within at most 32 iterations or evaluation samples; committed checkpoints are retained, but no completed ranges are produced. Only the source IP that created the job can cancel it." },
				"auth": AUTHOPEN,"params": [pathparam("jobid","工作 id。","Job id.",32)],
				"response": [
					R("data.state","string","工作狀態；立即停止時為 cancelled，執行中的工作會先回傳 running。","Job state; cancelled when stopped immediately, or running while the worker reaches a safe point.",null),
					R("data.cancelrequested","bool","是否已收到停止要求。","Whether a stop request has been accepted.",null)
				],
				"errors": [ERR("400","ERROR_request_data_type_error","工作已完成或已失敗，不能取消。","The job is complete or failed and cannot be cancelled."),ERR("404","ERROR_request_data_not_found","工作 id 不存在或來源 IP 不符。","The job id does not exist or the source IP does not match.")]
			},
			{
				id: "getpreflopsolve",method: "GET",path: "/getpreflopsolve/{jobid}",title: { z: "查詢翻前多街試算",e: "Get multi-street preflop solve" },
				desc: { z: "查詢背景工作狀態；完成時先回傳各位置與共同決策情境索引。可同時帶 playerindex 與 contextindex 載入單一情境的混合頻率。品質門檻未全數通過的結果維持未驗證。","e": "Read background-job status. Completed jobs first return positions and shared decision-context indexes. Pass playerindex and contextindex together to load one context's mixed frequencies. Results remain unverified until every quality gate passes." },
				auth: AUTHOPEN,params: [pathparam("jobid","工作 id。","Job id.",32),queryparam("playerindex","int","選填；與 contextindex 一起帶入，指定位置索引。","Optional; pass with contextindex to select a seat index."),queryparam("contextindex","int","選填；與 playerindex 一起帶入，指定該位置的決策情境索引。","Optional; pass with playerindex to select a decision context.")],
				response: [
					R("data.state","string","工作狀態：queued、running、complete 或 failed。","Job state: queued, running, complete or failed.",null),
					R("data.progresspercent","int","工作進度百分比。","Job progress percentage.",null),
					R("data.result.positionlist","object[]","各位置摘要與共同決策情境索引。","Per-position summary and shared decision-context indexes.",[
						SUB("playerindex","int","座位索引。","Seat index."),
						SUB("position","string","位置名稱。","Position name."),
						SUB("contextlist","object[]","決策情境索引及其前序行動。","Decision-context indexes and their public action histories.")
					]),
					R("data.selectedcontext","object","帶 playerindex 與 contextindex 時回傳單一情境的混合頻率。","One decision context's mixed frequencies when playerindex and contextindex are supplied.",[
						SUB("position","string","位置名稱。","Position name."),
						SUB("frequencymap","object","169 種起手牌對應各動作頻率。","Action frequencies for each of the 169 starting-hand classes.")
					]),
					R("data.result.quality","object","頻率穩定度、偏離收益與 EV 區間門檻；未量測的門檻不會視為通過。","Frequency stability, deviation EV and EV interval gates; unmeasured gates do not pass.",null)
				],
				errors: [ERR("404","ERROR_request_data_not_found","工作 id 不存在或結果檔無法讀取。","The job id does not exist or its result file cannot be read.")]
			},
			{
				"id": "resumepreflopsolve","method": "POST","path": "/resumepreflopsolve/{jobid}","title": { "z": "續跑翻前多街試算","e": "Resume a multi-street preflop solve" },
				"desc": { "z": "從同一工作 id 最近一次已提交的 SQLite 檢查點續跑。只接受原來源 IP 的資源上限失敗工作；最多續跑三次，並遵守每 IP 活躍工作與全域佇列上限。","e": "Resume from the latest committed SQLite checkpoint under the same job id. Only resource-limited jobs from the same source IP are accepted; limited to three resumes and subject to per-IP active-job and global queue limits." },
				"auth": AUTHOPEN,"params": [pathparam("jobid","工作 id。","Job id.",32)],
				"response": [
					R("data.jobid","string","沿用原工作 id。","The original job id is reused.",null),
					R("data.state","string","工作狀態；成功排入時為 queued。","Job state; queued when successfully enqueued.",null),
					R("data.currentiteration","int","目前種子的已保存迭代進度。","Saved iteration progress for the current seed.",null)
				],
				"errors": [ERR("400","ERROR_request_data_type_error","工作不是可續跑的資源限制失敗工作，或尚無已保存檢查點。","The job is not a resumable resource-limited failure or has no saved checkpoint."),ERR("404","ERROR_request_data_not_found","工作 id 不存在或來源 IP 不符。","The job id does not exist or the source IP does not match."),ERR("429","ERROR_too_many_requests","續跑次數、每 IP 活躍工作或全域佇列上限已滿。","Resume attempts, per-IP active jobs or the global queue limit has been reached.")]
			}
		]
	}
]

function methodbadgeclass(method){
	if(method=="GET"){
		return "bg-sky-600"
	}
	if(method=="DELETE"){
		return "bg-red-600"
	}
	if(method=="PUT"){
		return "bg-amber-600"
	}
	return "bg-emerald-600"
}

// ===== 範例輸入／輸出自動產生 =====
function samplefortype(type){
	type=String(type||"")
	if(type=="int"){
		return 123
	}
	if(type=="float"){
		return 12.5
	}
	if(type=="bool"){
		return true
	}
	if(type=="int[]"){
		return [1,2,3]
	}
	if(type=="string[]"){
		return ["..."]
	}
	if(type=="string[][]"){
		return [["..."]]
	}
	if(type=="object"){
		return {}
	}
	if(type=="object[]"){
		return [{}]
	}
	if(type=="array"){
		return []
	}
	if(type=="mixed"){
		return "..."
	}
	return "string"
}

function firstname(name){
	return String(name).split(" / ")[0].split(" ")[0].trim()
}

function sampleforfield(row){
	if(row["ex"]!=undefined){
		return row["ex"]
	}
	if(row["fields"]&&row["fields"].length){
		let obj={}
		for(let i=0;i<row["fields"].length;i=i+1){
			let f=row["fields"][i]
			obj[firstname(f["name"])]=sampleforfield(f)
		}
		if(String(row["type"]).indexOf("[]")>=0){
			return [obj]
		}
		return obj
	}
	return samplefortype(row["type"])
}

function setnested(root,dotted,value){
	let parts=dotted.split(".")
	let node=root
	for(let i=0;i<parts.length;i=i+1){
		let key=firstname(parts[i])
		if(i==parts.length-1){
			node[key]=value
		}else{
			if(node[key]==null||typeof node[key]!="object"){
				node[key]={}
			}
			node=node[key]
		}
	}
}

function buildrequestexample(endpoint){
	if(endpoint["requestexample"]){
		return endpoint["requestexample"]
	}
	let params=endpoint["params"]||[]
	let path=endpoint["path"]
	for(let i=0;i<params.length;i=i+1){
		if(params[i]["loc"]=="path"){
			let val="123"
			if(params[i]["ex"]!=undefined){
				val=params[i]["ex"]
			}
			path=path.replace("{"+params[i]["name"]+"}",val)
		}
	}
	let qparts=[]
	for(let i=0;i<params.length;i=i+1){
		if(params[i]["loc"]=="query"&&qparts.length<3){
			qparts.push(firstname(params[i]["name"])+"="+encodeURIComponent(samplefortype(params[i]["type"])))
		}
	}
	let query=(function(){if(qparts.length){return ("?"+qparts.join("&"))}return ""})()
	let lines=[endpoint["method"]+" /backendapi"+path+query]
	let body={}
	let hasbody=false
	for(let i=0;i<params.length;i=i+1){
		if(params[i]["loc"]=="body"){
			let nm=firstname(params[i]["name"])
			if(nm.indexOf("（")>=0||nm.indexOf("(")>=0){
				continue
			}
			hasbody=true
			body[nm]=sampleforfield(params[i])
		}
	}
	if(endpoint["auth"]!=AUTHOPEN&&endpoint["auth"]!=AUTHPATHTOKEN){
		lines.push("Authorization: Bearer <token>")
	}
	if(hasbody){
		lines.push("Content-Type: application/json")
	}
	let head=lines.join("\n")
	if(hasbody){
		return head+"\n\n"+JSON.stringify(body,null,2)
	}
	return head
}

// ===== Response 以「帶說明的 JSON 結構」呈現 =====
function striphtml(value){
	return String(value==null?"":value).replace(/<[^>]*>/g,"").trim()
}

// 去除 HTML 與結尾句號，作為括號內說明。
function cleandesc(row){
	return striphtml(tx(row["desc"])).replace(/[。.．]+\s*$/,"")
}

// 葉節點 → "type(說明)"；以特殊包裝物件標記，避免與巢狀物件混淆。
function annotleaf(row){
	let d=cleandesc(row)
	let leaf=String(row["type"])
	if(d){
		leaf=String(row["type"])+"("+d+")"
	}
	return { __leaf: leaf }
}

function annotobject(fields){
	let obj={}
	for(let i=0;i<fields.length;i=i+1){
		let f=fields[i]
		let names=String(f["name"]).split(" / ")
		let value=annotvalue(f)
		obj[firstname(names[0])]=value
		for(let k=1;k<names.length;k=k+1){
			obj[names[k].trim()]=value
		}
	}
	return obj
}

function annotvalue(row){
	if(row["fields"]&&row["fields"].length){
		let obj=annotobject(row["fields"])
		if(String(row["type"]).indexOf("[]")>=0){
			return { __arr: obj,desc: cleandesc(row),max: row["max"] }
		}
		return obj
	}
	return annotleaf(row)
}

function annotsetnested(root,dotted,value){
	let parts=dotted.split(".")
	let node=root
	for(let i=0;i<parts.length;i=i+1){
		let key=parts[i].trim()
		if(i==parts.length-1){
			node[key]=value
		}else{
			if(node[key]==null||typeof node[key]!="object"||node[key]["__leaf"]){
				node[key]={}
			}
			node=node[key]
		}
	}
}

// 自訂序列化：葉節點輸出原始 type(說明)（不加引號），其餘比照 JSON。
function annotstringify(value,indent){
	let pad=""
	let pad2=""
	for(let i=0;i<indent;i=i+1){ pad=pad+"    " }
	for(let i=0;i<indent+1;i=i+1){ pad2=pad2+"    " }
	if(value==true){ return "true" }
	if(value==false){ return "false" }
	if(value&&typeof value=="object"&&value["__leaf"]!=undefined){
		return value["__leaf"]
	}
	if(value&&typeof value=="object"&&value["__arr"]!=undefined){
		let el=annotstringify(value["__arr"],indent+1)
		let cont=(function(){if((value["max"]!=null)){return ("...<"+value["max"])}return "...inf"})()
		let out="[\n"+pad2+el+",\n"+pad2+cont+"\n"+pad+"]"
		if(value["desc"]){
			out=out+"("+value["desc"]+")"
		}
		return out
	}
	if(Array.isArray(value)){
		if(value.length==0){ return "[]" }
		let items=[]
		for(let i=0;i<value.length;i=i+1){
			items.push(pad2+annotstringify(value[i],indent+1))
		}
		return "[\n"+items.join(",\n")+"\n"+pad+"]"
	}
	let keys=Object.keys(value)
	if(keys.length==0){ return "{}" }
	let lines=[]
	for(let i=0;i<keys.length;i=i+1){
		lines.push(pad2+"\""+keys[i]+"\": "+annotstringify(value[keys[i]],indent+1))
	}
	return "{\n"+lines.join(",\n")+"\n"+pad+"}"
}

function buildannotatedresponse(endpoint){
	let rows=endpoint["response"]||[]
	let root={ success: true }
	let hasdata=false
	for(let i=0;i<rows.length;i=i+1){
		let names=String(rows[i]["name"]).split(" / ")
		let first=names[0].trim()
		if(first.indexOf("[]")==0){
			continue
		}
		if(first.indexOf("data")!=0){
			continue
		}
		hasdata=true
		let value=annotvalue(rows[i])
		annotsetnested(root,first,value)
		let parent=first.split(".").slice(0,-1).join(".")
		for(let k=1;k<names.length;k=k+1){
			let alias=names[k].trim()
			if(alias.indexOf(".")>=0){
				annotsetnested(root,alias,value)
			}else{
				annotsetnested(root,((function(){if(parent){return parent+"."}return ""})())+alias,value)
			}
		}
	}
	if(!hasdata){
		root["data"]=annotleaf({ type: "string",desc: { z: "成功時為空字串。",e: "Empty string on success." } })
	}
	return annotstringify(root,0)
}

function fieldrowshtml(rows,kind){
	let html=""
	for(let i=0;i<rows.length;i=i+1){
		let row=rows[i]
		let sub=""
		if(row["fields"]&&row["fields"].length){
			sub=`<div class="apifield-sub">`+fieldrowshtml(row["fields"],"sub")+`</div>`
		}
		if(kind=="param"){
			let reqclass="opt"
			let reqtext=apidoctext("optional")
			if(row["req"]){
				reqclass="req"
				reqtext=apidoctext("required")
			}
			html=html+`
				<div class="apifield">
					<div class="apifield-top">
						<code class="apifield-name">${safehtml(row["name"])}</code>
						<span class="apifield-type">${safehtml(row["type"])}</span>
						<span class="apifield-req ${reqclass}">${reqtext}</span>
					</div>
					<div class="apifield-desc">${tx(row["desc"])}</div>
					${sub}
				</div>
			`
		}else if(kind=="response"||kind=="sub"){
			html=html+`
				<div class="apifield">
					<div class="apifield-top">
						<code class="apifield-name">${safehtml(row["name"])}</code>
						<span class="apifield-type">${safehtml(row["type"])}</span>
					</div>
					<div class="apifield-desc">${tx(row["desc"])}</div>
					${sub}
				</div>
			`
		}else if(kind=="status"){
			html=html+`
				<div class="apifield">
					<div class="apifield-top"><code class="apifield-name">${safehtml(row["name"])}</code></div>
					<div class="apifield-desc">${tx(row["desc"])}</div>
				</div>
			`
		}else if(kind=="error"){
			html=html+`
				<div class="apifield">
					<div class="apifield-top">
						<span class="apifield-type">${safehtml(row["code"])}</span>
						<code class="apifield-name">${safehtml(row["data"])}</code>
					</div>
					<div class="apifield-desc">${tx(row["desc"])}</div>
				</div>
			`
		}
	}
	return html
}

function noteshtml(notes){
	let html=""
	for(let i=0;i<notes.length;i=i+1){
		html=html+`
			<div class="apinote">
				<div class="apinote-title">${tx(notes[i]["title"])}</div>
				<div class="apinote-body">${tx(notes[i]["body"])}</div>
			</div>
		`
	}
	return html
}

// 將參數依位置（路徑／Query／Request body）分組，各組加上標題。
function paramgroupshtml(params){
	let pathp=[]
	let queryp=[]
	let bodyp=[]
	for(let i=0;i<params.length;i=i+1){
		let loc=params[i]["loc"]
		if(loc=="path"){
			pathp.push(params[i])
		}else if(loc=="query"){
			queryp.push(params[i])
		}else{
			bodyp.push(params[i])
		}
	}
	let html=""
	if(pathp.length){
		html=html+`<div class="apiparam-group">${apidoctext("pathparams")}</div>`+fieldrowshtml(pathp,"param")
	}
	if(queryp.length){
		html=html+`<div class="apiparam-group">${apidoctext("queryparams")}</div>`+fieldrowshtml(queryp,"param")
	}
	if(bodyp.length){
		html=html+`<div class="apiparam-group">${apidoctext("requestbody")}</div>`+fieldrowshtml(bodyp,"param")
	}
	return html
}

function endpointhtml(endpoint){
	let sections=""
	sections=sections+`<p class="apiep-desc">${tx(endpoint["desc"])}</p>`
	if(endpoint["auth"]){
		sections=sections+`<div class="apiep-auth">${tx(endpoint["auth"])}</div>`
	}
	if(endpoint["params"]&&endpoint["params"].length){
		sections=sections+`<div class="apisection-title">${apidoctext("request")}</div>`+paramgroupshtml(endpoint["params"])
	}
	if(endpoint["notes"]&&endpoint["notes"].length){
		sections=sections+`<div class="apinotes">${noteshtml(endpoint["notes"])}</div>`
	}
	if(endpoint["response"]&&endpoint["response"].length){
		sections=sections+`<div class="apisection-title">${apidoctext("response")}</div>`+`<pre class="apicode">${safehtml(buildannotatedresponse(endpoint))}</pre>`
	}
	if(endpoint["statuslist"]&&endpoint["statuslist"].length){
		sections=sections+`<div class="apisection-title">status</div>`+fieldrowshtml(endpoint["statuslist"],"status")
	}
	if(endpoint["errors"]&&endpoint["errors"].length){
		sections=sections+`<div class="apisection-title">${apidoctext("errors")}</div>`+fieldrowshtml(endpoint["errors"],"error")
	}
	sections=sections+`<div class="apisection-title">${apidoctext("example")}</div>`
	sections=sections+`<div class="apicode-label">${apidoctext("requestlabel")}</div><pre class="apicode">${safehtml(buildrequestexample(endpoint))}</pre>`
	if(endpoint["responseexample"]){
		sections=sections+`<div class="apicode-label">${apidoctext("responselabel")}</div><pre class="apicode">${safehtml(endpoint["responseexample"])}</pre>`
	}
	let searchkey=(endpoint["method"]+" "+endpoint["path"]+" "+tx(endpoint["title"])).toLowerCase()
	return `
		<div class="apiep" data-endpoint="${safehtml(endpoint["id"])}" data-search="${safehtml(searchkey)}">
			<div role="button" tabindex="0" class="apiep-head">
				<span class="apiep-method ${methodbadgeclass(endpoint["method"])}">${endpoint["method"]}</span>
				<span class="apiep-path">${safehtml(endpoint["path"])}</span>
				<span class="apiep-titletext">${safehtml(tx(endpoint["title"]))}</span>
				<span class="apiep-chevron">▾</span>
			</div>
			<div class="apiep-body">${sections}</div>
		</div>
	`
}

function categoryhtml(category){
	let inner=""
	for(let i=0;i<category["endpoints"].length;i=i+1){
		inner=inner+endpointhtml(category["endpoints"][i])
	}
	return `
		<section class="apicat collapsed" id="apicat-${category["key"]}" data-cat="${category["key"]}">
			<div role="button" tabindex="0" class="apicat-head">
				<h2 class="apicat-title">${safehtml(tx(category["title"]))}</h2>
				<span class="apicat-count">${category["endpoints"].length}</span>
				<span class="apicat-chevron">▾</span>
			</div>
			<p class="apicat-desc">${safehtml(tx(category["desc"]))}</p>
			<div class="apicat-list space-y-3">${inner}</div>
		</section>
	`
}

function navhtml(){
	let html=""
	for(let i=0;i<APICATEGORIES.length;i=i+1){
		let category=APICATEGORIES[i]
		html=html+`<a href="#apicat-${category["key"]}" class="apinav-link" data-navcat="${category["key"]}">
			<span class="apinav-text">${safehtml(tx(category["title"]))}</span>
			<span class="apinav-count">${category["endpoints"].length}</span>
		</a>`
	}
	return html
}

function renderapidoc(){
	let main=""
	for(let i=0;i<APICATEGORIES.length;i=i+1){
		main=main+categoryhtml(APICATEGORIES[i])
	}
	document.getElementById("apidoc").innerHTML=main
	document.getElementById("apidocnav").innerHTML=navhtml()
	bindendpointtoggles()
	bindcategorytoggles()
	bindnavlinks()
	updatecount()
}

// role="button" 的標題列同時綁 click 與 keydown，鍵盤 Enter / Space 也要能展開收合。
function toggleapiephead(event){
	let toggleed=true
	if(event.type=="keydown"){
		toggleed=(event.key=="Enter"||event.key==" ")
		if(toggleed){
			event.preventDefault()
		}
	}
	if(toggleed){
		this.parentElement.classList.toggle("open")
		saveapidocstate()
	}
}

function toggleapicathead(event){
	let toggleed=true
	if(event.type=="keydown"){
		toggleed=(event.key=="Enter"||event.key==" ")
		if(toggleed){
			event.preventDefault()
		}
	}
	if(toggleed){
		this.parentElement.classList.toggle("collapsed")
		saveapidocstate()
	}
}

function bindendpointtoggles(){
	let items=document.querySelectorAll(".apiep")
	for(let i=0;i<items.length;i=i+1){
		let head=items[i].querySelector(".apiep-head")
		head.addEventListener("click",toggleapiephead)
		head.addEventListener("keydown",toggleapiephead)
	}
}

function bindcategorytoggles(){
	let heads=document.querySelectorAll(".apicat-head")
	for(let i=0;i<heads.length;i=i+1){
		heads[i].addEventListener("click",toggleapicathead)
		heads[i].addEventListener("keydown",toggleapicathead)
	}
}

function bindnavlinks(){
	let links=document.querySelectorAll(".apinav-link")
	for(let i=0;i<links.length;i=i+1){
		links[i].addEventListener("click",function(event){
			event.preventDefault()
			let key=this.getAttribute("data-navcat")
			let target=document.getElementById("apicat-"+key)
			if(target){
				target.classList.remove("collapsed")
				target.scrollIntoView({ behavior: "smooth",block: "start" })
			}
		})
	}
}

function totalendpointcount(){
	let total=0
	for(let i=0;i<APICATEGORIES.length;i=i+1){
		total=total+APICATEGORIES[i]["endpoints"].length
	}
	return total
}

function updatecount(visible){
	let label=document.getElementById("apidoccount")
	if(!label){
		return
	}
	let total=totalendpointcount()
	if(visible==null||visible==total){
		label.textContent=total+" "+apidoctext("endpointsunit")
	}else{
		label.textContent=visible+" / "+total+" "+apidoctext("endpointsunit")
	}
}

function filterendpoints(keyword){
	keyword=(keyword||"").trim().toLowerCase()
	let visible=0
	let categories=document.querySelectorAll(".apicat")
	for(let i=0;i<categories.length;i=i+1){
		let cards=categories[i].querySelectorAll(".apiep")
		let shown=0
		for(let j=0;j<cards.length;j=j+1){
			let match=keyword==""||cards[j].getAttribute("data-search").indexOf(keyword)>=0
			cards[j].style.display=(function(){if(match){return ""}return "none"})()
			if(match){
				shown=shown+1
				visible=visible+1
			}
		}
		categories[i].style.display=(function(){if(shown>0){return ""}return "none"})()
		if(keyword!=""&&shown>0){
			categories[i].classList.remove("collapsed")
		}
	}
	let empty=document.getElementById("apidocempty")
	if(empty){
		empty.style.display=visible==0?"block":"none"
	}
	updatecount(visible)
}

function applyapidoclanguage(){
	document.title=apidoctext("title")+" - PokerTrace"
	innertext("#apidoctitle",apidoctext("title"),false)
	innertext("#apidocback",apidoctext("back"),false)
	innertext("#apidocoverviewtitle",apidoctext("overview"),false)
	innertext("#apidocoverviewdesc",apidoctext("overviewdesc"),false)
	innertext("#apidocendpointslabel",apidoctext("endpoints"),false)
	innertext("#apidocnavtitle",apidoctext("categories"),false)
	value("#apidocexpandall",apidoctext("expandall"))
	value("#apidoccollapseall",apidoctext("collapseall"))
	innertext("#apidocempty",apidoctext("noresults"),false)
	innertext("#apidocbaseurllabel",apidoctext("baseurl"),false)
	innertext("#apidocbaseurlnote",apidoctext("baseurlnote"),false)
	innertext("#apidocauthlabel",apidoctext("authlabel"),false)
	innertext("#apidocauthnote",apidoctext("authnote"),false)
	let search=document.getElementById("apidocsearch")
	if(search){
		search.setAttribute("placeholder",apidoctext("searchplaceholder"))
	}
	setbaseurl()
}

function setbaseurl(){
	let el=document.getElementById("apidocbaseurl")
	if(!el){
		return
	}
	let origin=""
	try{
		origin=window.location.origin
	}catch(e){
		origin=""
	}
	if(!origin||origin.indexOf("http")!=0){
		el.textContent="/backendapi/"
	}else{
		el.textContent=origin+"/backendapi/"
	}
}

onclick("#apidocexpandall",function(){
	let cats=document.querySelectorAll(".apicat")
	for(let i=0;i<cats.length;i=i+1){
		cats[i].classList.remove("collapsed")
	}
	let items=document.querySelectorAll(".apiep")
	for(let i=0;i<items.length;i=i+1){
		items[i].classList.add("open")
	}
	saveapidocstate()
})

onclick("#apidoccollapseall",function(){
	let cats=document.querySelectorAll(".apicat")
	for(let i=0;i<cats.length;i=i+1){
		cats[i].classList.add("collapsed")
	}
	let items=document.querySelectorAll(".apiep")
	for(let i=0;i<items.length;i=i+1){
		items[i].classList.remove("open")
	}
	saveapidocstate()
})

let searchinput=document.getElementById("apidocsearch")
if(searchinput){
	searchinput.addEventListener("input",function(){
		filterendpoints(this.value)
		saveapidocstate()
	})
}

// ===== 重整時保留捲動位置與展開狀態（存於 sessionStorage）=====
const APIDOCSTATEKEY="pokertrace-apidocstate"
let apidocsavetimer=null

function saveapidocstate(){
	try{
		let openCats=[]
		let cats=document.querySelectorAll(".apicat")
		for(let i=0;i<cats.length;i=i+1){
			if(!cats[i].classList.contains("collapsed")){
				openCats.push(cats[i].getAttribute("data-cat"))
			}
		}
		let openEps=[]
		let eps=document.querySelectorAll(".apiep.open")
		for(let i=0;i<eps.length;i=i+1){
			openEps.push(eps[i].getAttribute("data-endpoint"))
		}
		let search=""
		let s=document.getElementById("apidocsearch")
		if(s){
			search=s.value
		}
		let state={ scroll: currentscroll(),openCats: openCats,openEps: openEps,search: search }
		sessionStorage.setItem(APIDOCSTATEKEY,JSON.stringify(state))
	}catch(e){}
}

function currentscroll(){
	let se=document.scrollingElement||document.documentElement
	if(window.scrollY){
		return window.scrollY
	}
	if(window.pageYOffset){
		return window.pageYOffset
	}
	if(se&&se.scrollTop){
		return se.scrollTop
	}
	if(document.body.scrollTop){
		return document.body.scrollTop
	}
	return 0
}

function applyscroll(y){
	try{
		window.scrollTo(0,y)
	}catch(e){}
	let se=document.scrollingElement||document.documentElement
	if(se){
		se.scrollTop=y
	}
	if(document.body){
		document.body.scrollTop=y
	}
}

function scheduleapidocsave(){
	if(apidocsavetimer){
		clearTimeout(apidocsavetimer)
	}
	apidocsavetimer=setTimeout(saveapidocstate,150)
}

function restoreapidocstate(){
	let state=null
	try{
		let raw=sessionStorage.getItem(APIDOCSTATEKEY)
		if(raw){
			state=JSON.parse(raw)
		}
	}catch(e){
		state=null
	}
	if(!state){
		return
	}
	if(state["openCats"]){
		for(let i=0;i<state["openCats"].length;i=i+1){
			let el=document.getElementById("apicat-"+state["openCats"][i])
			if(el){
				el.classList.remove("collapsed")
			}
		}
	}
	if(state["openEps"]){
		// 不用字串拼 querySelector：值來自 sessionStorage，含引號會讓選擇器語法錯誤而中斷還原。
		let eps=document.querySelectorAll(".apiep")
		for(let i=0;i<eps.length;i=i+1){
			if(state["openEps"].indexOf(eps[i].getAttribute("data-endpoint"))>=0){
				eps[i].classList.add("open")
			}
		}
	}
	let s=document.getElementById("apidocsearch")
	if(s&&state["search"]){
		s.value=state["search"]
		filterendpoints(state["search"])
	}
	let y=state["scroll"]||0
	function restore(){
		applyscroll(y)
	}
	restore()
	setTimeout(restore,0)
	setTimeout(restore,150)
	setTimeout(restore,400)
	if(window.requestAnimationFrame){
		window.requestAnimationFrame(function(){
			window.requestAnimationFrame(restore)
		})
	}
}

try{
	if(window.history&&"scrollRestoration" in window.history){
		window.history.scrollRestoration="manual"
	}
}catch(e){}

window.addEventListener("scroll",scheduleapidocsave,{ passive: true })
window.addEventListener("beforeunload",saveapidocstate)

applyapidoclanguage()
renderapidoc()
restoreapidocstate()
