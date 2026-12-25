// 發牌員控制：只有本人的本班紀錄、打卡與協會牌桌列表，不會出現其他發牌員的資料。
// 畫面依據 ai/artifacts/牌桌管理與發牌員控制/mockups/。
const REFRESHMS=20000

let control=null
let loadstate="loading"
let punchlocation=null
let rangelist=[]
// 位置狀態：unknown 還沒問過 / checking 定位中 / ready 有結果 / denied 不允許或失敗
let locationstate="unknown"
let locationerror=""
let lefted=false
let chosenclubid=0
let requestno=0

function working(){
	const STATE=control["state"]
	return STATE=="table"||STATE=="idle"||STATE=="rest"
}

function inrangelist(){
	let list=[]
	for(let i=0;i<rangelist.length;i=i+1){
		if(rangelist[i]["inranged"]){
			list.push(rangelist[i])
		}
	}
	return list
}

function nearestrange(){
	let nearest=null
	for(let i=0;i<rangelist.length;i=i+1){
		if(rangelist[i]["configured"]&&(!nearest||rangelist[i]["distance"]<nearest["distance"])){
			nearest=rangelist[i]
		}
	}
	return nearest
}

function configuredcount(){
	let count=0
	for(let i=0;i<control["clublist"].length;i=i+1){
		if(control["clublist"][i]["configured"]){
			count=count+1
		}
	}
	return count
}

function currentsegment(){
	const LIST=control["shift"]["segmentlist"]
	return LIST[LIST.length-1]
}

// 目前要顯示哪一種畫面。未上班時由位置決定，上班後以後端狀態為準。
function viewstate(){
	let state=control["state"]
	if(state=="off"){
		state="nolocation"
		if(configuredcount()<1){
			state="norange"
		}else if(locationstate=="checking"){
			state="checking"
		}else if(locationstate=="ready"){
			const COUNT=inrangelist().length
			state="outside"
			if(COUNT==1){
				state="off"
			}else if(1<COUNT){
				state="overlap"
			}
		}
	}else if(lefted&&state!="table"&&state!="unemployed"){
		state="left"
	}
	return state
}

function headlinedata(state){
	let data={ "title": venuetext("dealer"+state+"title"),"detail": venuetext("dealer"+state+"text") }
	if(state=="off"){
		data["detail"]=venuetext("dealerofftext",{ "name": inrangelist()[0]["name"] })
	}else if(state=="outside"){
		const NEAREST=nearestrange()
		if(NEAREST){
			data["detail"]=venuetext("dealeroutsidetext",{ "name": NEAREST["name"],"distance": venuenumber(Math.round(NEAREST["distance"])),"radius": NEAREST["radius"] })
		}
	}else if(state=="norange"){
		data["detail"]=venuetext("dealernorangetext",{ "name": control["club"]["ownername"] })
	}else if(state=="nolocation"&&locationerror){
		data["detail"]=pterror(locationerror)
	}
	return data
}

function actionhtml(state){
	const START=`<input type="button" class="button primary large" data-action="start" value="${venuetext("clockin")}">`
	const END=`<input type="button" class="button large" data-action="end" value="${venuetext("clockout")}">`
	let html=START
	if(state=="table"||state=="idle"){
		html=`<div class="actionpair"><input type="button" class="button large" data-action="break" value="${venuetext("takebreak")}">${END}</div>`
	}else if(state=="rest"){
		html=`<div class="actionpair"><input type="button" class="button primary large" data-action="resume" value="${venuetext("endbreak")}">${END}</div>`
	}else if(state=="left"){
		html=`<input type="button" class="button primary large" data-action="askend" value="${venuetext("askend")}"><input type="button" class="button plain" data-action="relocate" value="${venuetext("cameback")}">`
	}else if(state=="outside"){
		html=`<input type="button" class="button large" data-action="locate" value="${venuetext("relocate")}"><input type="button" class="button plain" data-action="askstart" value="${venuetext("askstart")}">`
	}else if(state=="nolocation"){
		html=`<input type="button" class="button primary large" data-action="locate" value="${venuetext("allowlocation")}">`
		if(locationstate=="denied"){
			html=html+`<div class="actionpair"><input type="button" class="button plain" data-action="locationhelp" value="${venuetext("locationhelp")}"><input type="button" class="button plain" data-action="askstart" value="${venuetext("askstartshort")}"></div>`
		}
	}else if(state=="checking"){
		html=`<input type="button" class="button large" value="${venuetext("locating")}" disabled>`
	}else if(state=="overlap"){
		const LIST=inrangelist()
		let choicehtml=""
		for(let i=0;i<LIST.length;i=i+1){
			let checked=""
			if(LIST[i]["clubid"]==chosenclubid||(chosenclubid==0&&i==0)){
				checked="checked"
			}
			choicehtml=choicehtml+`<label class="choice"><input type="radio" name="clubchoice" value="${LIST[i]["clubid"]}" ${checked}><span><span class="strong">${venueescape(LIST[i]["name"])}</span><br><span class="small muted">${venuerole("owner")} ${venueescape(LIST[i]["ownername"])}</span></span></label>`
		}
		html=choicehtml+START
	}else if(state=="norange"){
		html=`<input type="button" class="button primary large" data-action="askrange" value="${venuetext("askrange")}">`
	}
	return `<div class="actionstack">${html}</div>`
}

