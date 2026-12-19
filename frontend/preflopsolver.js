const PREFLOPSOLVERSEATLIST9MAX=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
const PREFLOPSOLVERMATCHUPSEATLIST=["UTG","UTG1","MP","LJ","HJ","CO","BTN","SB","BB"]
const PREFLOPSOLVERDEFAULTMATCHUP="BBvBTN"
const PREFLOPSOLVERDEFAULTSTACKLIST2MAX=[100,100]
const PREFLOPSOLVERDEFAULTSTACKLIST9MAX=[30,25,35,20,40,22,32,19,28]
const PREFLOPSOLVERSESSIONKEY="preflopsolverjobid"
let preflopsolverjobid=""
let preflopsolverresult=null
let preflopsolvertimer=null
let preflopsolverselectedhand=""
let preflopsolverselectedcontext=""
let preflopsolvercontextcache={}
let preflopsolvercontextrequestkey=""
let preflopsolverlastjob=null
let preflopsolvertableobserver=null

function preflopsolvertext(key){
	if(typeof gtotext=="function"){
		return gtotext(key)
	}
	return key
}

function preflopsolverfailuretext(job){
	if(job["resourcelimited"]){
		if(job["checkpointavailable"]!=true){ return preflopsolvertext("solver_status_resource_no_checkpoint") }
		if(job["resumable"]==true){ return preflopsolvertext("solver_status_resource_limited") }
		return preflopsolvertext("solver_status_resource_resume_exhausted")
	}
	return preflopsolvertext("solver_status_failed")
}

function preflopsolverrendermatchups(){
	let selectnode=document.getElementById("preflopsolvermatchup")
	if(!selectnode){ return }
	let selectedmatchup=selectnode.value||PREFLOPSOLVERDEFAULTMATCHUP
	let optionlist=[]
	for(let openerindex=0;openerindex<PREFLOPSOLVERMATCHUPSEATLIST.length-1;openerindex=openerindex+1){
		for(let threebettorindex=openerindex+1;threebettorindex<PREFLOPSOLVERMATCHUPSEATLIST.length;threebettorindex=threebettorindex+1){
			let opener=PREFLOPSOLVERMATCHUPSEATLIST[openerindex]
			let threebettor=PREFLOPSOLVERMATCHUPSEATLIST[threebettorindex]
			let label=preflopsolvertext("solver_matchup_versus").replace("{threebettor}",threebettor).replace("{opener}",opener)
			optionlist.push(`<option value="${threebettor}v${opener}">${label}</option>`)
		}
	}
	selectnode.innerHTML=optionlist.join("")
	selectnode.value=selectedmatchup
}

function preflopsolverseatlist(){
	if(typeof gtostate!="undefined"&&gtostate.tabletype=="2MAX"){
		let matchupnode=document.getElementById("preflopsolvermatchup")
		let matchup=matchupnode?matchupnode.value:PREFLOPSOLVERDEFAULTMATCHUP
		let seatlist=matchup.split("v")
		if(seatlist.length==2){ return [seatlist[1],seatlist[0]] }
		return ["BTN","BB"]
	}
	return PREFLOPSOLVERSEATLIST9MAX
}

function preflopsolverdefaultstacklist(){
	if(typeof gtostate!="undefined"&&gtostate.tabletype=="2MAX"){ return PREFLOPSOLVERDEFAULTSTACKLIST2MAX }
	return PREFLOPSOLVERDEFAULTSTACKLIST9MAX
}

function preflopsolveravailable(){
	return typeof gtostate!="undefined"&&gtostate.gametype=="HE"&&gtostate.structure=="NL"&&(gtostate.tabletype=="2MAX"||gtostate.tabletype=="9MAX")
}

function preflopsolverrenderinputs(){
	let container=document.getElementById("preflopsolverstacks")
	if(!container){ return }
	let matchupfield=document.getElementById("preflopsolvermatchupfield")
	let twomaxed=typeof gtostate!="undefined"&&gtostate.tabletype=="2MAX"
	if(matchupfield){ matchupfield.hidden=!twomaxed }
	let seatlist=preflopsolverseatlist()
	let stacklist=preflopsolverdefaultstacklist()
	container.dataset.playercount=String(seatlist.length)
	let htmllist=[]
	for(let i=0;i<seatlist.length;i=i+1){
		htmllist.push(`<label class="preflopsolverstackitem"><span class="text-sm font-bold text-zinc-300">${seatlist[i]}</span><input type="number" class="preflopsolverinput min-h-12 w-full rounded-2xl border border-zinc-700 bg-zinc-900 px-3 py-2 text-sm text-zinc-100 focus:border-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/30" data-seatindex="${i}" id="preflopsolverstack${i}" min="1" max="300" step="0.5" inputmode="decimal" value="${stacklist[i]}"></label>`)
	}
	container.innerHTML=htmllist.join("")
}

