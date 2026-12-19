// 通知中心（檢查表 3.1）：站內通知列表、已讀、刪除
if(!weblsget(WEBLSNAME+"signin")){
	href("signin.html")
}

let notifpage=1
let notiflimit=20
let pushregistration=null
let pushsubscription=null
let pushpublickey=""

function nt(key,fallback){
	if(typeof TRANSLATE!="undefined"&&typeof LANGUAGE!="undefined"&&TRANSLATE[LANGUAGE]&&TRANSLATE[LANGUAGE]["notificationpage"]&&TRANSLATE[LANGUAGE]["notificationpage"][key]){
		return TRANSLATE[LANGUAGE]["notificationpage"][key]
	}
	if(fallback!=null){
		return fallback
	}
	return key
}

function notifescape(value){
	return String(value==null?"":value).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")
}

function applynotifstatic(){
	document.title=nt("title","通知中心")+" - PokerTrace"
	innertext("#notifeyebrow",nt("eyebrow","Notification"),false)
	innertext("#notiftitle",nt("title","通知中心"),false)
	innertext("#notifempty",nt("empty","目前沒有通知"),false)
	let refresh=domgetid("refreshnotif")
	if(refresh){
		refresh.value=nt("refresh","重新整理")
	}
	let readall=domgetid("readallnotif")
	if(readall){
		readall.value=nt("readall","全部已讀")
	}
	let search=domgetid("searchnotif")
	if(search){
		search.value=nt("search","搜尋")
	}
	let keyword=domgetid("notifkeyword")
	if(keyword){
		keyword.setAttribute("placeholder",nt("searchplaceholder","搜尋標題或內容"))
	}
	innertext("#pushsettingtitle",nt("pushsettingtitle","裝置通知"),false)
	innertext("#pushsettinghint",nt("pushsettinghint","即使 PokerTrace 沒有開啟，也能收到重要場次通知。"),false)
	let pushenable=domgetid("pushenable")
	if(pushenable){
		pushenable.value=nt("pushenable","開啟裝置通知")
	}
	let pushtest=domgetid("pushtest")
	if(pushtest){
		pushtest.value=nt("pushtest","傳送測試通知")
	}
	let pushdisable=domgetid("pushdisable")
	if(pushdisable){
		pushdisable.value=nt("pushdisable","關閉這台裝置")
	}
}

function pushsetstatus(key,fallback){
	innertext("#pushsettingstatus",nt(key,fallback),false)
}

function pushsetbuttons(enabled,subscribed){
	let pushenable=domgetid("pushenable")
	let pushtest=domgetid("pushtest")
	let pushdisable=domgetid("pushdisable")
	if(pushenable){
		pushenable.disabled=!enabled||subscribed
		if(subscribed){
			pushenable.classList.add("hidden")
		}else{
			pushenable.classList.remove("hidden")
		}
	}
	if(pushtest){
		if(subscribed){
			pushtest.classList.remove("hidden")
		}else{
			pushtest.classList.add("hidden")
		}
	}
	if(pushdisable){
		if(subscribed){
			pushdisable.classList.remove("hidden")
		}else{
			pushdisable.classList.add("hidden")
		}
	}
}

function pushapplicationkey(value){
	let padding="=".repeat((4-value.length%4)%4)
	let base64=(value+padding).replace(/-/g,"+").replace(/_/g,"/")
	let raw=window.atob(base64)
	let output=new Uint8Array(raw.length)
	for(let i=0;i<raw.length;i=i+1){
		output[i]=raw.charCodeAt(i)
	}
	return output
}

function loadpushstatus(){
	if(!window.isSecureContext||!("serviceWorker" in navigator)||!("PushManager" in window)||!("Notification" in window)){
		pushsetstatus("pushunsupported","這個瀏覽器或目前連線不支援裝置通知。")
		pushsetbuttons(false,false)
		return
	}
	ajax("GET",AJAXURL+"getpushstatus",function(event,data){
		if(!data||data["success"]!=true||!data["data"]||data["data"]["available"]!=true){
			pushsetstatus("pushunavailable","推播服務尚未完成設定。")
			pushsetbuttons(false,false)
			return
		}
		pushpublickey=data["data"]["publickey"]||""
		navigator.serviceWorker.ready.then(function(registration){
			pushregistration=registration
			return registration.pushManager.getSubscription()
		}).then(function(subscription){
			pushsubscription=subscription
			if(subscription){
				pushsetstatus("pushenabled","這台裝置已開啟通知。")
				pushsetbuttons(true,true)
			}else if(Notification.permission=="denied"){
				pushsetstatus("pushdenied","通知權限已被封鎖，請到瀏覽器或系統設定中重新允許。")
				pushsetbuttons(false,false)
			}else{
				pushsetstatus("pushdisabled","這台裝置尚未開啟通知。")
				pushsetbuttons(true,false)
			}
		}).catch(function(){
			pushsetstatus("pushloadfail","無法讀取這台裝置的通知狀態。")
			pushsetbuttons(false,false)
		})
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	])
}

