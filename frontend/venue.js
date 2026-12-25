// 場地牌桌管理（tablemanage.html）與發牌員控制（dealercontrol.html）共用的函式。
const VENUEROLELEVEL={ "dealer": 1,"floor": 2,"assistant": 3,"owner": 4 }

if(!weblsget(WEBLSNAME+"signin")){
	href("signin.html")
}

// 文案一律放 translate.js 的 venuepage 區段。{name} 這種位置由 replacelist 代入。
function venuetext(key,replacelist){
	let text=key
	if(TRANSLATE[LANGUAGE]&&TRANSLATE[LANGUAGE]["venuepage"]&&TRANSLATE[LANGUAGE]["venuepage"][key]!=undefined){
		text=TRANSLATE[LANGUAGE]["venuepage"][key]
	}
	for(let name in replacelist||{}){
		text=text.split("{"+name+"}").join(String(replacelist[name]))
	}
	return text
}

function venueescape(value){
	let text=value
	if(text==null){
		text=""
	}
	return String(text).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")
}

function venuerole(role){
	return venuetext("role"+role)
}

function venueallowed(role,needrole){
	return VENUEROLELEVEL[needrole]<=(VENUEROLELEVEL[role]||0)
}

function venueduration(minute){
	let text=venuetext("minute",{ "minute": minute%60 })
	if(60<=minute){
		text=venuetext("hourminute",{ "hour": Math.floor(minute/60),"minute": minute%60 })
	}
	return text
}

function venuetime(value){
	return ptformatdatetime(value).substring(11,16)
}

function venuenumber(value){
	return String(value).replace(/\B(?=(\d{3})+$)/g,",")
}

function venueopendialog(html){
	let element=domgetid("venuedialog")
	if(!element){
		const ROOT=document.createElement("div")
		ROOT.className="venue"
		ROOT.innerHTML=`<dialog class="dialog" id="venuedialog"></dialog>`
		document.body.appendChild(ROOT)
		element=domgetid("venuedialog")
	}
	element.innerHTML=html
	const HEADING=element.querySelector("h2")
	if(HEADING){
		element.setAttribute("aria-label",HEADING.textContent)
	}
	if(!element.open){
		element.showModal()
	}
}

function venueclosedialog(){
	const ELEMENT=domgetid("venuedialog")
	if(ELEMENT&&ELEMENT.open){
		ELEMENT.close()
	}
}

function venuedialogopened(){
	const ELEMENT=domgetid("venuedialog")
	return ELEMENT!=null&&ELEMENT.open
}

// 錯誤說明：能指出是哪張桌、哪一場、該找誰時就講清楚，不只丟一句失敗。
function venueerrortext(data){
	const DETAIL=data["detail"]||{}
	let text=pterror(data["data"])
	if(data["data"]=="ERROR_club_table_duplicate"&&DETAIL["nolist"]){
		text=venuetext("errorduplicate",{ "no": DETAIL["nolist"].join(venuetext("listmark")) })
	}else if(data["data"]=="ERROR_club_table_used"&&DETAIL["sessionname"]){
		text=venuetext("errorused",{ "name": DETAIL["sessionname"] })
	}
	return text
}

// 燈箱開著就把錯誤寫在燈箱裡（toast 會被燈箱遮住），否則用 toast。
function venueshowerror(text){
	if(venuedialogopened()){
		const DIALOG=domgetid("venuedialog")
		let element=DIALOG.querySelector(".dialogerror")
		if(!element){
			element=document.createElement("p")
			element.className="dialogerror"
			element.setAttribute("role","alert")
			const ROWLIST=DIALOG.querySelectorAll(".buttonrow")
			if(0<ROWLIST.length){
				ROWLIST[ROWLIST.length-1].insertAdjacentElement("beforebegin",element)
			}else{
				DIALOG.appendChild(element)
			}
		}
		element.textContent=text
	}else{
		pttoast(text,"error")
	}
}