function preflopsolverrenderstatus(text,state,resumeed,canceledge){
	let statusnode=document.getElementById("preflopsolverstatus")
	if(!statusnode){ return }
	statusnode.textContent=text
	statusnode.dataset.state=state
	statusnode.className="preflopsolverstatus mt-4 rounded-2xl px-4 py-3 text-sm"
	if(state=="error"){
		statusnode.className=statusnode.className+" bg-red-500/10 text-red-300"
	}else if(state=="working"){
		statusnode.className=statusnode.className+" bg-sky-500/10 text-sky-200"
	}else if(state=="complete"){
		statusnode.className=statusnode.className+" bg-emerald-500/10 text-emerald-200"
	}else if(state=="warning"){
		statusnode.className=statusnode.className+" bg-amber-500/10 text-amber-200"
	}else{
		statusnode.className=statusnode.className+" bg-zinc-900/70 text-zinc-400"
	}
	if(resumeed){
		let buttonnode=document.createElement("input")
		buttonnode.type="button"
		buttonnode.className="preflopsolverresume"
		buttonnode.value=preflopsolvertext("solver_resume")
		buttonnode.addEventListener("click",preflopsolverresume)
		statusnode.appendChild(buttonnode)
	}
	if(canceledge){
		let buttonnode=document.createElement("input")
		buttonnode.type="button"
		buttonnode.className="preflopsolvercancel"
		buttonnode.value=preflopsolvertext("solver_cancel")
		buttonnode.addEventListener("click",preflopsolvercancel)
		statusnode.appendChild(buttonnode)
	}
}

function preflopsolverapplylanguage(){
	let textmap={
		"preflopsolvereyebrow":"solver_eyebrow",
		"preflopsolvertitle":"solver_title",
		"preflopsolverbadge":"solver_badge",
		"preflopsolvernote":"solver_note",
		"preflopsolvermatchuplabel":"solver_matchup_label",
		"preflopsolverstacklabel":"solver_stack_label",
		"preflopsolveriterationslabel":"solver_iterations",
		"preflopsolverabstractionlabel":"solver_abstraction",
		"preflopsolverresulttitle":"solver_result_title",
		"preflopsolverpositionlabel":"solver_position",
		"preflopsolvercontextlabel":"solver_context",
		"preflopsolvergridnote":"solver_grid_note"
	}
	for(let id in textmap){
		let node=document.getElementById(id)
		if(node){ node.textContent=preflopsolvertext(textmap[id]) }
	}
	let badgenode=document.getElementById("preflopsolverbadge")
	let submitnode=document.getElementById("preflopsolvesubmit")
	let exactnode=document.querySelector("#preflopsolverabstraction option[value='exact']")
	let coarsenode=document.querySelector("#preflopsolverabstraction option[value='coarse']")
	let gridnode=document.getElementById("preflopsolvergrid")
	if(badgenode){ badgenode.textContent=preflopsolvertext("solver_badge") }
	if(submitnode){ submitnode.value=preflopsolvertext("solver_submit") }
	if(exactnode){ exactnode.textContent=preflopsolvertext("solver_exact") }
	if(coarsenode){ coarsenode.textContent=preflopsolvertext("solver_coarse") }
	if(gridnode){ gridnode.setAttribute("aria-label",preflopsolvertext("solver_grid_aria")) }
	let savedjobid=""
	try{
		savedjobid=window.sessionStorage.getItem(PREFLOPSOLVERSESSIONKEY)||""
	}catch(error){}
	if(!preflopsolverjobid&&savedjobid){
		preflopsolverjobid=savedjobid
		preflopsolverpolljob()
	}
	if(preflopsolverresult){
		preflopsolverrenderresult(preflopsolverresult)
	}else if(preflopsolverlastjob){
		preflopsolverrenderprogress(preflopsolverlastjob)
	}else{
		preflopsolverrenderstatus(preflopsolvertext("solver_empty"),"empty")
	}
	preflopsolvercheckavailability()
}