function totalof(kind){
	const LIST=control["shift"]["segmentlist"]
	let minute=0
	for(let i=0;i<LIST.length;i=i+1){
		if(LIST[i]["kind"]==kind){
			minute=minute+LIST[i]["minute"]
		}
	}
	return minute
}

function tablelisthtml(){
	let html=""
	for(let i=0;i<control["tablelist"].length;i=i+1){
		const ITEM=control["tablelist"][i]
		let text=venuetext("assetfree")
		let mine=""
		if(ITEM["sessionname"]){
			text=venueescape(ITEM["sessionname"])
		}
		if(ITEM["mined"]){
			mine=`<span class="good strong">${venuetext("youhere")}</span>`
		}
		html=html+`<li class="personrow"><div><span class="strong">${venuetext("tableno",{ "no": ITEM["no"] })}</span><div class="small muted">${text}</div></div>${mine}</li>`
	}
	if(html){
		html=`<ul>${html}</ul>`
	}else{
		html=`<p class="note">${venuetext("noassettitle")}</p>`
	}
	let name=venuetext("tabasset")
	if(control["club"]){
		name=venueescape(control["club"]["name"])+"・"+name
	}
	return `<section class="section"><h2>${name}</h2>${html}</section>`
}

function shifthtml(){
	const LIST=control["shift"]["segmentlist"]
	let html=""
	for(let i=LIST.length-1;0<=i;i=i-1){
		const ITEM=LIST[i]
		let live=""
		let detail=""
		if(ITEM["kind"]=="table"){
			detail=`<div class="small">${venueescape(ITEM["sessionname"])}</div>`
		}
		if(i==LIST.length-1){
			live="live"
			if(ITEM["kind"]!="table"){
				detail=`<div class="small">${venuetext("dealer"+ITEM["kind"]+"text")}</div>`
			}
		}
		// 開始時間 = 現在往回推幾分鐘，與後端同一把時鐘
		const START=(minuteofday(control["now"])-ITEM["startago"]%1440+1440)%1440
		html=html+`
			<li class="streamitem">
				<span class="small muted number">${clocktext(START)}</span>
				<div class="streamblock ${ITEM["kind"]} ${live}" data-height="${Math.min(280,Math.max(44,ITEM["minute"]*1.6))}">
					<div class="streamhead"><span class="strong">${venuesegmentlabel(ITEM)}</span><span class="number">${venueduration(ITEM["minute"])}</span></div>
					${detail}
				</div>
			</li>
		`
	}
	return `
		<h2>${venuetext("shifttitle")}</h2>
		<div class="totalrow number">
			<div><span class="small muted">${venuetext("dealing")}</span><strong>${venueduration(totalof("table"))}</strong></div>
			<div><span class="small muted">${venuetext("break")}</span><strong>${venueduration(totalof("rest"))}</strong></div>
			<div><span class="small muted">${venuetext("clockedin")}</span><strong>${venuetime(control["shift"]["starttime"])}</strong></div>
		</div>
		<ol class="stream">${html}</ol>
	`
}

function minuteofday(value){
	const TEXT=venuetime(value)
	return Number(TEXT.substring(0,2))*60+Number(TEXT.substring(3,5))
}

