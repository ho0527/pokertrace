// 場地牌桌管理：現場（桌況 / 人力）、協會牌桌、協會設定。
// 畫面依據 ai/artifacts/牌桌管理與發牌員控制/mockups/，權限以後端回傳的角色為準。
const REFRESHMS=20000
const SEATLIMITMAX=10

let venuelist=[]
let clubid=""
let tab="floor"
let floorview="table"
let playershowed=true
let board=null
let assetlist=[]
let selectedlist=[]
let pickedtableid=0
let pendinglocation=null
let loadstate="loading"
let requestno=0
// 這個協會可以關聯的場次（不限進行中）；null 代表還沒讀
let linkablelist=null
let targetsessionid=""

if(ptresourceid(getget("clubid"))){
	clubid=getget("clubid")
}
if(getget("tab")=="asset"){
	tab="asset"
}
if(weblsget(WEBLSNAME+"venueplayer")=="hide"){
	playershowed=false
}
if(weblsget(WEBLSNAME+"venueview")=="staff"){
	floorview="staff"
}

function currentvenue(){
	let found=null
	for(let i=0;i<venuelist.length;i=i+1){
		if(String(venuelist[i]["id"])==String(clubid)){
			found=venuelist[i]
		}
	}
	return found
}

// ---------- 資料查找 ----------
function sessionoftable(tableid){
	let found=null
	for(let i=0;i<board["sessionlist"].length;i=i+1){
		const TABLELIST=board["sessionlist"][i]["tablelist"]
		for(let j=0;j<TABLELIST.length;j=j+1){
			if(TABLELIST[j]["id"]==tableid){
				found=board["sessionlist"][i]
			}
		}
	}
	return found
}

function tablebyid(tableid){
	const SESSION=sessionoftable(tableid)
	let found=null
	if(SESSION){
		for(let i=0;i<SESSION["tablelist"].length;i=i+1){
			if(SESSION["tablelist"][i]["id"]==tableid){
				found=SESSION["tablelist"][i]
			}
		}
	}
	return found
}

function seatof(tableid,seatno){
	const TABLE=tablebyid(tableid)
	let found=null
	if(TABLE){
		for(let i=0;i<TABLE["seatlist"].length;i=i+1){
			if(TABLE["seatlist"][i]["seatno"]==seatno){
				found=TABLE["seatlist"][i]
			}
		}
	}
	return found
}

function staffbyid(staffuserid){
	let found=null
	for(let i=0;i<board["stafflist"].length;i=i+1){
		if(board["stafflist"][i]["staffuserid"]==staffuserid){
			found=board["stafflist"][i]
		}
	}
	return found
}

function dealerof(tableid){
	let found=null
	for(let i=0;i<board["stafflist"].length;i=i+1){
		const STAFF=board["stafflist"][i]
		if(STAFF["state"]=="table"&&STAFF["tableid"]==tableid&&(!found||STAFF["minute"]<found["minute"])){
			found=STAFF
		}
	}
	return found
}

function emptyseatlist(table){
	let list=[]
	for(let i=0;i<table["seatlist"].length;i=i+1){
		if(!table["seatlist"][i]["player"]&&!table["seatlist"][i]["locked"]){
			list.push(table["seatlist"][i]["seatno"])
		}
	}
	return list
}

// 可接手的人：已上班且待命，等最久的排前面。
function candidatelist(){
	let list=[]
	for(let i=0;i<board["stafflist"].length;i=i+1){
		if(board["stafflist"][i]["state"]=="idle"){
			list.push(board["stafflist"][i])
		}
	}
	list.sort(function(first,second){
		return second["minute"]-first["minute"]
	})
	return list
}

function assignallowed(tableid){
	const SESSION=sessionoftable(tableid)
	return venueallowed(SESSION?SESSION["role"]:board["role"],"assistant")
}

// 裁判沒有排桌權限，同一顆按鈕改成向助理申請。
function assignlabel(tableid,text){
	if(!assignallowed(tableid)){
		text=venuetext("requestprefix",{ "action": text })
	}
	return text
}

function tablestatus(table){
	const DEALER=dealerof(table["id"])
	const LIMIT=board["club"]["dealinglimit"]
	let status={ "dealer": DEALER,"key": "missing","text": venuetext("dealermissing"),"minute": 0 }
	if(DEALER){
		status={ "dealer": DEALER,"key": "normal","text": venuetext("dealingtime",{ "time": venueduration(DEALER["minute"]) }),"minute": DEALER["minute"] }
		if(LIMIT<=DEALER["minute"]){
			status["key"]="over"
			status["text"]=venuetext("dealingover",{ "time": venueduration(DEALER["minute"]) })
		}
	}
	return status
}

function opentablelist(){
	let list=[]
	for(let i=0;i<board["sessionlist"].length;i=i+1){
		for(let j=0;j<board["sessionlist"][i]["tablelist"].length;j=j+1){
			list.push(board["sessionlist"][i]["tablelist"][j])
		}
	}
	return list
}

// ---------- 現場：桌況 ----------
function summaryhtml(){
	const LIST=opentablelist()
	let attention=0
	let rest=0
	for(let i=0;i<LIST.length;i=i+1){
		if(tablestatus(LIST[i])["key"]!="normal"){
			attention=attention+1
		}
	}
	for(let i=0;i<board["stafflist"].length;i=i+1){
		if(board["stafflist"][i]["state"]=="rest"){
			rest=rest+1
		}
	}
	let warnclass=""
	if(0<attention){
		warnclass="warn"
	}
	return `
		<div class="summary number">
			<span>${venuetext("summaryopen")} <strong>${LIST.length}</strong> ${venuetext("unittable")}</span>
			<span class="${warnclass}">${venuetext("summaryattention")} <strong>${attention}</strong> ${venuetext("unittable")}</span>
			<span>${venuetext("kindidle")} <strong>${candidatelist().length}</strong> ${venuetext("unitperson")}</span>
			<span>${venuetext("kindrest")} <strong>${rest}</strong> ${venuetext("unitperson")}</span>
		</div>
	`
}

function closedtablehtml(){
	let html=""
	for(let i=0;i<board["sessionlist"].length;i=i+1){
		const SESSION=board["sessionlist"][i]
		for(let j=0;j<SESSION["closedlist"].length;j=j+1){
			const ITEM=SESSION["closedlist"][j]
			html=html+`
				<div class="personrow">
					<div><span class="strong">${venuetext("tableno",{ "no": ITEM["no"] })}</span><div class="small muted">${venueescape(SESSION["name"])}・${venuetext("closedat",{ "time": venuetime(ITEM["closedtime"]) })}</div></div>
					<input type="button" class="button plain" data-action="reopentable" data-tableid="${ITEM["id"]}" data-no="${ITEM["no"]}" value="${venuetext("reopen")}">
				</div>
			`
		}
	}
	if(html){
		html=`<div class="section"><h2>${venuetext("closedtitle")}</h2>${html}</div>`
	}
	return html
}

function benchhtml(){
	const PICKED=tablebyid(pickedtableid)
	const READYLIST=candidatelist()
	let readyhtml=""
	for(let i=0;i<READYLIST.length;i=i+1){
		let buttonhtml=""
		if(PICKED){
			buttonhtml=`<input type="button" class="button primary" data-action="assign" data-staffuserid="${READYLIST[i]["staffuserid"]}" data-tableid="${PICKED["id"]}" value="${assignlabel(PICKED["id"],venuetext("puton"))}">`
		}
		readyhtml=readyhtml+`
			<div class="personrow">
				<div><span class="strong">${venueescape(READYLIST[i]["name"])}</span><div class="small muted number">${venuetext("kindidle")} ${venueduration(READYLIST[i]["minute"])}</div></div>
				${buttonhtml}
			</div>
		`
	}
	if(!readyhtml){
		readyhtml=`<p class="muted">${venuetext("nocandidate")}</p>`
	}
	let otherhtml=""
	for(let i=0;i<board["stafflist"].length;i=i+1){
		const STAFF=board["stafflist"][i]
		if(STAFF["state"]=="rest"||STAFF["state"]=="off"){
			let text=venuetext("stateoff")
			if(STAFF["state"]=="rest"){
				text=venuetext("kindrest")+" "+venueduration(STAFF["minute"])
			}
			otherhtml=otherhtml+`<div class="personrow"><span class="muted">${venueescape(STAFF["name"])}</span><span class="small muted number">${text}</span></div>`
		}
	}
	let title=venuetext("benchtitle")
	let actionhtml=""
	let hint=`<p class="small muted">${venuetext("benchhint")}</p>`
	let resting="resting"
	if(PICKED){
		let releasehtml=""
		const DEALER=dealerof(PICKED["id"])
		if(DEALER&&assignallowed(PICKED["id"])){
			releasehtml=`<input type="button" class="button plain" data-action="release" data-staffuserid="${DEALER["staffuserid"]}" value="${venuetext("releaseonly",{ "name": venueescape(DEALER["name"]) })}">`
		}
		resting=""
		title=venuetext("whodeal",{ "no": PICKED["no"] })
		hint=""
		actionhtml=`<div class="buttonrow section"><input type="button" class="button" data-action="picktable" data-tableid="0" value="${venuetext("cancel")}">${releasehtml}</div>`
	}
	return `<aside class="panel benchpanel ${resting}"><div class="panelhead"><h2>${title}</h2></div>${hint}${readyhtml}${otherhtml}${actionhtml}</aside>`
}