function preflopsolvercheckavailability(){
	let submitnode=document.getElementById("preflopsolvesubmit")
	if(!submitnode){ return }
	let state=document.getElementById("preflopsolverstatus").dataset.state
	let activeed=state=="working"
	submitnode.disabled=activeed||!preflopsolveravailable()
	if(!preflopsolveravailable()&&!activeed){
		preflopsolverrenderstatus(preflopsolvertext("solver_unavailable"),"warning")
	}else if(preflopsolveravailable()&&state=="warning"&&document.getElementById("preflopsolverstatus").textContent==preflopsolvertext("solver_unavailable")){
		preflopsolverrenderstatus(preflopsolvertext("solver_empty"),"empty")
	}
}

function preflopsolverreadstacklist(){
	let stacklist=[]
	let seatlist=preflopsolverseatlist()
	for(let i=0;i<seatlist.length;i=i+1){
		let input=document.getElementById("preflopsolverstack"+i)
		let value=parseFloat(input.value)
		if(!Number.isFinite(value)||value<1||value>300||Math.round(value*2)!=value*2){
			input.focus()
			throw new Error(preflopsolvertext("solver_stack_error"))
		}
		stacklist.push(value)
	}
	return stacklist
}

function preflopsolverqueue(){
	if(!preflopsolveravailable()){
		preflopsolvercheckavailability()
		return
	}
	let stacklist=[]
	let iterations=parseInt(document.getElementById("preflopsolveriterations").value,10)
	try{
		stacklist=preflopsolverreadstacklist()
		if(!Number.isInteger(iterations)||iterations<100||iterations>50000){
			throw new Error(preflopsolvertext("solver_iterations_error"))
		}
	}catch(error){
		preflopsolverrenderstatus(error.message,"error")
		return
	}
	let submitnode=document.getElementById("preflopsolvesubmit")
	submitnode.disabled=true
	preflopsolverrenderstatus(preflopsolvertext("solver_status_sending"),"working")
	let abstraction=document.getElementById("preflopsolverabstraction").value
	let requestdata={"stacklist":stacklist,"iterationsperseed":iterations,"abstraction":abstraction}
	if(gtostate.tabletype=="2MAX"){
		requestdata["matchup"]=document.getElementById("preflopsolvermatchup").value
	}
	fetch(AJAXURL+"queuepreflopsolve",{
		"method":"POST",
		"headers":{"Content-Type":"application/json"},
		"body":JSON.stringify(requestdata)
	}).then(function(response){
		return response.json().then(function(data){
			if(!response.ok||!data["success"]){
				throw new Error(data["data"]||"ERROR_request_data_type_error")
			}
			return data["data"]
		})
	}).then(function(job){
		let previousjobid=preflopsolverjobid
		preflopsolverjobid=job["jobid"]
		if(previousjobid!=preflopsolverjobid){ preflopsolvercontextcache={}; preflopsolvercontextrequestkey="" }
		try{
			window.sessionStorage.setItem(PREFLOPSOLVERSESSIONKEY,preflopsolverjobid)
		}catch(error){}
		preflopsolverrenderprogress(job)
		if(job["state"]=="complete"&&job["result"]){
			preflopsolverrenderresult(job["result"])
		}else{
			preflopsolverpolljob()
		}
	}).catch(function(error){
		submitnode.disabled=false
		if(error.message=="ERROR_too_many_requests"){
			preflopsolverrenderstatus(preflopsolvertext("solver_queue_limited"),"error")
		}else{
			preflopsolverrenderstatus(preflopsolvertext("solver_queue_error"),"error")
		}
		preflopsolvercheckavailability()
	})
}

function preflopsolverpolljob(){
	if(!preflopsolverjobid){ return }
	if(preflopsolvertimer){
		window.clearTimeout(preflopsolvertimer)
		preflopsolvertimer=null
	}
	fetch(AJAXURL+"getpreflopsolve/"+preflopsolverjobid,{
		"method":"GET",
		"headers":{"Accept":"application/json"}
	}).then(function(response){
		return response.json().then(function(data){
			if(!response.ok||!data["success"]){
				throw new Error(data["data"]||"ERROR_request_data_not_found")
			}
			return data["data"]
		})
	}).then(function(job){
		preflopsolverrenderprogress(job)
		if(job["state"]=="complete"){
			preflopsolvertimer=null
			if(job["result"]){ preflopsolverrenderresult(job["result"]) }
			preflopsolvercheckavailability()
		}else if(job["state"]=="failed"){
			preflopsolvertimer=null
			preflopsolverrenderstatus(preflopsolverfailuretext(job),"error",job["resumable"]==true)
			preflopsolvercheckavailability()
		}else if(job["state"]=="cancelled"){
			preflopsolvertimer=null
			try{
				window.sessionStorage.removeItem(PREFLOPSOLVERSESSIONKEY)
			}catch(error){}
			preflopsolverlastjob=job
			preflopsolverjobid=""
			preflopsolverrenderprogress(job)
			preflopsolvercheckavailability()
		}else{
			preflopsolvertimer=window.setTimeout(preflopsolverpolljob,5000)
		}
	}).catch(function(){
		preflopsolverrenderstatus(preflopsolvertext("solver_poll_error"),"error")
		preflopsolvertimer=window.setTimeout(preflopsolverpolljob,10000)
	})
}