// 送出一個會改資料的動作。成功後關燈箱、顯示結果，再交給 done 重新載入。
// errorlist 可以把特定錯誤碼換成這個動作專用的說明。
function venuesend(method,url,body,message,done,errorlist){
	let loadingtarget="#venueapp"
	if(venuedialogopened()){
		loadingtarget="#venuedialog"
	}
	ajax(method,url,function(event,data){
		if(data["success"]){
			venueclosedialog()
			if(message){
				pttoast(message,"success")
			}
			if(done){
				done(data["data"])
			}
		}else if(errorlist&&errorlist[data["data"]]){
			venueshowerror(errorlist[data["data"]])
		}else{
			venueshowerror(venueerrortext(data))
		}
	},JSON.stringify(body||{}),[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"loadingtarget": loadingtarget
	})
}

// 請助理或主辦者處理。通知內容由後端組，這裡只送是哪一種請求。
function venuerequest(body){
	ajax("POST",AJAXURL+"requeststaff",function(event,data){
		if(data["success"]){
			venueclosedialog()
			pttoast(venuetext("requestsent",{ "role": venuerole(data["data"]["role"]),"name": data["data"]["name"] }),"success")
		}else{
			venueshowerror(venueerrortext(data))
		}
	},JSON.stringify(body),[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],null)
}

// 權限不足時講清楚三件事：要什麼角色、你是什麼角色、可以找誰。
function venuepermission(action,needrole,role,contact,requestbody){
	venueopendialog(`
		<h2>${venueescape(venuetext("permissiontitle",{ "action": action }))}</h2>
		<p class="muted">${venueescape(venuetext("permissionneed",{ "role": venuerole(needrole) }))}</p>
		<dl class="factlist">
			<dt>${venuetext("yourrole")}</dt><dd>${venuerole(role)}</dd>
			<dt>${venuetext("cancontact")}</dt><dd>${venuerole(contact["role"])} ${venueescape(contact["name"])}</dd>
		</dl>
		<div class="buttonrow">
			<input type="button" class="button" data-action="closedialog" value="${venuetext("close")}">
			<input type="button" class="button primary" data-action="sendrequest" data-kind="${requestbody["kind"]}" data-clubid="${requestbody["clubid"]}" value="${venuetext("notifyrole",{ "role": venuerole(contact["role"]) })}">
		</div>
	`)
}

// 寬度、位置、高度是資料算出來的，寫不成 class，統一在算繪後指派。
function venuemeasure(){
	const WIDTHLIST=document.querySelectorAll(".venue [data-width]")
	for(let i=0;i<WIDTHLIST.length;i=i+1){
		WIDTHLIST[i].style.width=WIDTHLIST[i].dataset.width+"%"
	}
	const LEFTLIST=document.querySelectorAll(".venue [data-left]")
	for(let i=0;i<LEFTLIST.length;i=i+1){
		LEFTLIST[i].style.left=LEFTLIST[i].dataset.left+"%"
	}
	const HEIGHTLIST=document.querySelectorAll(".venue [data-height]")
	for(let i=0;i<HEIGHTLIST.length;i=i+1){
		HEIGHTLIST[i].style.minHeight=HEIGHTLIST[i].dataset.height+"px"
	}
}

function venuesegmentlabel(segment){
	let text=venuetext("kind"+segment["kind"])
	if(segment["kind"]=="table"){
		text=venuetext("tableno",{ "no": segment["tableno"] })
	}
	return text
}

function venueskeleton(){
	return `<div aria-busy="true" aria-label="${venuetext("loading")}"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>`
}

// role="button" 的區塊也要能用鍵盤操作
document.addEventListener("keydown",function(event){
	if((event.key=="Enter"||event.key==" ")&&event.target.closest(".venue")&&event.target.getAttribute("role")=="button"){
		event.preventDefault()
		event.target.click()
	}
})