function clocktext(minute){
	return String(Math.floor(minute/60)).padStart(2,"0")+":"+String(minute%60).padStart(2,"0")
}

function render(){
	document.title=venuetext("dealertitle")+" - PokerTrace"
	const ELEMENT=domgetid("venueapp")
	let html=venueskeleton()
	let docked=false
	if(loadstate=="error"){
		html=`<div class="statusmessage"><h2>${venuetext("loadfailtitle")}</h2><p>${venuetext("dealerloadfail")}</p><input type="button" class="button primary" data-action="retry" value="${venuetext("retry")}"></div>`
	}else if(loadstate=="ready"){
		const STATE=viewstate()
		if(STATE=="unemployed"){
			html=`<div class="statusmessage"><h2>${venuetext("unemployedtitle")}</h2><p>${venuetext("unemployedtext")}</p><p class="strong number">${venuetext("yourid")} ${venueescape(control["playerid"])}</p></div>`
		}else{
			const DATA=headlinedata(STATE)
			let body=`<div class="focusview"><h2>${DATA["title"]}</h2><p class="muted">${venueescape(DATA["detail"])}</p></div>`
			let message=""
			docked=true
			if(working()){
				body=shifthtml()
			}
			if(STATE=="left"){
				message=`<p class="dockmessage warn">${venuetext("leftmessage")}</p>`
			}
			html=`${body}${tablelisthtml()}<div class="dock"><div>${message}${actionhtml(STATE)}</div></div>`
		}
	}
	ELEMENT.classList.toggle("docked",docked)
	// 手機版站台會把第一個 h1 搬到頁首，所以 h1 固定放頁名，狀態用 h2
	innerhtml("#venueapp",`<h1>${venuetext("dealertitle")}</h1>${html}`,false)
	venuemeasure()
}

// ---------- 定位 ----------
function checkrange(done){
	ajax("POST",AJAXURL+"checkpunchrange",function(event,data){
		if(data["success"]){
			rangelist=data["data"]
			locationstate="ready"
			locationerror=""
		}else{
			locationstate="denied"
			locationerror=data["data"]
		}
		render()
		if(done){
			done()
		}
	},JSON.stringify({ "latitude": punchlocation["latitude"],"longitude": punchlocation["longitude"] }),[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],null)
}

function locate(done){
	locationstate="checking"
	render()
	ptgetlocation(function(result){
		punchlocation=result
		checkrange(done)
	},function(errorkey){
		punchlocation=null
		locationstate="denied"
		locationerror=errorkey
		render()
		if(working()){
			venueshowerror(pterror(errorkey))
		}
	})
}

// 已經同意過定位的人直接定位；沒同意過的先看到說明，按了按鈕才問。
function autolocate(){
	if(control["state"]=="off"&&locationstate=="unknown"&&0<configuredcount()&&navigator.permissions){
		navigator.permissions.query({ "name": "geolocation" }).then(function(permission){
			if(permission.state=="granted"&&locationstate=="unknown"){
				locate(null)
			}
		}).catch(function(){
			// 不支援查詢的瀏覽器就等使用者自己按「允許定位」
		})
	}
}

// ---------- 打卡 ----------
function punch(action,body,message){
	ajax("POST",AJAXURL+action,function(event,data){
		if(data["success"]){
			lefted=false
			pttoast(message,"success")
			load()
		}else{
			if(data["data"]=="ERROR_punch_out_of_range"){
				if(action=="endstaffshift"){
					lefted=true
					render()
				}else{
					checkrange(null)
				}
			}
			pttoast(venueerrortext(data),"error")
			// 狀態可能已被助理改過，重新讀一次
			load()
		}
	},JSON.stringify(body),[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"loadingtarget": "#venueapp"
	})
}

// 上下班卡都用「按下去那一刻」的位置，不用頁面剛打開時的舊位置。
function punchlocated(action,clubid,message){
	const LOADINGID=ptloadingstart("#venueapp")
	ptgetlocation(function(result){
		ptloadingend(LOADINGID)
		punchlocation=result
		let body={ "latitude": result["latitude"],"longitude": result["longitude"] }
		if(clubid){
			body["clubid"]=clubid
		}
		punch(action,body,message)
	},function(errorkey){
		ptloadingend(LOADINGID)
		if(action=="startstaffshift"){
			locationstate="denied"
			locationerror=errorkey
			render()
		}
		venueshowerror(pterror(errorkey))
	})
}