function preflopsolverrenderprogress(job){
	preflopsolverlastjob=job
	let text=preflopsolvertext("solver_status_queued")
	let state="working"
	let cancelbuttoned=job["state"]=="queued"||job["state"]=="running"
	if(job["cancelrequested"]==true&&job["state"]!="cancelled"){
		text=preflopsolvertext("solver_cancel_pending")
		cancelbuttoned=false
	}else if(job["state"]=="queued"&&job["resourcewait"]==true){
		text=preflopsolvertext("solver_status_waiting_resources")
	}else if(job["state"]=="running"){
		text=preflopsolvertext("solver_status_running")+" "+job["progresspercent"]+"% · "+(job["currentseedindex"]+1)+"/"+job["seedcount"]+" · "+job["currentiteration"].toLocaleString()+"/"+job["iterationsperseed"].toLocaleString()
	}else if(job["state"]=="complete"){
		text=job["cachehit"]?preflopsolvertext("solver_status_cached"):preflopsolvertext("solver_status_done")
		state="complete"
	}else if(job["state"]=="failed"){
		text=preflopsolverfailuretext(job)
		state="error"
	}else if(job["state"]=="cancelled"){
		text=preflopsolvertext("solver_status_cancelled")
		state="warning"
	}
	preflopsolverrenderstatus(text,state,job["state"]=="failed"&&job["resumable"]==true,cancelbuttoned)
}

function preflopsolvercancel(){
	if(!preflopsolverjobid||!preflopsolverlastjob||preflopsolverlastjob["state"]!="queued"&&preflopsolverlastjob["state"]!="running"){ return }
	preflopsolverrenderstatus(preflopsolvertext("solver_status_sending"),"working")
	fetch(AJAXURL+"cancelpreflopsolve/"+preflopsolverjobid,{
		"method":"POST",
		"headers":{"Accept":"application/json"}
	}).then(function(response){
		return response.json().then(function(data){
			if(!response.ok||!data["success"]){
				throw new Error(data["data"]||"ERROR_request_data_type_error")
			}
			return data["data"]
		})
	}).then(function(job){
		preflopsolverlastjob=job
		preflopsolverrenderprogress(job)
		if(job["state"]=="cancelled"){
			try{
				window.sessionStorage.removeItem(PREFLOPSOLVERSESSIONKEY)
			}catch(error){}
			preflopsolverjobid=""
			preflopsolvercheckavailability()
		}else{
			preflopsolverpolljob()
		}
	}).catch(function(){
		preflopsolverrenderstatus(preflopsolvertext("solver_cancel_error"),"working",false,preflopsolverlastjob["cancelrequested"]!=true)
	})
}

function preflopsolverresume(){
	if(!preflopsolverjobid||!preflopsolverlastjob||preflopsolverlastjob["resumable"]!=true){ return }
	preflopsolverrenderstatus(preflopsolvertext("solver_status_sending"),"working")
	fetch(AJAXURL+"resumepreflopsolve/"+preflopsolverjobid,{
		"method":"POST",
		"headers":{"Accept":"application/json"}
	}).then(function(response){
		return response.json().then(function(data){
			if(!response.ok||!data["success"]){
				throw new Error(data["data"]||"ERROR_request_data_type_error")
			}
			return data["data"]
		})
	}).then(function(job){
		preflopsolverlastjob=job
		preflopsolverrenderprogress(job)
		preflopsolverpolljob()
	}).catch(function(error){
		if(error.message=="ERROR_too_many_requests"){
			preflopsolverrenderstatus(preflopsolvertext("solver_queue_limited"),"error",preflopsolverlastjob["resumable"]==true)
		}else{
			preflopsolverrenderstatus(preflopsolvertext("solver_queue_error"),"error",preflopsolverlastjob["resumable"]==true)
		}
		preflopsolvercheckavailability()
	})
}