// 座位方格：有人、空位、鎖定三種，按下去各開不同的燈箱。
function seatgridhtml(table){
	let html=""
	for(let i=0;i<table["seatlist"].length;i=i+1){
		const SEAT=table["seatlist"][i]
		let kind="empty"
		let text=venuetext("seatempty")
		let detail=""
		if(SEAT["player"]){
			kind="taken"
			text=venueescape(SEAT["player"]["name"])
			if(SEAT["player"]["chip"]!=null){
				detail=venuenumber(SEAT["player"]["chip"])
			}
		}else if(SEAT["locked"]){
			kind="locked"
			text=venuetext("seatlocked")
		}
		html=html+`
			<div class="seat ${kind}" role="button" tabindex="0" data-action="seat" data-tableid="${table["id"]}" data-seatno="${SEAT["seatno"]}" aria-label="${venuetext("seatplace",{ "no": table["no"],"seat": SEAT["seatno"] })} ${text}">
				<span class="seatnumber number">${SEAT["seatno"]}</span>
				<span class="seatname">${text}</span>
				<span class="seatchip number">${detail}</span>
			</div>
		`
	}
	return `<div class="seatgrid">${html}</div>`
}

function wallhtml(){
	let html=""
	for(let i=0;i<board["sessionlist"].length;i=i+1){
		const SESSION=board["sessionlist"][i]
		let cardhtml=""
		for(let j=0;j<SESSION["tablelist"].length;j=j+1){
			const TABLE=SESSION["tablelist"][j]
			const STATUS=tablestatus(TABLE)
			let name=venuetext("nodealer")
			let detail=venuetext("needdealer")
			let meter=""
			let picked=""
			let playerhtml=""
			if(STATUS["dealer"]){
				name=venuetext("dealername",{ "name": venueescape(STATUS["dealer"]["name"]) })
				detail=STATUS["text"]
				meter=`<div class="meter"><span data-width="${Math.min(100,STATUS["minute"]/board["club"]["dealinglimit"]*100)}"></span></div>`
			}
			if(TABLE["id"]==pickedtableid){
				picked="picked"
			}
			if(playershowed){
				playerhtml=seatgridhtml(TABLE)
			}
			cardhtml=cardhtml+`
				<section class="tablecard ${picked}" aria-label="${venuetext("tableno",{ "no": TABLE["no"] })}">
					<div class="cardhead">
						<h3><span class="tablenumber number">${TABLE["no"]}</span> ${venuetext("cardunit")}</h3>
						<span class="muted number">${TABLE["playercount"]}/${TABLE["seatcount"]} ${venuetext("unitperson")}</span>
						<input type="button" class="button plain slim" data-action="closetable" data-tableid="${TABLE["id"]}" aria-label="${venuetext("closetitle",{ "no": TABLE["no"] })}" value="${venuetext("disable")}">
					</div>
					<div class="dealerbox ${STATUS["key"]}">
						<div class="dealertext"><div class="strong">${name}</div><div class="small number">${detail}</div>${meter}</div>
						<input type="button" class="button slim" data-action="picktable" data-tableid="${TABLE["id"]}" aria-label="${venuetext("whodeal",{ "no": TABLE["no"] })}" value="${venuetext("changedealer")}">
					</div>
					${playerhtml}
				</section>
			`
		}
		if(!cardhtml){
			cardhtml=`<p class="note">${venuetext("sessionnotable")}</p>`
		}
		html=html+`<h2 class="walltitle"><a href="session.html?id=${SESSION["id"]}">${venueescape(SESSION["name"])}</a></h2><div class="wallgrid">${cardhtml}</div>`
	}
	return `<div class="wall"><div>${html}${closedtablehtml()}</div>${benchhtml()}</div>`
}

function floorhtml(){
	let html=""
	if(board["sessionlist"].length<1){
		let assetbutton=""
		if(!currentvenue()["limited"]){
			assetbutton=`<div class="buttonrow"><input type="button" class="button primary" data-action="linksession" value="${venuetext("linksession")}"><a href="newsession.html" class="button">${venuetext("newsession")}</a></div>`
		}
		html=`<section class="panel statusmessage"><h2>${venuetext("nosessiontitle")}</h2><p>${venuetext("nosessiontext")}</p>${assetbutton}</section>`
	}else{
		let tablecurrent="current"
		let staffcurrent=""
		let body=wallhtml
		let toggle=venuetext("hideplayer")
		if(!playershowed){
			toggle=venuetext("showplayer")
		}
		let togglehtml=`<input type="button" class="button" data-action="toggleplayer" value="${toggle}">`
		if(floorview=="staff"){
			tablecurrent=""
			staffcurrent="current"
			body=timelinehtml
			togglehtml=""
		}
		if(!currentvenue()["limited"]){
			togglehtml=togglehtml+`<input type="button" class="button" data-action="linksession" value="${venuetext("linksession")}">`
		}
		html=`
			<div class="floorbar">
				${summaryhtml()}
				<div class="floorcontrol">
					${togglehtml}
					<div class="switcher" role="group" aria-label="${venuetext("viewlabel")}">
						<input type="button" class="tab ${tablecurrent}" data-action="floorview" data-view="table" aria-pressed="${floorview=="table"}" value="${venuetext("viewtable")}">
						<input type="button" class="tab ${staffcurrent}" data-action="floorview" data-view="staff" aria-pressed="${floorview=="staff"}" value="${venuetext("viewstaff")}">
					</div>
				</div>
			</div>
			${body()}
		`
	}
	return html
}