function reliefdialog(action){
	venueopendialog(`
		<h2>${venuetext("relief"+action+"title")}</h2>
		<p class="muted">${venuetext("relieftext",{ "no": currentsegment()["tableno"] })}</p>
		<div class="buttonrow"><input type="button" class="button" data-action="closedialog" value="${venuetext("close")}"><input type="button" class="button primary" data-action="askrelief" value="${venuetext("askrelief")}"></div>
	`)
}

function nearestclubid(){
	const NEAREST=nearestrange()
	let clubid=0
	if(NEAREST){
		clubid=NEAREST["clubid"]
	}else if(control["club"]){
		clubid=control["club"]["id"]
	}
	return clubid
}

function load(){
	requestno=requestno+1
	const NO=requestno
	ajax("GET",AJAXURL+"getdealercontrol",function(event,data){
		if(NO==requestno){
			if(data["success"]){
				control=data["data"]
				loadstate="ready"
				render()
				autolocate()
			}else if(!control){
				loadstate="error"
				render()
			}
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"silent": true
	})
}

document.addEventListener("click",function(event){
	const ELEMENT=event.target.closest(".venue [data-action]")
	if(ELEMENT&&!ELEMENT.disabled){
		const ACTION=ELEMENT.dataset.action
		if(ACTION=="closedialog"){
			venueclosedialog()
		}else if(ACTION=="retry"){
			loadstate="loading"
			render()
			load()
		}else if(ACTION=="start"){
			const CHECKED=document.querySelector("input[name=\"clubchoice\"]:checked")
			let clubid=0
			if(CHECKED){
				clubid=Number(CHECKED.value)
			}
			punchlocated("startstaffshift",clubid,venuetext("doneclockin"))
		}else if((ACTION=="break"||ACTION=="end")&&control["state"]=="table"){
			reliefdialog(ACTION)
		}else if(ACTION=="break"){
			punch("breakstaffshift",{},venuetext("donebreak"))
		}else if(ACTION=="resume"){
			punch("resumestaffshift",{},venuetext("doneresume"))
		}else if(ACTION=="end"){
			ptconfirm(venuetext("confirmend"),function(okayed){
				if(okayed){
					punchlocated("endstaffshift",0,venuetext("doneclockout"))
				}
			})
		}else if(ACTION=="locate"){
			locate(null)
		}else if(ACTION=="relocate"){
			locate(function(){
				const LIST=inrangelist()
				lefted=true
				for(let i=0;i<LIST.length;i=i+1){
					if(!control["shift"]["clubid"]||LIST[i]["clubid"]==control["shift"]["clubid"]){
						lefted=false
					}
				}
				render()
				if(lefted){
					pttoast("ERROR_punch_out_of_range","error")
				}else{
					pttoast(venuetext("inrange"),"success")
				}
			})
		}else if(ACTION=="locationhelp"){
			venueopendialog(`
				<h2>${venuetext("locationhelptitle")}</h2>
				<p class="muted">${venuetext("locationhelptext")}</p>
				<div class="buttonrow"><input type="button" class="button primary" data-action="closedialog" value="${venuetext("gotit")}"></div>
			`)
		}else if(ACTION=="askrelief"){
			venuerequest({ "kind": "relief" })
		}else if(ACTION=="askend"){
			venuerequest({ "kind": "endproxy" })
		}else if(ACTION=="askstart"){
			venuerequest({ "kind": "startproxy","clubid": nearestclubid() })
		}else if(ACTION=="askrange"){
			venuerequest({ "kind": "punchrange","clubid": control["club"]["id"] })
		}
	}
})

document.addEventListener("change",function(event){
	if(event.target.name=="clubchoice"){
		chosenclubid=Number(event.target.value)
	}
})

// 助理換桌後畫面要自己跟上；挑協會、看燈箱或定位途中不更新。
setInterval(function(){
	if(!document.hidden&&loadstate=="ready"&&locationstate!="checking"&&!venuedialogopened()){
		load()
	}
},REFRESHMS)

render()
load()