function preflopsolverformatpercent(value){
	if(value==null||!Number.isFinite(value)){ return "—" }
	return (value*100).toFixed(2)+"%"
}

function preflopsolverformatbb(value){
	if(value==null||!Number.isFinite(value)){ return "—" }
	return value.toFixed(3)+" bb"
}

function preflopsolverrenderresult(result){
	preflopsolverresult=result
	let resultsnode=document.getElementById("preflopsolverresults")
	let qualitynode=document.getElementById("preflopsolverquality")
	let positionnode=document.getElementById("preflopsolverposition")
	let contextnode=document.getElementById("preflopsolvercontext")
	let gridnode=document.getElementById("preflopsolvergrid")
	let detailnode=document.getElementById("preflopsolverdetail")
	let metricsnode=document.getElementById("preflopsolvermetrics")
	let quality=result["quality"]
	let verifieded=quality["verified"]==true&&quality["status"]=="verified"
	let rangefieldlist=[positionnode.closest("label"),contextnode.closest("label"),document.querySelector(".preflopsolvergridwrap"),document.getElementById("preflopsolvergridnote"),detailnode]
	for(let i=0;i<rangefieldlist.length;i=i+1){
		if(rangefieldlist[i]){ rangefieldlist[i].hidden=!verifieded }
	}
	if(verifieded){
		let selectorhtml=[]
		for(let i=0;i<result["positionlist"].length;i=i+1){
			let position=result["positionlist"][i]
			selectorhtml.push(`<option value="${position["playerindex"]}">${position["position"]}</option>`)
		}
		positionnode.innerHTML=selectorhtml.join("")
		let selectedindex=parseInt(positionnode.value,10)
		if(!Number.isInteger(selectedindex)){ selectedindex=result["positionlist"].length?result["positionlist"][0]["playerindex"]:0 }
		positionnode.value=String(selectedindex)
		preflopsolverrendercontextlist()
	}else{
		positionnode.innerHTML=""
		contextnode.innerHTML=""
		gridnode.innerHTML=""
		detailnode.textContent=""
		preflopsolverselectedhand=""
		preflopsolverselectedcontext=""
	}
	let passedcount=0
	if(quality["frequencygate"]["passed"]){ passedcount=passedcount+1 }
	if(quality["evconfidencegate"]["passed"]){ passedcount=passedcount+1 }
	qualitynode.textContent=preflopsolvertext("solver_quality_pending")+" "+preflopsolvertext("solver_quality_gates")+" "+passedcount+"/3"
	let metricshtml=[]
	metricshtml.push(`<div class="rounded-2xl bg-zinc-900/70 p-4"><div class="text-xs font-bold text-zinc-500">${preflopsolvertext("solver_maxdiff")}</div><div class="mt-2 text-lg font-extrabold text-zinc-100">${preflopsolverformatpercent(quality["frequencygate"]["maxdifference"])}</div></div>`)
	metricshtml.push(`<div class="rounded-2xl bg-zinc-900/70 p-4"><div class="text-xs font-bold text-zinc-500">${preflopsolvertext("solver_deviation")}</div><div class="mt-2 text-lg font-extrabold text-amber-300">${quality["unilateraldeviationgate"]["measured"]?preflopsolverformatbb(quality["unilateraldeviationgate"]["maximumbbperhand"]):preflopsolvertext("solver_not_measured")}</div></div>`)
	metricshtml.push(`<div class="rounded-2xl bg-zinc-900/70 p-4"><div class="text-xs font-bold text-zinc-500">${preflopsolvertext("solver_evhalfwidth")}</div><div class="mt-2 text-lg font-extrabold text-zinc-100">${preflopsolverformatbb(quality["evconfidencegate"]["maximum95halfwidthbb"])}</div></div>`)
	metricsnode.innerHTML=metricshtml.join("")
	resultsnode.hidden=false
	if(verifieded){
		preflopsolverselectedhand=""
		preflopsolverrendergrid()
	}
	preflopsolverrenderstatus(preflopsolvertext("solver_status_done")+" · "+preflopsolvertext("solver_quality_pending"),"warning")
}