// ---------- 現場：人力 ----------
// 時間軸從最早上班的整點畫到現在，至少兩小時。
function timelinehtml(){
	const LIMIT=board["club"]["dealinglimit"]
	const TABLELIST=opentablelist()
	let attention=""
	for(let i=0;i<TABLELIST.length;i=i+1){
		const STATUS=tablestatus(TABLELIST[i])
		if(STATUS["key"]!="normal"){
			let text=STATUS["text"]
			if(STATUS["dealer"]){
				text=venueescape(STATUS["dealer"]["name"])+" "+STATUS["text"]
			}
			attention=attention+`
				<div class="attentionitem ${STATUS["key"]}">
					<div><span class="strong">${venuetext("tableno",{ "no": TABLELIST[i]["no"] })}</span>　${text}</div>
					<input type="button" class="button primary" data-action="chooseperson" data-tableid="${TABLELIST[i]["id"]}" value="${venuetext("arrangerelief")}">
				</div>
			`
		}
	}
	const NOWTEXT=venuetime(board["now"])
	const NOWMINUTE=Number(NOWTEXT.substring(0,2))*60+Number(NOWTEXT.substring(3,5))
	let longest=120
	for(let i=0;i<board["stafflist"].length;i=i+1){
		const LIST=board["stafflist"][i]["segmentlist"]
		if(0<LIST.length){
			longest=Math.max(longest,LIST[0]["startago"])
		}
	}
	longest=longest+((NOWMINUTE-longest)%60+60)%60
	let rowhtml=""
	for(let i=0;i<board["stafflist"].length;i=i+1){
		const STAFF=board["stafflist"][i]
		let barhtml=""
		for(let j=0;j<STAFF["segmentlist"].length;j=j+1){
			const ITEM=STAFF["segmentlist"][j]
			const WIDTH=ITEM["minute"]/longest*100
			let label=""
			if(ITEM["kind"]=="table"&&8<=WIDTH){
				label=venuetext("tableshort",{ "no": ITEM["tableno"] })
			}
			barhtml=barhtml+`<div class="bar ${ITEM["kind"]}" data-left="${100-ITEM["startago"]/longest*100}" data-width="${WIDTH}" title="${venuesegmentlabel(ITEM)} ${venueduration(ITEM["minute"])}">${label}</div>`
		}
		let text=venuetext("stateoff")
		let colorclass="muted"
		if(STAFF["state"]!="off"){
			text=venuesegmentlabel(STAFF["segmentlist"][STAFF["segmentlist"].length-1])+" "+venueduration(STAFF["minute"])
			if(STAFF["clubname"]){
				text=text+"・"+venueescape(STAFF["clubname"])
			}
		}
		if(STAFF["state"]=="table"&&LIMIT<=STAFF["minute"]){
			colorclass="warn"
		}
		rowhtml=rowhtml+`
			<div class="timerow">
				<div><div class="strong">${venueescape(STAFF["name"])}</div><div class="small number ${colorclass}">${text}</div></div>
				<input type="button" class="button" data-action="choosetable" data-staffuserid="${STAFF["staffuserid"]}" aria-label="${venuetext("arrangename",{ "name": venueescape(STAFF["name"]) })}" value="${venuetext("arrange")}">
				<div class="track">${barhtml}</div>
			</div>
		`
	}
	if(!rowhtml){
		rowhtml=`<p class="note">${venuetext("nostaff")}</p>`
	}
	let step=60
	if(480<longest){
		step=120
	}
	if(960<longest){
		step=240
	}
	let axishtml=""
	for(let minute=longest;0<minute;minute=minute-step){
		const CLOCK=((NOWMINUTE-minute)%1440+1440)%1440
		if(5<=minute/longest*100){
			axishtml=axishtml+`<span class="number" data-left="${100-minute/longest*100}">${String(Math.floor(CLOCK/60)).padStart(2,"0")}:00</span>`
		}
	}
	let attentionhtml=""
	if(attention){
		attentionhtml=`<div class="attention">${attention}</div>`
	}
	return `
		${attentionhtml}
		<section class="panel">
			<div class="panelhead"><h2>${venuetext("stafftitle")}</h2><div class="legend"><span>${venuetext("kindtable")}</span><span class="keyrest">${venuetext("kindrest")}</span><span class="keyidle">${venuetext("kindidle")}</span></div></div>
			<div class="axisrow"><span></span><div class="axis">${axishtml}</div><span></span></div>
			${rowhtml}
		</section>
	`
}

// ---------- 協會牌桌 ----------
function assethtml(){
	let rowhtml=""
	for(let i=0;i<assetlist.length;i=i+1){
		const ITEM=assetlist[i]
		let text=venuetext("assetfree")
		let colorclass="good"
		let checked=""
		let disabled=""
		let togglevalue=venuetext("disable")
		if(ITEM["sessionid"]){
			text=venueescape(ITEM["sessionname"])
			colorclass="muted"
			disabled="disabled"
		}
		if(ITEM["disabled"]){
			text=venuetext("assetdisabled")
			colorclass="warn"
			disabled="disabled"
			togglevalue=venuetext("enable")
		}
		if(0<=selectedlist.indexOf(ITEM["id"])){
			checked="checked"
		}
		const NAME=venuetext("tableno",{ "no": ITEM["no"] })
		rowhtml=rowhtml+`
			<div class="assetrow">
				<input type="checkbox" class="assetcheck" data-clubtableid="${ITEM["id"]}" aria-label="${venuetext("picktable",{ "no": ITEM["no"] })}" ${checked} ${disabled}>
				<div class="assettext"><span class="strong">${NAME}</span><span class="small muted">${venuetext("seatcount",{ "count": ITEM["seatlimit"] })}</span><span class="small assetstate ${colorclass}">${text}</span></div>
				<div class="assetaction">
					<input type="button" class="button plain slim" data-action="editasset" data-clubtableid="${ITEM["id"]}" aria-label="${venuetext("edit")} ${NAME}" value="${venuetext("edit")}">
					<input type="button" class="button plain slim" data-action="toggleasset" data-clubtableid="${ITEM["id"]}" aria-label="${togglevalue} ${NAME}" value="${togglevalue}">
					<input type="button" class="button danger slim" data-action="deleteasset" data-clubtableid="${ITEM["id"]}" aria-label="${venuetext("delete")} ${NAME}" value="${venuetext("delete")}">
				</div>
			</div>
		`
	}
	let selecthtml=""
	if(0<selectedlist.length){
		const OPTIONHTML=sessionoptionhtml()
		let targethtml=`
			<select class="field" id="targetsession" aria-label="${venuetext("targetsession")}">${OPTIONHTML}</select>
			<input type="button" class="button primary" data-action="addtosession" value="${venuetext("addtosession")}">
		`
		if(!OPTIONHTML){
			let text=venuetext("loading")
			if(linkablelist){
				text=venuetext("linksessionnone")
			}
			targethtml=`<span class="muted">${text}</span>`
		}
		selecthtml=`<div class="selectbar"><span class="strong">${venuetext("selectedcount",{ "count": selectedlist.length })}</span>${targethtml}</div>`
	}
	let html=`
		<section class="panel">
			<div class="panelhead"><h2>${venuetext("tabasset")}</h2><input type="button" class="button primary" data-action="newasset" value="${venuetext("newasset")}"></div>
			<p class="muted">${venuetext("assethint")}</p>
			<div class="section">${rowhtml}</div>
			${selecthtml}
		</section>
	`
	if(assetlist.length<1){
		html=`<section class="panel statusmessage"><h2>${venuetext("noassettitle")}</h2><p>${venuetext("noassettext")}</p><input type="button" class="button primary" data-action="newasset" value="${venuetext("newasset")}"></section>`
	}
	return html
}

// 場次選單。預設選開始時間最接近現在的那一場。
function sessionoptionhtml(){
	const LIST=linkablelist||[]
	let html=""
	if(!targetsessionid&&board){
		const NOW=new Date(String(board["now"]).substring(0,19).replace(" ","T")).getTime()
		let nearest=null
		for(let i=0;i<LIST.length;i=i+1){
			const GAP=Math.abs(new Date(String(LIST[i]["starttime"]).substring(0,19).replace(" ","T")).getTime()-NOW)
			if(nearest==null||GAP<nearest){
				nearest=GAP
				targetsessionid=String(LIST[i]["id"])
			}
		}
	}
	for(let i=0;i<LIST.length;i=i+1){
		let mark=""
		if(String(LIST[i]["id"])==targetsessionid){
			mark="selected"
		}
		html=html+`<option value="${LIST[i]["id"]}" ${mark}>${venueescape(LIST[i]["name"])}（${ptformatdatetime(LIST[i]["starttime"]).substring(0,16)}）</option>`
	}
	return html
}

function linksessiondialog(){
	const OPTIONHTML=sessionoptionhtml()
	let rowhtml=""
	for(let i=0;i<assetlist.length;i=i+1){
		const ITEM=assetlist[i]
		if(!ITEM["disabled"]&&!ITEM["sessionid"]){
			rowhtml=rowhtml+`<label class="choice"><input type="checkbox" class="linkcheck" value="${ITEM["id"]}"><span><span class="strong">${venuetext("tableno",{ "no": ITEM["no"] })}</span> <span class="small muted">${venuetext("seatcount",{ "count": ITEM["seatlimit"] })}</span></span></label>`
		}
	}
	let body=`
		<p class="muted">${venuetext("linksessionhint")}</p>
		<div class="formgrid"><div class="wide"><label class="fieldlabel" for="linksession">${venuetext("linksessionlabel")}</label><select class="field" id="linksession">${OPTIONHTML}</select></div></div>
		<div class="choicelist">${rowhtml}</div>
	`
	let submithtml=`<input type="button" class="button primary" data-action="savelink" value="${venuetext("linksession")}">`
	if(!OPTIONHTML||!rowhtml){
		let text=venuetext("linksessionnotable")
		if(!OPTIONHTML){
			text=venuetext("linksessionnone")
		}
		body=`<p class="muted">${text}</p>`
		submithtml=""
	}
	venueopendialog(`
		<h2>${venuetext("linksession")}</h2>
		${body}
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("close")}">${submithtml}</div>
	`)
}