function enablepush(){
	let pushenable=domgetid("pushenable")
	if(pushenable){
		pushenable.disabled=true
	}
	pushsetstatus("pushenabling","正在向這台裝置請求通知權限…")
	Notification.requestPermission().then(function(permission){
		if(permission!="granted"){
			throw new Error("permission")
		}
		return pushregistration.pushManager.subscribe({
			"userVisibleOnly": true,
			"applicationServerKey": pushapplicationkey(pushpublickey)
		})
	}).then(function(subscription){
		pushsubscription=subscription
		ajax("POST",AJAXURL+"savepushsubscription",function(event,data){
			if(data&&data["success"]==true){
				pushsetstatus("pushenabled","這台裝置已開啟通知。")
				pushsetbuttons(true,true)
				pttoast(nt("pushenabledtoast","裝置通知已開啟"),"success")
			}else{
				pushsetstatus("pushsavefail","瀏覽器已允許通知，但無法儲存裝置訂閱。請稍後重試。")
				pushsetbuttons(true,false)
			}
		},JSON.stringify(subscription.toJSON()),[
			["Authorization","Bearer "+weblsget(WEBLSNAME+"token")],
			["Content-Type","application/json"]
		])
	}).catch(function(){
		if(Notification.permission=="denied"){
			pushsetstatus("pushdenied","通知權限已被封鎖，請到瀏覽器或系統設定中重新允許。")
			pushsetbuttons(false,false)
		}else{
			pushsetstatus("pushenablefail","無法開啟裝置通知，請稍後重試。")
			pushsetbuttons(true,false)
		}
	})
}

function disablepush(){
	if(!pushsubscription){
		loadpushstatus()
		return
	}
	let endpoint=pushsubscription.endpoint
	pushsubscription.unsubscribe().then(function(){
		ajax("DELETE",AJAXURL+"deletepushsubscription",function(event,data){
			pushsubscription=null
			pushsetstatus("pushdisabled","這台裝置尚未開啟通知。")
			pushsetbuttons(true,false)
		},JSON.stringify({"endpoint": endpoint}),[
			["Authorization","Bearer "+weblsget(WEBLSNAME+"token")],
			["Content-Type","application/json"]
		])
	}).catch(function(){
		pushsetstatus("pushdisablefail","無法關閉這台裝置的通知，請稍後重試。")
	})
}

function testpush(){
	let pushtest=domgetid("pushtest")
	if(pushtest){
		pushtest.disabled=true
	}
	ajax("POST",AJAXURL+"testpushnotification",function(event,data){
		if(pushtest){
			pushtest.disabled=false
		}
		if(data&&data["success"]==true){
			pttoast(nt("pushtestsent","測試通知已送出"),"success")
		}else{
			pttoast(nt("pushtestfail","測試通知傳送失敗"),"error")
		}
	},JSON.stringify({}),[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")],
		["Content-Type","application/json"]
	])
}

function notifcardhtml(row){
	let unreaded=(row["readed"]===false||row["readed"]===0||row["readed"]=="false")
	let border=unreaded?"border-emerald-500/40":"border-zinc-800"
	let dot=unreaded?"<span class=\"inline-block h-2 w-2 shrink-0 rounded-full bg-emerald-400\"></span>":""
	let unreadtag=unreaded?"<span class=\"shrink-0 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-bold text-emerald-300\">"+nt("unread","未讀")+"</span>":""
	let readbtn=unreaded?"<input type=\"button\" class=\"notifread cursor-pointer rounded-xl border border-zinc-700 bg-zinc-800 px-3 py-1 text-xs font-bold text-zinc-200 transition hover:bg-zinc-700\" data-id=\""+notifescape(row["id"])+"\" value=\""+notifescape(nt("markread","標為已讀"))+"\">":""
	return ""+
	"<div class=\"rounded-2xl border "+border+" bg-zinc-900/70 p-4\">"+
		"<div class=\"mb-1 flex items-center gap-2\">"+
			dot+
			"<div class=\"min-w-0 flex-1 text-base font-bold text-white\">"+notifescape(row["title"]||"")+"</div>"+
			unreadtag+
		"</div>"+
		"<div class=\"mb-3 whitespace-pre-line text-sm leading-7 text-zinc-300\">"+notifescape(row["message"]||"")+"</div>"+
		"<div class=\"flex items-center justify-between gap-2\">"+
			"<span class=\"text-xs text-zinc-500\">"+notifescape(ptformatdatetime(row["createtime"]))+"</span>"+
			"<div class=\"flex gap-2\">"+
				readbtn+
				"<input type=\"button\" class=\"notifdelete cursor-pointer rounded-xl border border-zinc-700 bg-zinc-800 px-3 py-1 text-xs font-bold text-rose-300 transition hover:border-rose-400\" data-id=\""+notifescape(row["id"])+"\" value=\""+notifescape(nt("delete","刪除"))+"\">"+
			"</div>"+
		"</div>"+
	"</div>"
}