function preflopsolvercontextlabel(context,position){
	let historylist=context["publichistory"]
	let seatlist=preflopsolverseatlist()
	let labelist=[]
	for(let i=0;i<historylist.length;i=i+1){
		let history=historylist[i]
		let playerindex=history[1]
		let player=seatlist[playerindex]||("Seat "+(playerindex+1))
		let action=preflopsolveractionlabel(history[3])
		if(history[4]>0&&action.indexOf(String(Number(history[4])))<0){ action=action+" "+history[4].toFixed(2)+"bb" }
		labelist.push(player+": "+action)
	}
	let label=labelist.length?labelist.join(" → "):preflopsolvertext("solver_context_initial")
	return position+" · "+label
}

function preflopsolverrendercontextlist(){
	let positionindex=parseInt(document.getElementById("preflopsolverposition").value,10)
	let contextnode=document.getElementById("preflopsolvercontext")
	let selectedposition=null
	for(let i=0;i<preflopsolverresult["positionlist"].length;i=i+1){
		if(preflopsolverresult["positionlist"][i]["playerindex"]==positionindex){ selectedposition=preflopsolverresult["positionlist"][i] }
	}
	let contextlist=selectedposition&&Array.isArray(selectedposition["contextlist"])?selectedposition["contextlist"]:[]
	let selecthtml=[]
	for(let i=0;i<contextlist.length;i=i+1){
		let selected=String(positionindex)+"|"+i==preflopsolverselectedcontext?" selected":""
		selecthtml.push(`<option value="${i}"${selected}>${preflopsolvercontextlabel(contextlist[i],selectedposition["position"])}</option>`)
	}
	if(contextlist.length){
		contextnode.innerHTML=selecthtml.join("")
		let selectedindex=parseInt(contextnode.value,10)
		if(!Number.isInteger(selectedindex)){ selectedindex=0; contextnode.value="0" }
		preflopsolverselectedcontext=String(positionindex)+"|"+selectedindex
	}else{
		contextnode.innerHTML=`<option value="">${preflopsolvertext("solver_context_unavailable")}</option>`
		preflopsolverselectedcontext=""
	}
	preflopsolverloadcontext()
}

function preflopsolvercontextcachekey(){
	let positionindex=document.getElementById("preflopsolverposition").value
	let contextindex=document.getElementById("preflopsolvercontext").value
	return preflopsolverjobid+"|"+positionindex+"|"+contextindex
}

function preflopsolverloadcontext(){
	if(!preflopsolverresult||!preflopsolverjobid){ return }
	let positionindex=parseInt(document.getElementById("preflopsolverposition").value,10)
	let contextindex=parseInt(document.getElementById("preflopsolvercontext").value,10)
	let selectedposition=null
	for(let i=0;i<preflopsolverresult["positionlist"].length;i=i+1){
		if(preflopsolverresult["positionlist"][i]["playerindex"]==positionindex){ selectedposition=preflopsolverresult["positionlist"][i] }
	}
	let contextlist=selectedposition&&Array.isArray(selectedposition["contextlist"])?selectedposition["contextlist"]:[]
	if(!Number.isInteger(contextindex)||contextindex<0||contextindex>=contextlist.length){ return }
	let metadata=contextlist[contextindex]
	let cachekey=preflopsolvercontextcachekey()
	let context=preflopsolvercontextcache[cachekey]
	if(!context&&metadata["frequencymap"]){
		context=metadata
		preflopsolvercontextcache[cachekey]=context
	}
	if(context){
		preflopsolverrendergrid()
	}else if(preflopsolvercontextrequestkey!=cachekey){
		preflopsolvercontextrequestkey=cachekey
		document.getElementById("preflopsolverdetail").textContent=preflopsolvertext("solver_context_loading")
		fetch(AJAXURL+"getpreflopsolve/"+preflopsolverjobid+"?playerindex="+positionindex+"&contextindex="+contextindex,{
			"method":"GET",
			"headers":{"Accept":"application/json"}
		}).then(function(response){
			return response.json().then(function(data){
				if(!response.ok||!data["success"]||!data["data"]["selectedcontext"]){
					throw new Error(data["data"]||"ERROR_request_data_not_found")
				}
				return data["data"]["selectedcontext"]
			})
		}).then(function(selectedcontext){
			preflopsolvercontextcache[cachekey]=selectedcontext
			if(preflopsolvercontextrequestkey==cachekey){ preflopsolvercontextrequestkey="" }
			if(preflopsolvercontextcachekey()==cachekey){ preflopsolverrendergrid() }
		}).catch(function(){
			if(preflopsolvercontextrequestkey==cachekey){ preflopsolvercontextrequestkey="" }
			if(preflopsolvercontextcachekey()==cachekey){ document.getElementById("preflopsolverdetail").textContent=preflopsolvertext("solver_context_error") }
		})
	}
}