// 讀這個協會由我（或我的僱主）主辦、我有裁判以上權限的場次。
function loadlinkable(done){
	const CLUBID=clubid
	ajax("GET",AJAXURL+"getsessionlist?club="+encodeURIComponent(CLUBID)+"&limit=100",function(event,data){
		if(CLUBID==clubid){
			if(data["success"]){
				const LIST=data["data"]["sessions"]
				linkablelist=[]
				for(let i=0;i<LIST.length;i=i+1){
					if(String(LIST[i]["clubid"])==String(CLUBID)&&LIST[i]["owned"]&&(LIST[i]["isown"]||venueallowed(LIST[i]["accessrole"],"floor"))){
						linkablelist.push(LIST[i])
					}
				}
				done()
			}else{
				pttoast(venuetext("linkloadfail"),"error")
			}
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"loadingtarget": "#venueapp"
	})
}

function assetbyid(clubtableid){
	let found=null
	for(let i=0;i<assetlist.length;i=i+1){
		if(assetlist[i]["id"]==clubtableid){
			found=assetlist[i]
		}
	}
	return found
}

function newassetdialog(){
	let startno=1
	for(let i=0;i<assetlist.length;i=i+1){
		startno=Math.max(startno,assetlist[i]["no"]+1)
	}
	venueopendialog(`
		<h2>${venuetext("newasset")}</h2>
		<div class="formgrid">
			<div><label class="fieldlabel" for="startno">${venuetext("startno")}</label><input type="number" class="field" id="startno" min="1" max="9999" value="${startno}"></div>
			<div><label class="fieldlabel" for="endno">${venuetext("endno")}</label><input type="number" class="field" id="endno" min="1" max="9999" value="${startno}"></div>
			<div class="wide"><label class="fieldlabel" for="seatlimit">${venuetext("seatlimit")}</label><input type="number" class="field" id="seatlimit" min="2" max="${SEATLIMITMAX}" value="9"></div>
		</div>
		<p class="small muted">${venuetext("newassethint")}</p>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="savenewasset" value="${venuetext("save")}"></div>
	`)
}

function editassetdialog(clubtableid){
	const ITEM=assetbyid(clubtableid)
	venueopendialog(`
		<h2>${venuetext("editassettitle",{ "no": ITEM["no"] })}</h2>
		<div class="formgrid">
			<div><label class="fieldlabel" for="assetno">${venuetext("assetno")}</label><input type="number" class="field" id="assetno" min="1" max="9999" value="${ITEM["no"]}"></div>
			<div><label class="fieldlabel" for="seatlimit">${venuetext("seatlimit")}</label><input type="number" class="field" id="seatlimit" min="2" max="${SEATLIMITMAX}" value="${ITEM["seatlimit"]}"></div>
		</div>
		<p class="small muted">${venuetext("editassethint")}</p>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="saveasset" data-clubtableid="${clubtableid}" value="${venuetext("save")}"></div>
	`)
}

// ---------- 協會設定 ----------
function settinghtml(){
	const CLUB=board["club"]
	const EDITED=venueallowed(board["clubrole"],"owner")
	const RADIUS=CLUB["punchradius"]
	let disabled=""
	let limithtml=`<input type="button" class="button primary" data-action="savelimit" value="${venuetext("savelimit")}">`
	let actionhtml=`
		<div class="buttonrow">
			<input type="button" class="button" data-action="uselocation" value="${venuetext("uselocation")}">
			<input type="button" class="button primary" data-action="saverange" value="${venuetext("saverange")}">
		</div>
	`
	if(!EDITED){
		disabled="disabled"
		limithtml=""
		actionhtml=`<p class="note">${venuetext("settingowneronly",{ "name": venueescape(board["owner"]["name"]) })}</p>`
	}
	let centertext=venuetext("rangeunset")
	if(CLUB["configured"]){
		centertext=venuetext("rangeset")
	}
	if(pendinglocation){
		centertext=venuetext("rangepending",{ "meter": venuenumber(Math.round(pendinglocation["accuracy"])) })
	}
	return `
		<section class="panel">
			<div class="panelhead"><h2>${venuetext("limittitle")}</h2></div>
			<p class="muted">${venuetext("limithint")}</p>
			<div class="limitrow">
				<label class="fieldlabel" for="dealinglimit">${venuetext("limitlabel")}</label>
				<input type="number" class="field number" id="dealinglimit" min="10" max="240" step="5" value="${CLUB["dealinglimit"]}" ${disabled}>
				<span>${venuetext("unitminute")}</span>
				${limithtml}
			</div>
		</section>
		<section class="panel section">
			<div class="panelhead"><h2>${venuetext("rangetitle")}</h2></div>
			<div class="rangegrid">
				<svg class="rangemap" viewBox="0 0 320 320" role="img" aria-label="${venuetext("rangetitle")}">
					<circle cx="160" cy="160" r="152" fill="#09090b"></circle>
					<circle id="rangecircle" cx="160" cy="160" r="${RADIUS/500*144}" fill="rgba(5,150,105,0.24)" stroke="#34d399" stroke-width="2"></circle>
					<circle cx="160" cy="160" r="6" fill="#f4f4f5"></circle>
					<text x="160" y="188" fill="#f4f4f5" font-size="14" font-weight="700" text-anchor="middle">${venuetext("rangecenter")}</text>
					<text x="160" y="300" fill="#a1a1aa" font-size="12" text-anchor="middle">${venuetext("rangeouter")}</text>
				</svg>
				<div>
					<p><span class="strong">${venueescape(CLUB["name"])}</span><br><span class="muted">${centertext}</span></p>
					<div class="section">
						<label class="fieldlabel" for="punchradius">${venuetext("radius")} <span class="number" id="radiustext">${RADIUS}</span> ${venuetext("unitmeter")}</label>
						<input type="range" id="punchradius" min="100" max="500" step="50" value="${RADIUS}" ${disabled}>
					</div>
					<div class="section">${actionhtml}</div>
				</div>
			</div>
		</section>
	`
}

// ---------- 座位燈箱 ----------
function seatdialog(tableid,seatno){
	const TABLE=tablebyid(tableid)
	const SESSION=sessionoftable(tableid)
	const SEAT=seatof(tableid,seatno)
	const PLACE=venuetext("seatplace",{ "no": TABLE["no"],"seat": seatno })
	const DATA=`data-tableid="${tableid}" data-seatno="${seatno}"`
	let outkey="eliminate"
	if(SESSION["cashed"]||!SESSION["linkuser"]){
		outkey="leave"
	}
	if(SEAT["player"]){
		let chiphtml=""
		if(SEAT["player"]["chip"]!=null){
			chiphtml="・"+venuetext("chip")+" "+venuenumber(SEAT["player"]["chip"])
		}
		venueopendialog(`
			<h2>${venueescape(SEAT["player"]["name"])}</h2>
			<p class="muted number">${PLACE}${chiphtml}</p>
			<div class="actionpair section">
				<input type="button" class="button large" data-action="moveplayer" ${DATA} value="${venuetext("move")}">
				<input type="button" class="button large danger" data-action="outplayer" ${DATA} value="${venuetext(outkey)}">
			</div>
			<div class="buttonrow"><input type="button" class="button plain" data-action="closedialog" value="${venuetext("close")}"></div>
		`)
	}else if(SEAT["locked"]){
		venueopendialog(`
			<h2>${venuetext("lockedtitle",{ "place": PLACE })}</h2>
			<p class="muted">${venuetext("lockedtext")}</p>
			<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("close")}"><input type="button" class="button primary" data-action="unlockseat" ${DATA} value="${venuetext("unlock")}"></div>
		`)
	}else{
		let html=""
		for(let i=0;i<SESSION["outlist"].length;i=i+1){
			const ITEM=SESSION["outlist"][i]
			let mark=""
			let from=""
			if(i==0){
				mark=`<span class="good">・${venuetext("latest")}</span>`
			}
			if(ITEM["tableno"]&&ITEM["seatno"]){
				from="・"+venuetext("seatplace",{ "no": ITEM["tableno"],"seat": ITEM["seatno"] })
			}
			html=html+`
				<div class="personrow">
					<div><span class="strong">${venueescape(ITEM["name"])}</span><div class="small muted number">${venuetime(ITEM["outtime"])} ${venuetext(outkey)}${from}${mark}</div></div>
					<input type="button" class="button" data-action="pickout" data-index="${i}" ${DATA} aria-label="${venuetext("putback")} ${venueescape(ITEM["name"])}" value="${venuetext("putback")}">
				</div>
			`
		}
		if(!html){
			html=`<p class="note">${venuetext("noout"+outkey)}</p>`
		}
		venueopendialog(`
			<h2>${PLACE}</h2>
			<p class="muted">${venuetext("outlist"+outkey)}</p>
			<div class="outlist">${html}</div>
			<div class="buttonrow"><input type="button" class="button" data-action="lockseat" ${DATA} value="${venuetext("lock")}"><input type="button" class="button plain" data-action="closedialog" value="${venuetext("close")}"></div>
		`)
	}
}

// 放回座位有兩種意義：按錯淘汰（不收費）與付費再入場（會算進獎池），一定要分開選。
function backdialog(tableid,seatno,index){
	const TABLE=tablebyid(tableid)
	const SESSION=sessionoftable(tableid)
	const ITEM=SESSION["outlist"][index]
	const DATA=`data-tableid="${tableid}" data-seatno="${seatno}" data-index="${index}"`
	let reentryhtml=""
	if(SESSION["reentryopened"]&&0<ITEM["reentryremain"]){
		reentryhtml=`
			<div class="choice" role="button" tabindex="0" data-action="backplayer" data-kind="reentry" ${DATA}>
				<span><span class="strong">${venuetext("reentry")}</span><br><span class="small muted">${venuetext("reentryhint",{ "price": venuenumber(SESSION["reentryprice"]),"chip": venuenumber(SESSION["reentrychip"]) })}</span></span>
			</div>
		`
	}else if(SESSION["reentryopened"]){
		reentryhtml=`<p class="note">${venuetext("reentryused")}</p>`
	}
	venueopendialog(`
		<h2>${venuetext("backtitle",{ "name": venueescape(ITEM["name"]),"place": venuetext("seatplace",{ "no": TABLE["no"],"seat": seatno }) })}</h2>
		<div class="choicelist">
			<div class="choice" role="button" tabindex="0" data-action="backplayer" data-kind="restore" ${DATA}>
				<span><span class="strong">${venuetext("restore")}</span><br><span class="small muted">${venuetext("restorehint")}</span></span>
			</div>
			${reentryhtml}
		</div>
		<div class="buttonrow"><input type="button" class="button plain" data-action="seat" data-tableid="${tableid}" data-seatno="${seatno}" value="${venuetext("back")}"></div>
	`)
}

function backplayer(tableid,seatno,index,kind){
	const ITEM=sessionoftable(tableid)["outlist"][index]
	venuesend("POST",AJAXURL+"returntableplayer/"+tableid,{
		"sessionplayerid": ITEM["sessionplayerid"],
		"name": ITEM["name"],
		"seatno": seatno,
		"action": kind
	},venuetext("doneback",{ "name": ITEM["name"],"place": venuetext("seatplace",{ "no": tablebyid(tableid)["no"],"seat": seatno }) }),loadboard)
}

// 同場次其他開放中、還有空位的牌桌；空位多的桌排前面。
function movetargetlist(tableid){
	const SESSION=sessionoftable(tableid)
	let list=[]
	for(let i=0;i<SESSION["tablelist"].length;i=i+1){
		if(SESSION["tablelist"][i]["id"]!=tableid&&0<emptyseatlist(SESSION["tablelist"][i]).length){
			list.push(SESSION["tablelist"][i])
		}
	}
	list.sort(function(first,second){
		return emptyseatlist(second).length-emptyseatlist(first).length
	})
	return list
}

// picked 是隨機抽到的座位；有值時標出來並出現確認按鈕，還沒按確認前不會移動。
function movedialog(tableid,seatno,picked){
	const PLAYER=seatof(tableid,seatno)["player"]
	const LIST=movetargetlist(tableid)
	const DATA=`data-tableid="${tableid}" data-seatno="${seatno}"`
	let html=""
	for(let i=0;i<LIST.length;i=i+1){
		const EMPTYLIST=emptyseatlist(LIST[i])
		let seathtml=""
		for(let j=0;j<EMPTYLIST.length;j=j+1){
			let pickedclass=""
			if(picked&&picked["table"]["id"]==LIST[i]["id"]&&picked["seatno"]==EMPTYLIST[j]){
				pickedclass="picked"
			}
			seathtml=seathtml+`<input type="button" class="button seatbutton number ${pickedclass}" data-action="confirmmove" ${DATA} data-targettableid="${LIST[i]["id"]}" data-targetseatno="${EMPTYLIST[j]}" aria-label="${venuetext("seatplace",{ "no": LIST[i]["no"],"seat": EMPTYLIST[j] })}" value="${venuetext("seatshort",{ "seat": EMPTYLIST[j] })}">`
		}
		html=html+`
			<div class="movetarget">
				<div class="cardhead"><span class="strong">${venuetext("tableno",{ "no": LIST[i]["no"] })}</span><span class="small muted number">${LIST[i]["playercount"]}/${LIST[i]["seatcount"]} ${venuetext("unitperson")}</span></div>
				<div class="buttonrow">${seathtml}</div>
			</div>
		`
	}
	let randomhtml=`<input type="button" class="button primary" data-action="randommove" ${DATA} value="${venuetext("randommove")}">`
	let pickedhtml=""
	if(picked){
		pickedhtml=`<p class="note strong section" role="status">${venuetext("randompicked",{ "place": venuetext("seatplace",{ "no": picked["table"]["no"],"seat": picked["seatno"] }) })}</p>`
		randomhtml=`
			<input type="button" class="button" data-action="randommove" ${DATA} value="${venuetext("randomagain")}">
			<input type="button" class="button primary" data-action="confirmmove" ${DATA} data-targettableid="${picked["table"]["id"]}" data-targetseatno="${picked["seatno"]}" value="${venuetext("confirmmove")}">
		`
	}
	if(!html){
		html=`<p class="note">${venuetext("nomovetarget")}</p>`
		randomhtml=""
	}
	venueopendialog(`
		<h2>${venuetext("movetitle",{ "name": venueescape(PLAYER["name"]) })}</h2>
		<p class="muted">${venuetext("movehint",{ "place": venuetext("seatplace",{ "no": tablebyid(tableid)["no"],"seat": seatno }) })}</p>
		${html}
		${pickedhtml}
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}">${randomhtml}</div>
	`)
}

function randommove(tableid,seatno){
	ptrandomseat(sessionoftable(tableid)["id"],tableid,"#venuedialog",function(error,picked){
		// 等待時燈箱可能已經被關掉，或背景更新後這個座位已經沒有人
		const SEAT=seatof(tableid,seatno)
		if(venuedialogopened()&&SEAT&&SEAT["player"]){
			if(picked){
				movedialog(tableid,seatno,picked)
			}else if(error){
				venueshowerror(pterror(error))
			}else{
				venueshowerror(venuetext("nomovetarget"))
			}
		}
	})
}

function confirmmove(tableid,seatno,targettableid,targetseatno){
	const PLAYER=seatof(tableid,seatno)["player"]
	venuesend("POST",AJAXURL+"movetableplayer/"+tableid,{
		"sessionplayerid": PLAYER["sessionplayerid"],
		"seatno": seatno,
		"targettableid": targettableid,
		"targetseatno": targetseatno
	},"",function(data){
		const TARGET=tablebyid(data["targettableid"])
		if(TARGET){
			pttoast(venuetext("donemove",{ "name": PLAYER["name"],"place": venuetext("seatplace",{ "no": TARGET["no"],"seat": data["targetseatno"] }) }),"success")
		}
		loadboard()
	},{ "ERROR_request_data_type_error": venuetext("seatchanged") })
}

function outdialog(tableid,seatno){
	const SESSION=sessionoftable(tableid)
	const PLAYER=seatof(tableid,seatno)["player"]
	let outkey="eliminate"
	let chiphtml=""
	if(SESSION["cashed"]||!SESSION["linkuser"]){
		outkey="leave"
	}
	if(PLAYER["chip"]!=null){
		chiphtml=`<dt>${venuetext("currentchip")}</dt><dd>${venuenumber(PLAYER["chip"])}</dd>`
	}
	venueopendialog(`
		<h2>${venuetext(outkey+"title",{ "name": venueescape(PLAYER["name"]) })}</h2>
		<p class="muted">${venuetext(outkey+"text")}</p>
		<dl class="factlist number">
			<dt>${venuetext("seatlabel")}</dt><dd>${venuetext("seatplace",{ "no": tablebyid(tableid)["no"],"seat": seatno })}</dd>
			${chiphtml}
		</dl>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button destructive" data-action="confirmout" data-kind="${outkey}" data-tableid="${tableid}" data-seatno="${seatno}" value="${venuetext(outkey)}"></div>
	`)
}

// 停用還有玩家的桌：一起移到同場次其他桌；位子不夠就不能停用。
function closetabledialog(tableid){
	const TABLE=tablebyid(tableid)
	const DEALER=dealerof(tableid)
	const LIST=movetargetlist(tableid)
	let empty=0
	for(let i=0;i<LIST.length;i=i+1){
		empty=empty+emptyseatlist(LIST[i]).length
	}
	let text=venuetext("closekeep")
	let button=venuetext("disable")
	if(DEALER){
		text=venuetext("closedealer",{ "name": venueescape(DEALER["name"]) })+text
	}
	if(0<TABLE["playercount"]){
		text=venuetext("closemove",{ "count": TABLE["playercount"] })+text
		button=venuetext("closemovebutton")
	}
	let buttonhtml=`<input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="confirmclose" data-tableid="${tableid}" value="${button}">`
	if(empty<TABLE["playercount"]){
		text=venuetext("closefull",{ "count": TABLE["playercount"],"empty": empty })
		buttonhtml=`<input type="button" class="button primary" data-action="closedialog" value="${venuetext("gotit")}">`
	}
	venueopendialog(`<h2>${venuetext("closetitle",{ "no": TABLE["no"] })}</h2><p class="muted">${text}</p><div class="buttonrow">${buttonhtml}</div>`)
}

// ---------- 人力燈箱 ----------
function assign(staffuserid,tableid){
	const STAFF=staffbyid(staffuserid)
	const TABLE=tablebyid(tableid)
	if(assignallowed(tableid)){
		pickedtableid=0
		venuesend("POST",AJAXURL+"assignstafftable/"+tableid,{ "staffuserid": staffuserid,"replaceed": true },venuetext("doneassign",{ "name": STAFF["name"],"no": TABLE["no"] }),loadboard)
	}else{
		pickedtableid=0
		render()
		venuerequest({ "kind": "dealerchange","tableid": tableid,"staffuserid": staffuserid })
	}
}

function persondialog(tableid){
	let html=""
	for(let i=0;i<board["stafflist"].length;i=i+1){
		const STAFF=board["stafflist"][i]
		let blocked="blocked"
		let disabled="disabled"
		let text=venuetext("offcannot")
		if(STAFF["state"]=="idle"){
			blocked=""
			disabled=""
			text=venuetext("kindidle")+" "+venueduration(STAFF["minute"])
		}
		if(STAFF["state"]=="rest"){
			text=venuetext("kindrest")+" "+venueduration(STAFF["minute"])
		}
		if(STAFF["state"]!="table"){
			html=html+`<label class="choice ${blocked}"><input type="radio" name="person" value="${STAFF["staffuserid"]}" ${disabled}><span><span class="strong">${venueescape(STAFF["name"])}</span><br><span class="small muted number">${text}</span></span></label>`
		}
	}
	if(!html){
		html=`<p class="note">${venuetext("nocandidate")}</p>`
	}
	venueopendialog(`
		<h2>${venuetext("whodeal",{ "no": tablebyid(tableid)["no"] })}</h2>
		<div class="choicelist">${html}</div>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="confirmperson" data-tableid="${tableid}" value="${assignlabel(tableid,venuetext("puton"))}"></div>
	`)
}

function staffdialog(staffuserid){
	const STAFF=staffbyid(staffuserid)
	const MANAGED=venueallowed(board["role"],"assistant")
	const NAME=venueescape(STAFF["name"])
	const DATA=`data-staffuserid="${staffuserid}"`
	const CLOSE=`<input type="button" class="button" data-action="closedialog" value="${venuetext("close")}">`
	if(STAFF["state"]=="off"){
		let buttonhtml=""
		let reasonhtml=""
		if(MANAGED){
			reasonhtml=`<div class="section"><label class="fieldlabel" for="proxyreason">${venuetext("proxyreason")}</label><input type="text" class="field" id="proxyreason" maxlength="200" placeholder="${venuetext("proxyreasonhint")}"></div>`
			buttonhtml=`<input type="button" class="button primary" data-action="proxystart" ${DATA} value="${venuetext("proxystart")}">`
		}
		venueopendialog(`<h2>${venuetext("offtitle",{ "name": NAME })}</h2><p class="muted">${venuetext(MANAGED?"offtextmanage":"offtext")}</p>${reasonhtml}<div class="buttonrow">${CLOSE}${buttonhtml}</div>`)
	}else if(STAFF["state"]=="rest"){
		let buttonhtml=""
		if(MANAGED){
			buttonhtml=`<input type="button" class="button plain" data-action="proxyend" ${DATA} value="${venuetext("proxyend")}"><input type="button" class="button primary" data-action="proxyresume" ${DATA} value="${venuetext("proxyresume")}">`
		}
		venueopendialog(`<h2>${venuetext("resttitle",{ "name": NAME })}</h2><p class="muted">${venuetext("resttext",{ "time": venueduration(STAFF["minute"]) })}</p><div class="buttonrow">${CLOSE}${buttonhtml}</div>`)
	}else{
		const LIST=opentablelist()
		let html=""
		for(let i=0;i<LIST.length;i=i+1){
			const DEALER=dealerof(LIST[i]["id"])
			if(DEALER!=STAFF){
				let text=venuetext("dealermissing")
				if(DEALER){
					text=venuetext("replacename",{ "name": venueescape(DEALER["name"]) })
				}
				html=html+`<label class="choice"><input type="radio" name="table" value="${LIST[i]["id"]}"><span><span class="strong">${venuetext("tableno",{ "no": LIST[i]["no"] })}</span><br><span class="small muted">${text}</span></span></label>`
			}
		}
		if(!html){
			html=`<p class="note">${venuetext("nosessiontitle")}</p>`
		}
		let managehtml=""
		let label=venuetext("requestprefix",{ "action": venuetext("arrange") })
		if(MANAGED){
			label=venuetext("arrange")
			managehtml=`<input type="button" class="button plain" data-action="proxyend" ${DATA} value="${venuetext("proxyend")}">`
			if(STAFF["state"]=="table"){
				managehtml=`<input type="button" class="button plain" data-action="release" ${DATA} value="${venuetext("release")}">`
			}
		}
		venueopendialog(`
			<h2>${venuetext("arrangetitle",{ "name": NAME })}</h2>
			<div class="choicelist">${html}</div>
			<div class="buttonrow">${managehtml}<input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="confirmtable" ${DATA} value="${label}"></div>
		`)
	}
}

// 補下班卡：預設現在；忘了打卡時可以往前補，但不能早於最後一段工作的開始（後端會擋）。
function endshiftdialog(staffuserid){
	const STAFF=staffbyid(staffuserid)
	venueopendialog(`
		<h2>${venuetext("proxyendtitle",{ "name": venueescape(STAFF["name"]) })}</h2>
		<p class="muted">${venuetext("proxyendtext",{ "time": venuetime(STAFF["shiftstarttime"]) })}</p>
		<div class="section"><label class="fieldlabel" for="proxyendtime">${venuetext("proxyendtime")}</label><input type="datetime-local" class="field" id="proxyendtime" value="${ptformatdatetime(board["now"]).substring(0,16).replace(" ","T")}"></div>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button primary" data-action="confirmproxyend" data-staffuserid="${staffuserid}" value="${venuetext("proxyend")}"></div>
	`)
}

// ---------- 畫面組裝 ----------
function contenthtml(){
	let html=""
	if(loadstate=="loading"){
		html=venueskeleton()
	}else if(loadstate=="error"){
		html=`<section class="panel statusmessage"><h2>${venuetext("loadfailtitle")}</h2><p>${venuetext("loadfailtext")}</p><input type="button" class="button primary" data-action="retry" value="${venuetext("retry")}"></section>`
	}else if(tab=="asset"){
		html=assethtml()
	}else if(tab=="setting"){
		html=settinghtml()
	}else{
		html=floorhtml()
	}
	return html
}

function render(){
	const VENUE=currentvenue()
	const FOCUS=document.activeElement
	let focusid=""
	if(FOCUS&&FOCUS.closest("#venueapp")){
		focusid=FOCUS.id
	}
	document.title=venuetext("managetitle")+" - PokerTrace"
	let html=""
	if(!VENUE&&loadstate=="ready"){
		html=`${venuehead()}<section class="panel statusmessage"><h2>${venuetext("novenuetitle")}</h2><p>${venuetext("novenuetext")}</p><a href="clublist.html" class="button primary">${venuetext("goclub")}</a></section>`
	}else if(VENUE&&!venueallowed(VENUE["role"],"floor")){
		html=`${venuehead()}<section class="panel statusmessage"><h2>${venuetext("dealerblocktitle")}</h2><p>${venuetext("dealerblocktext",{ "role": venuerole(VENUE["role"]) })}</p><a href="dealercontrol.html" class="button primary">${venuetext("godealer")}</a></section>`
	}else{
		let tablist=[["floor","tabfloor"],["asset","tabasset"],["setting","tabsetting"]]
		// 只在單一場次受聘的人看不到協會層的牌桌與設定
		if(VENUE&&VENUE["limited"]){
			tablist=[]
		}
		let tabhtml=""
		for(let i=0;i<tablist.length;i=i+1){
			let current=""
			if(tablist[i][0]==tab){
				current="current"
			}
			tabhtml=tabhtml+`<input type="button" class="tab ${current}" data-action="tab" data-tab="${tablist[i][0]}" aria-pressed="${tablist[i][0]==tab}" value="${venuetext(tablist[i][1])}">`
		}
		if(tabhtml){
			tabhtml=`<div class="tablist">${tabhtml}</div>`
		}
		html=`${venuehead()}${tabhtml}<div class="section">${contenthtml()}</div>`
	}
	innerhtml("#venueapp",html,false)
	venuemeasure()
	if(focusid&&domgetid(focusid)){
		domgetid(focusid).focus()
	}
}

function venuehead(){
	let optionhtml=""
	for(let i=0;i<venuelist.length;i=i+1){
		let mark=""
		if(String(venuelist[i]["id"])==String(clubid)){
			mark="selected"
		}
		optionhtml=optionhtml+`<option value="${venuelist[i]["id"]}" ${mark}>${venueescape(venuelist[i]["name"])}</option>`
	}
	let selecthtml=""
	if(optionhtml){
		selecthtml=`<select class="field" id="clubselect" aria-label="${venuetext("chooseclub")}">${optionhtml}</select>`
	}
	return `<div class="pagehead"><h1>${venuetext("managetitle")}</h1>${selecthtml}</div>`
}

// ---------- 載入 ----------
function loadboard(){
	const VENUE=currentvenue()
	if(VENUE&&venueallowed(VENUE["role"],"floor")){
		requestno=requestno+1
		const NO=requestno
		ajax("GET",AJAXURL+"getvenueboard/"+clubid,function(event,data){
			// 切換協會或連續操作時，只採用最後一次請求的結果
			if(NO==requestno){
				if(data["success"]){
					board=data["data"]
					if(!tablebyid(pickedtableid)){
						pickedtableid=0
					}
					if(VENUE["limited"]){
						loadstate="ready"
						render()
					}else{
						loadasset(NO)
					}
				}else if(!board){
					loadstate="error"
					render()
				}
			}
		},null,[
			["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
		],{
			"silent": true
		})
	}else{
		loadstate="ready"
		render()
	}
}

function loadasset(no){
	ajax("GET",AJAXURL+"getclubtablelist/"+clubid,function(event,data){
		if(no==requestno){
			if(data["success"]){
				assetlist=data["data"]
				let list=[]
				for(let i=0;i<assetlist.length;i=i+1){
					if(0<=selectedlist.indexOf(assetlist[i]["id"])&&!assetlist[i]["disabled"]&&!assetlist[i]["sessionid"]){
						list.push(assetlist[i]["id"])
					}
				}
				selectedlist=list
				loadstate="ready"
				if(tab=="asset"&&!linkablelist){
					loadlinkable(render)
				}
			}else if(loadstate!="ready"){
				loadstate="error"
			}
			render()
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"silent": true
	})
}

function loadvenue(){
	loadstate="loading"
	render()
	ajax("GET",AJAXURL+"getvenuelist",function(event,data){
		if(data["success"]){
			venuelist=data["data"]
			if(!currentvenue()&&0<venuelist.length){
				clubid=String(venuelist[0]["id"])
				// 預設停在有權限管理的那個協會，不要一進來就看到「權限不足」
				for(let i=venuelist.length-1;0<=i;i=i-1){
					if(venueallowed(venuelist[i]["role"],"floor")){
						clubid=String(venuelist[i]["id"])
					}
				}
			}
			loadboard()
		}else{
			loadstate="error"
			render()
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"silent": true
	})
}

function checkedvalue(name){
	const ELEMENT=document.querySelector(`#venuedialog input[name="${name}"]:checked`)
	let value=0
	if(ELEMENT){
		value=Number(ELEMENT.value)
	}
	return value
}

function assetaction(action,clubtableid){
	const ITEM=assetbyid(clubtableid)
	if(!venueallowed(board["clubrole"],"assistant")){
		venuepermission(venuetext("actionasset"),"assistant",board["clubrole"],board["contact"],{ "kind": "clubtable","clubid": clubid })
	}else if(action=="newasset"){
		newassetdialog()
	}else if(action=="editasset"){
		editassetdialog(clubtableid)
	}else if(ITEM["sessionid"]){
		venueopendialog(`<h2>${venuetext("assetusedtitle",{ "no": ITEM["no"] })}</h2><p class="muted">${venuetext("assetusedtext",{ "name": venueescape(ITEM["sessionname"]) })}</p><div class="buttonrow"><input type="button" class="button primary" data-action="closedialog" value="${venuetext("gotit")}"></div>`)
	}else if(action=="toggleasset"){
		let key="doneassetdisable"
		if(ITEM["disabled"]){
			key="doneassetenable"
		}
		venuesend("PUT",AJAXURL+"editclubtable/"+clubtableid,{ "disabled": !ITEM["disabled"] },venuetext(key,{ "no": ITEM["no"] }),loadboard)
	}else{
		venueopendialog(`<h2>${venuetext("deleteassettitle",{ "no": ITEM["no"] })}</h2><p class="muted">${venuetext("deleteassettext")}</p><div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("cancel")}"><input type="button" class="button destructive" data-action="confirmdeleteasset" data-clubtableid="${clubtableid}" value="${venuetext("delete")}"></div>`)
	}
}

function runstaffaction(action,staffuserid){
	const STAFF=staffbyid(staffuserid)
	if(action=="release"){
		pickedtableid=0
		venuesend("POST",AJAXURL+"releasestafftable/"+STAFF["tablestaffid"],{},venuetext("donerelease",{ "name": STAFF["name"] }),loadboard)
	}else if(action=="proxystart"){
		venuesend("POST",AJAXURL+"startstaffshift",{ "staffuserid": staffuserid,"clubid": Number(clubid),"ps": getvalue("proxyreason") },venuetext("doneproxystart",{ "name": STAFF["name"] }),loadboard)
	}else if(action=="proxyresume"){
		venuesend("POST",AJAXURL+"resumestaffshift",{ "staffuserid": staffuserid },venuetext("doneproxyresume",{ "name": STAFF["name"] }),loadboard)
	}else if(action=="proxyend"){
		endshiftdialog(staffuserid)
	}else if(action=="confirmproxyend"){
		const VALUE=getvalue("proxyendtime")
		let body={ "staffuserid": staffuserid }
		// 沒改時間就用後端的現在，免得差幾秒被當成早於最後一段
		if(VALUE&&VALUE!=ptformatdatetime(board["now"]).substring(0,16).replace(" ","T")){
			body["endtime"]=VALUE.replace("T"," ")+":00"
		}
		venuesend("POST",AJAXURL+"endstaffshift",body,venuetext("doneproxyend",{ "name": STAFF["name"] }),loadboard)
	}
}

function runaction(data){
	const ACTION=data["action"]
	const TABLEID=Number(data["tableid"]||0)
	const SEATNO=Number(data["seatno"]||0)
	const STAFFUSERID=Number(data["staffuserid"]||0)
	const CLUBTABLEID=Number(data["clubtableid"]||0)
	if(ACTION=="closedialog"){
		venueclosedialog()
	}else if(ACTION=="sendrequest"){
		venuerequest({ "kind": data["kind"],"clubid": data["clubid"] })
	}else if(ACTION=="retry"){
		loadvenue()
	}else if(ACTION=="tab"){
		tab=data["tab"]
		pickedtableid=0
		pendinglocation=null
		render()
		if(tab=="asset"){
			loadlinkable(render)
		}
	}else if(ACTION=="linksession"){
		loadlinkable(linksessiondialog)
	}else if(ACTION=="savelink"){
		const CHECKLIST=document.querySelectorAll("#venuedialog .linkcheck:checked")
		const SELECT=domgetid("linksession")
		let idlist=[]
		for(let i=0;i<CHECKLIST.length;i=i+1){
			idlist.push(Number(CHECKLIST[i].value))
		}
		if(0<idlist.length){
			venuesend("POST",AJAXURL+"addclubtable/"+SELECT.value,{ "clubtableidlist": idlist },venuetext("doneadd",{ "count": idlist.length,"name": SELECT.options[SELECT.selectedIndex].textContent }),loadboard)
		}else{
			venueshowerror(venuetext("linkneedtable"))
		}
	}else if(ACTION=="floorview"){
		floorview=data["view"]
		weblsset(WEBLSNAME+"venueview",floorview)
		pickedtableid=0
		render()
	}else if(ACTION=="toggleplayer"){
		playershowed=!playershowed
		weblsset(WEBLSNAME+"venueplayer",playershowed?"show":"hide")
		render()
	}else if(ACTION=="picktable"){
		pickedtableid=TABLEID
		render()
	}else if(ACTION=="assign"){
		assign(STAFFUSERID,TABLEID)
	}else if(ACTION=="chooseperson"){
		persondialog(TABLEID)
	}else if(ACTION=="choosetable"){
		staffdialog(STAFFUSERID)
	}else if(ACTION=="confirmperson"){
		if(checkedvalue("person")){
			assign(checkedvalue("person"),TABLEID)
		}else{
			venueshowerror(venuetext("pickperson"))
		}
	}else if(ACTION=="confirmtable"){
		if(checkedvalue("table")){
			assign(STAFFUSERID,checkedvalue("table"))
		}else{
			venueshowerror(venuetext("picktablefirst"))
		}
	}else if(ACTION=="release"||ACTION=="proxystart"||ACTION=="proxyresume"||ACTION=="proxyend"||ACTION=="confirmproxyend"){
		runstaffaction(ACTION,STAFFUSERID)
	}else if(ACTION=="seat"){
		seatdialog(TABLEID,SEATNO)
	}else if(ACTION=="lockseat"||ACTION=="unlockseat"){
		venuesend("PUT",AJAXURL+"lockseat/"+TABLEID,{ "seatno": SEATNO,"locked": ACTION=="lockseat" },venuetext("done"+ACTION,{ "place": venuetext("seatplace",{ "no": tablebyid(TABLEID)["no"],"seat": SEATNO }) }),loadboard)
	}else if(ACTION=="pickout"){
		const SESSION=sessionoftable(TABLEID)
		if(SESSION["cashed"]||!SESSION["linkuser"]){
			backplayer(TABLEID,SEATNO,Number(data["index"]),"restore")
		}else{
			backdialog(TABLEID,SEATNO,Number(data["index"]))
		}
	}else if(ACTION=="backplayer"){
		backplayer(TABLEID,SEATNO,Number(data["index"]),data["kind"])
	}else if(ACTION=="moveplayer"){
		movedialog(TABLEID,SEATNO,null)
	}else if(ACTION=="randommove"){
		randommove(TABLEID,SEATNO)
	}else if(ACTION=="confirmmove"){
		confirmmove(TABLEID,SEATNO,data["targettableid"],Number(data["targetseatno"]))
	}else if(ACTION=="outplayer"){
		outdialog(TABLEID,SEATNO)
	}else if(ACTION=="confirmout"){
		const PLAYER=seatof(TABLEID,SEATNO)["player"]
		venuesend("POST",AJAXURL+"eliminatetableplayer/"+TABLEID,{ "sessionplayerid": PLAYER["sessionplayerid"],"seatno": SEATNO },venuetext("done"+data["kind"],{ "name": PLAYER["name"] }),loadboard)
	}else if(ACTION=="closetable"){
		closetabledialog(TABLEID)
	}else if(ACTION=="confirmclose"){
		const NO=tablebyid(TABLEID)["no"]
		pickedtableid=0
		venuesend("POST",AJAXURL+"closetable/"+TABLEID,{ "closed": true,"moveplayered": true },"",function(result){
			let key="doneclose"
			if(0<result["movecount"]){
				key="doneclosemove"
			}
			pttoast(venuetext(key,{ "no": NO,"count": result["movecount"] }),"success")
			loadboard()
		})
	}else if(ACTION=="reopentable"){
		venuesend("POST",AJAXURL+"closetable/"+TABLEID,{ "closed": false },venuetext("donereopen",{ "no": data["no"] }),loadboard)
	}else if(ACTION=="newasset"||ACTION=="editasset"||ACTION=="toggleasset"||ACTION=="deleteasset"){
		assetaction(ACTION,CLUBTABLEID)
	}else if(ACTION=="savenewasset"){
		venuesend("POST",AJAXURL+"newclubtable/"+clubid,{ "startno": getvalue("startno"),"endno": getvalue("endno"),"seatlimit": getvalue("seatlimit") },venuetext("donenewasset"),loadboard)
	}else if(ACTION=="saveasset"){
		venuesend("PUT",AJAXURL+"editclubtable/"+CLUBTABLEID,{ "no": getvalue("assetno"),"seatlimit": getvalue("seatlimit") },venuetext("donesave"),loadboard)
	}else if(ACTION=="confirmdeleteasset"){
		venuesend("DELETE",AJAXURL+"deleteclubtable/"+CLUBTABLEID,{},venuetext("donedeleteasset"),loadboard)
	}else if(ACTION=="addtosession"){
		const COUNT=selectedlist.length
		const SELECT=domgetid("targetsession")
		venuesend("POST",AJAXURL+"addclubtable/"+SELECT.value,{ "clubtableidlist": selectedlist },venuetext("doneadd",{ "count": COUNT,"name": SELECT.options[SELECT.selectedIndex].textContent }),function(){
			selectedlist=[]
			loadboard()
		})
	}else if(ACTION=="savelimit"){
		const VALUE=Number(getvalue("dealinglimit"))
		if(10<=VALUE&&VALUE<=240){
			venuesend("PUT",AJAXURL+"editclubsetting/"+clubid,{ "dealinglimit": VALUE },venuetext("donelimit",{ "minute": VALUE }),loadboard)
		}else{
			venueshowerror(venuetext("limitinvalid"))
		}
	}else if(ACTION=="uselocation"){
		const LOADINGID=ptloadingstart("#venueapp")
		ptgetlocation(function(location){
			ptloadingend(LOADINGID)
			const RADIUS=getvalue("punchradius")
			board["club"]["punchradius"]=Number(RADIUS)
			pendinglocation=location
			render()
		},function(errorkey){
			ptloadingend(LOADINGID)
			venueshowerror(pterror(errorkey))
		})
	}else if(ACTION=="saverange"){
		let body={ "punchradius": Number(getvalue("punchradius")) }
		if(pendinglocation){
			body["latitude"]=pendinglocation["latitude"]
			body["longitude"]=pendinglocation["longitude"]
		}
		if(pendinglocation||board["club"]["configured"]){
			venuesend("PUT",AJAXURL+"editclubsetting/"+clubid,body,venuetext("donerange"),function(){
				pendinglocation=null
				loadboard()
			})
		}else{
			venueshowerror(venuetext("rangeneedcenter"))
		}
	}
}

document.addEventListener("click",function(event){
	const ELEMENT=event.target.closest(".venue [data-action]")
	if(ELEMENT&&!ELEMENT.disabled){
		runaction(ELEMENT.dataset)
	}
})

document.addEventListener("input",function(event){
	if(event.target.id=="punchradius"){
		innertext("#radiustext",event.target.value,false)
		domgetid("rangecircle").setAttribute("r",Number(event.target.value)/500*144)
	}
})

document.addEventListener("change",function(event){
	const ELEMENT=event.target
	if(ELEMENT.id=="clubselect"){
		clubid=ELEMENT.value
		board=null
		assetlist=[]
		selectedlist=[]
		linkablelist=null
		targetsessionid=""
		pickedtableid=0
		pendinglocation=null
		loadstate="loading"
		tab="floor"
		history.replaceState(null,"","tablemanage.html?clubid="+encodeURIComponent(clubid))
		render()
		loadboard()
	}else if(ELEMENT.id=="targetsession"||ELEMENT.id=="linksession"){
		targetsessionid=ELEMENT.value
	}else if(ELEMENT.classList.contains("assetcheck")){
		const CLUBTABLEID=Number(ELEMENT.dataset.clubtableid)
		if(ELEMENT.checked){
			selectedlist.push(CLUBTABLEID)
		}else{
			selectedlist.splice(selectedlist.indexOf(CLUBTABLEID),1)
		}
		render()
		const CHECK=document.querySelector(`.assetcheck[data-clubtableid="${CLUBTABLEID}"]`)
		if(CHECK){
			CHECK.focus()
		}
	}
})

// 現場畫面定時更新。填表、開著燈箱、挑人途中都不更新，免得手上的東西被換掉。
setInterval(function(){
	if(!document.hidden&&loadstate=="ready"&&tab=="floor"&&board&&!venuedialogopened()&&pickedtableid==0){
		loadboard()
	}
},REFRESHMS)

loadvenue()