function rendernotifs(rows){
	let list=domgetid("notiflist")
	let empty=domgetid("notifempty")
	if(!rows||rows.length<1){
		if(list){list.innerHTML=""}
		if(empty){empty.classList.remove("hidden")}
		return
	}
	if(empty){empty.classList.add("hidden")}
	let html=""
	for(let i=0;i<rows.length;i=i+1){
		html=html+notifcardhtml(rows[i])
	}
	if(list){list.innerHTML=html}
	bindnotifbuttons()
}

function bindnotifbuttons(){
	let reads=document.querySelectorAll(".notifread")
	for(let i=0;i<reads.length;i=i+1){
		reads[i].onclick=function(){
			markread(this.dataset.id)
		}
	}
	let deletes=document.querySelectorAll(".notifdelete")
	for(let i=0;i<deletes.length;i=i+1){
		deletes[i].onclick=function(){
			deletenotif(this.dataset.id)
		}
	}
}

function rendernotifpagination(pagination){
	renderptpagination("notifpagination",pagination,function(pagevalue){
		notifpage=pagevalue
		loadnotifs()
	})
}

function loadnotifs(){
	let keywordinput=domgetid("notifkeyword")
	let keyword=keywordinput?keywordinput.value.trim():""
	let url=AJAXURL+"getnotificationlist?page="+notifpage+"&limit="+notiflimit
	if(keyword){
		url=url+"&keyword="+encodeURIComponent(keyword)
	}
	ajax("GET",url,function(event,data){
		if(data["success"]){
			rendernotifs(data["data"]["list"]||[])
			rendernotifpagination(data["data"]["pagination"]||{})
			if(typeof ptupdatenotifybadge=="function"){
				ptupdatenotifybadge()
			}
			return
		}
		if(data["data"]=="ERROR_token_error"||data["data"]=="ERROR_token_not_found"){
			pthandleauthfailure(data["data"],{"toasted": false})
			return
		}
		pttoast(pterror(data["data"]||nt("loadfail","載入失敗")),"error")
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	],{
		"loadingtarget": "#notiflist"
	})
}

function markread(id){
	ajax("PUT",AJAXURL+"readnotification/"+id,function(event,data){
		if(data["success"]){
			loadnotifs()
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	])
}

function markallread(){
	ajax("PUT",AJAXURL+"readallnotification",function(event,data){
		if(data["success"]){
			loadnotifs()
		}
	},null,[
		["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
	])
}

function deletenotif(id){
	ptconfirm(nt("deleteconfirm","確定要刪除這則通知嗎？"),function(okayed){
		if(!okayed){
			return
		}
		ajax("DELETE",AJAXURL+"deletenotification/"+id,function(event,data){
			if(data["success"]){
				loadnotifs()
			}
		},null,[
			["Authorization","Bearer "+weblsget(WEBLSNAME+"token")]
		])
	})
}

applynotifstatic()
loadnotifs()
loadpushstatus()

onclick("#refreshnotif",function(){
	notifpage=1
	loadnotifs()
})

onclick("#readallnotif",function(){
	markallread()
})

onclick("#searchnotif",function(){
	notifpage=1
	loadnotifs()
})

onclick("#pushenable",function(){
	enablepush()
})

onclick("#pushdisable",function(){
	disablepush()
})

onclick("#pushtest",function(){
	testpush()
})

let notifkeywordinput=domgetid("notifkeyword")
if(notifkeywordinput){
	notifkeywordinput.onkeydown=function(event){
		if(event.key=="Enter"){
			notifpage=1
			loadnotifs()
		}
	}
}

let notiflimitselect=domgetid("notiflimitselect")
if(notiflimitselect){
	notiflimit=Number(notiflimitselect.value)||20
	notiflimitselect.onchange=function(){
		notiflimit=Number(notiflimitselect.value)||20
		notifpage=1
		loadnotifs()
	}
}