function preflopsolverhandlabel(row,column){
	if(row==column){ return GTORANKS_HE[row]+GTORANKS_HE[column] }
	if(row<column){ return GTORANKS_HE[row]+GTORANKS_HE[column]+"s" }
	return GTORANKS_HE[column]+GTORANKS_HE[row]+"o"
}

function preflopsolveractionclass(action){
	if(action.indexOf("allin")>=0||action.indexOf("jam")>=0){ return "bg-amber-500/20 text-amber-100 border-amber-400/30" }
	if(action.indexOf("raise")>=0||action.indexOf("bet")>=0||action.indexOf("open")>=0){ return "bg-emerald-500/20 text-emerald-100 border-emerald-400/30" }
	if(action.indexOf("call")>=0||action.indexOf("check")>=0){ return "bg-sky-500/15 text-sky-100 border-sky-400/20" }
	return "bg-zinc-800 text-zinc-300 border-zinc-700"
}

function preflopsolveractionlabel(action){
	if(typeof gtoactionlabel=="function"){
		return gtoactionlabel(action)
	}
	return action
}

function preflopsolverrendergrid(){
	if(!preflopsolverresult){ return }
	let positionindex=parseInt(document.getElementById("preflopsolverposition").value,10)
	let contextindex=parseInt(document.getElementById("preflopsolvercontext").value,10)
	let position=null
	for(let i=0;i<preflopsolverresult["positionlist"].length;i=i+1){
		if(preflopsolverresult["positionlist"][i]["playerindex"]==positionindex){
			position=preflopsolverresult["positionlist"][i]
		}
	}
	let context=preflopsolvercontextcache[preflopsolvercontextcachekey()]||null
	if(!context&&position&&Array.isArray(position["contextlist"])&&Number.isInteger(contextindex)){
		let contextmetadata=position["contextlist"][contextindex]
		if(contextmetadata&&contextmetadata["frequencymap"]){ context=contextmetadata }
	}
	let gridnode=document.getElementById("preflopsolvergrid")
	let buttonlist=[]
	for(let row=0;row<GTORANKS_HE.length;row=row+1){
		for(let column=0;column<GTORANKS_HE.length;column=column+1){
			let hand=preflopsolverhandlabel(row,column)
			let frequencymap=context?context["frequencymap"][hand]:null
			let actionlist=[]
			if(frequencymap){
				for(let action in frequencymap){ actionlist.push([action,frequencymap[action]]) }
				actionlist.sort(function(left,right){ return right[1]-left[1] })
			}
			let action=actionlist.length?actionlist[0][0]:""
			let percent=actionlist.length?Math.round(actionlist[0][1]*100)+"%":"—"
			let disabled=actionlist.length?"":" disabled"
			let selected=preflopsolverselectedhand==hand?"true":"false"
			let cssclass="preflopsolvercell rounded-lg border text-[11px] font-bold transition hover:brightness-125 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 disabled:cursor-default disabled:opacity-35 "+(action?preflopsolveractionclass(action):"bg-zinc-900 text-zinc-600 border-zinc-800")
			buttonlist.push(`<button type="button" class="${cssclass}" data-hand="${hand}" aria-pressed="${selected}"${disabled}><span>${hand}</span><span class="text-[11px] font-medium">${percent}</span></button>`)
		}
	}
	gridnode.innerHTML=buttonlist.join("")
	let celllist=gridnode.querySelectorAll("[data-hand]")
	for(let i=0;i<celllist.length;i=i+1){
		celllist[i].addEventListener("click",function(){
			preflopsolverselectedhand=this.dataset.hand
			preflopsolverrendergrid()
			preflopsolverrenderdetail(this.dataset.hand)
		})
	}
	if(preflopsolverselectedhand){
		preflopsolverrenderdetail(preflopsolverselectedhand)
	}else if(context){
		document.getElementById("preflopsolverdetail").textContent=preflopsolvertext("solver_detail_empty")
	}else if(Number.isInteger(contextindex)){
		document.getElementById("preflopsolverdetail").textContent=preflopsolvertext("solver_context_loading")
	}else{
		document.getElementById("preflopsolverdetail").textContent=preflopsolvertext("solver_detail_empty")
	}
}

function preflopsolverrenderdetail(hand){
	let detailnode=document.getElementById("preflopsolverdetail")
	let positionindex=parseInt(document.getElementById("preflopsolverposition").value,10)
	let contextindex=parseInt(document.getElementById("preflopsolvercontext").value,10)
	let selectedposition=null
	for(let i=0;i<preflopsolverresult["positionlist"].length;i=i+1){
		if(preflopsolverresult["positionlist"][i]["playerindex"]==positionindex){ selectedposition=preflopsolverresult["positionlist"][i] }
	}
	let selectedcontext=preflopsolvercontextcache[preflopsolvercontextcachekey()]||null
	if(!selectedcontext&&selectedposition&&Array.isArray(selectedposition["contextlist"])&&Number.isInteger(contextindex)){
		let contextmetadata=selectedposition["contextlist"][contextindex]
		if(contextmetadata&&contextmetadata["frequencymap"]){ selectedcontext=contextmetadata }
	}
	let frequencymap=selectedcontext?selectedcontext["frequencymap"][hand]:null
	if(!frequencymap){
		detailnode.textContent=hand+" · "+preflopsolvertext("solver_hand_uncovered")
		return
	}
	let actionlist=[]
	for(let action in frequencymap){ actionlist.push([action,frequencymap[action]]) }
	actionlist.sort(function(left,right){ return right[1]-left[1] })
	let html=`<div class="mb-3 font-extrabold text-zinc-100">${preflopsolvercontextlabel(selectedcontext,selectedposition["position"])} · ${hand}</div><div class="flex flex-wrap gap-2">`
	for(let i=0;i<actionlist.length;i=i+1){
		html=html+`<span class="rounded-xl px-3 py-2 text-xs font-bold ${preflopsolveractionclass(actionlist[i][0])}">${preflopsolveractionlabel(actionlist[i][0])} ${Math.round(actionlist[i][1]*1000)/10}%</span>`
	}
	html=html+"</div>"
	detailnode.innerHTML=html
}

function preflopsolverinit(){
	preflopsolverrendermatchups()
	preflopsolverrenderinputs()
	let submitnode=document.getElementById("preflopsolvesubmit")
	let positionnode=document.getElementById("preflopsolverposition")
	let contextnode=document.getElementById("preflopsolvercontext")
	let gridnode=document.getElementById("preflopsolvergrid")
	let matchupnode=document.getElementById("preflopsolvermatchup")
	let tabletypenode=document.getElementById("gtotabletype")
	if(submitnode){ submitnode.addEventListener("click",preflopsolverqueue) }
	if(matchupnode){ matchupnode.addEventListener("change",function(){
		let stacklist=[]
		for(let i=0;i<2;i=i+1){
			let input=document.getElementById("preflopsolverstack"+i)
			stacklist.push(input?input.value:PREFLOPSOLVERDEFAULTSTACKLIST2MAX[i])
		}
		preflopsolverrenderinputs()
		for(let i=0;i<stacklist.length;i=i+1){
			let input=document.getElementById("preflopsolverstack"+i)
			if(input){ input.value=stacklist[i] }
		}
	}) }
	if(positionnode){ positionnode.addEventListener("change",function(){ preflopsolverselectedhand=""; preflopsolverselectedcontext=""; preflopsolverrendercontextlist(); preflopsolverrendergrid() }) }
	if(contextnode){ contextnode.addEventListener("change",function(){ let contextindex=parseInt(contextnode.value,10); let positionindex=parseInt(positionnode.value,10); if(Number.isInteger(contextindex)){ preflopsolverselectedcontext=String(positionindex)+"|"+contextindex }; preflopsolverselectedhand=""; preflopsolverloadcontext() }) }
	if(gridnode){ gridnode.addEventListener("keydown",function(event){ if(event.key=="Enter"||event.key==" "){ let target=event.target.closest("[data-hand]"); if(target){ target.click(); event.preventDefault() } } }) }
	if(tabletypenode&&typeof MutationObserver!="undefined"){
		preflopsolvertableobserver=new MutationObserver(function(){ preflopsolverrenderinputs(); preflopsolvercheckavailability() })
		preflopsolvertableobserver.observe(tabletypenode,{"childList":true,"subtree":true})
	}
	preflopsolverapplylanguage()
}

document.addEventListener("DOMContentLoaded",preflopsolverinit)
