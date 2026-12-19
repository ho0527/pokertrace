function quicktext(key){
    return i18ntext("quickhandcapture."+key)||key
}

const PARAMETERS=new URLSearchParams(location.search)
const TABLEID=PARAMETERS.get("tableid")||""
const HANDID=PARAMETERS.get("handid")||""
const TOKEN=weblsget(WEBLSNAME+"token")
const POSITIONLIST=["BTN","SB","BB","UTG","UTG+1","UTG+2","MP","LJ","HJ","CO"]
const HOLDEMCODELIST=["HE","HOLDEM","HOLD'EM","NLH","NLHE"]
const POSITIONBYCOUNT={
    "2":["SB","BB"],
    "3":["BTN","SB","BB"],
    "4":["BTN","SB","BB","UTG"],
    "5":["BTN","SB","BB","UTG","CO"],
    "6":["BTN","SB","BB","UTG","HJ","CO"],
    "7":["BTN","SB","BB","UTG","LJ","HJ","CO"],
    "8":["BTN","SB","BB","UTG","UTG+1","LJ","HJ","CO"],
    "9":["BTN","SB","BB","UTG","UTG+1","MP","LJ","HJ","CO"],
    "10":["BTN","SB","BB","UTG","UTG+1","UTG+2","MP","LJ","HJ","CO"]
}
const STREETLIST=[
    [quicktext("preflop"),quicktext("preflophint")],
    [quicktext("flop"),quicktext("flophint")],
    [quicktext("turn"),quicktext("turnhint")],
    [quicktext("river"),quicktext("riverhint")]
]
const ACTIONLIST=["過牌","下注","跟注","加注到","棄牌","全下"]
const ACTIONKEYLIST=["check","bet","call","raise","fold","allin"]
const EDITOR=document.querySelector("#editor")
const REVIEWFORM=document.querySelector("#reviewform")
const EDITMESSAGE=document.querySelector("#editmessage")
const SUITLIST=[["♠",quicktext("spade"),"s"],["♥",quicktext("heart"),"h"],["♦",quicktext("diamond"),"d"],["♣",quicktext("club"),"c"]]
const RANKLIST="AKQJT98765432"
const UNITFORMAT=new Intl.NumberFormat(document.documentElement.lang)
const PAGESTATUS=document.querySelector("#pagestatus")
let table={}
let defaults={}
let storagekey=""
let blindmemkey=""
let rememberedblinds=null
let recordlist=[]
let blindlevellist=[]
let draft=null
let streetindex=0
let reviewrecord=null
let busyed=false

function blankhand(){
    return {
        "fieldlist": {...defaults,...(rememberedblinds||{}),"playercount":"","position":""},
        "rivals": {},
        "actionlist": [[],[],[],[]],
        "rivalnumber":0,
        "selfseating":table.selfseating,
        "clientkey":crypto.randomUUID()
    }
}

function loadrememberedblinds(){
    let result=null
    let saved=weblsget(blindmemkey)||""
    if(saved!=""){
        try{
            const PARSED=JSON.parse(saved)
            result={
                "smallblind":String(PARSED.smallblind||""),
                "bigblind":String(PARSED.bigblind||""),
                "ante":String(PARSED.ante||"")
            }
        }catch(error){
            result=null
        }
    }
    return result
}

function saverememberedblinds(fields){
    const SB=String(fields.smallblind||"")
    const BB=String(fields.bigblind||"")
    if(SB!=""&&BB!=""){
        rememberedblinds={
            "smallblind":SB,
            "bigblind":BB,
            "ante":String(fields.ante||"")
        }
        weblsset(blindmemkey,JSON.stringify(rememberedblinds))
    }
}

function control(label,handler){
    const BUTTON=document.createElement("input")
    BUTTON.type="button"
    BUTTON.className="control"
    BUTTON.value=label
    BUTTON.addEventListener("click",handler)
    return BUTTON
}

function quickchip(label,handler){
    const BUTTON=document.createElement("input")
    BUTTON.type="button"
    BUTTON.className="chip"
    BUTTON.value=label
    BUTTON.addEventListener("click",handler)
    return BUTTON
}

function appendquicktext(input,text){
    let separator=""
    if(input.value&&!/\s$/.test(input.value)){
        separator=" "
    }
    input.value=input.value+separator+text
    input.dispatchEvent(new Event("input",{"bubbles":true}))
    input.focus()
}

function buildquickchips(input,keylist){
    const ROW=document.createElement("div")
    ROW.className="quickchips"
    ROW.setAttribute("role","group")
    ROW.setAttribute("aria-label",quicktext("quickfill"))
    for(const KEY of keylist){
        const TEXT=quicktext(KEY).trim()
        ROW.append(quickchip(TEXT,function(){
            appendquicktext(input,TEXT)
        }))
    }
    return ROW
}

function option(select,label,value){
    const OPTION=document.createElement("option")
    OPTION.value=value
    OPTION.textContent=label
    select.append(OPTION)
}

function announce(element,message,failed=false){
    element.textContent=message
    element.dataset.error=String(failed)
}

function persist(){
    try{
        sessionStorage.setItem(storagekey,JSON.stringify(draft))
        return true
    }catch(error){
        // The current form is still available, and saving to the server remains possible.
    }
    return false
}

function positionoptions(select){
    option(select,quicktext("unknownpos"),"")
    let positions=POSITIONBYCOUNT[String(draft.fieldlist.playercount)]
    if(!positions){
        positions=POSITIONLIST
    }
    for(const POSITION of positions){
        option(select,POSITION,POSITION)
    }
}

function refreshpositions(){
    const HEROSELECT=EDITOR.elements.position
    HEROSELECT.replaceChildren()
    positionoptions(HEROSELECT)
    HEROSELECT.value=draft.fieldlist.position
    draft.fieldlist.position=HEROSELECT.value
}

function playerlabel(hand,key){
    if(key=="hero"){
        return [quicktext("hero"),hand.fieldlist.position].filter(Boolean).join(" · ")
    }
    const RIVAL=hand.rivals[key]
    return RIVAL?[RIVAL.label,RIVAL.position].filter(Boolean).join(" · "):quicktext("unknownactor")
}

function applyfields(form,data){
    for(const FIELD of form.elements){
        if(FIELD.name&&FIELD.type!="button"&&FIELD.type!="submit"){
            if(FIELD.type=="checkbox"){
                FIELD.checked=Boolean(data[FIELD.name])
            }else{
                FIELD.value=data[FIELD.name]||""
            }
        }
    }
}

function readfields(form){
    const DATA={}
    for(const FIELD of form.elements){
        if(FIELD.name&&FIELD.type!="button"&&FIELD.type!="submit"){
            if(FIELD.type=="checkbox"){
                DATA[FIELD.name]=FIELD.checked
            }else{
                DATA[FIELD.name]=FIELD.value
            }
        }
    }
    return DATA
}

function rendercontext(){
    const SEAT=draft.selfseating
    document.querySelector("#heroseat").textContent=SEAT?quicktext("seatprefix")+SEAT:quicktext("noseat")
}

function chiplabel(value){
    return value?UNITFORMAT.format(value):"—"
}

function buildblindstructure(){
    const SELECT=document.querySelector("#blindstructure")
    SELECT.replaceChildren()
    option(SELECT,quicktext("custom"),"")
    for(const LEVEL of blindlevellist){
        let label="L"+LEVEL.number+"　"+UNITFORMAT.format(LEVEL.smallblind)+" / "+UNITFORMAT.format(LEVEL.bigblind)
        if(LEVEL.ante){
            label=label+"　"+quicktext("ante")+" "+UNITFORMAT.format(LEVEL.ante)
        }
        option(SELECT,label,String(LEVEL.index))
    }
    SELECT.addEventListener("change",function(){
        let chosen=null
        for(const LEVEL of blindlevellist){
            if(String(LEVEL.index)==SELECT.value){
                chosen=LEVEL
            }
        }
        if(chosen){
            EDITOR.elements.smallblind.value=chosen.smallblind
            EDITOR.elements.bigblind.value=chosen.bigblind
            EDITOR.elements.ante.value=chosen.ante||""
            EDITOR.elements.smallblind.dispatchEvent(new Event("input",{"bubbles":true}))
            saverememberedblinds({"smallblind":chosen.smallblind,"bigblind":chosen.bigblind,"ante":chosen.ante})
        }
        toggleblindcustom()
    })
}

function syncblindstructure(){
    const SELECT=document.querySelector("#blindstructure")
    let matchvalue=""
    for(const LEVEL of blindlevellist){
        if(String(LEVEL.smallblind)==String(draft.fieldlist.smallblind||"")&&String(LEVEL.bigblind)==String(draft.fieldlist.bigblind||"")){
            matchvalue=String(LEVEL.index)
        }
    }
    SELECT.value=matchvalue
    toggleblindcustom()
}

function toggleblindcustom(){
    document.querySelector("#blindcustomfields").hidden=Boolean(document.querySelector("#blindstructure").value)
}

async function buildgametype(game){
    const SELECT=document.querySelector("#gametype")
    const SESSIONCODE=String(game&&game.code||"HE").toUpperCase()
    let gamelist=[]
    try{
        const TYPEDATA=await request("GET","gettypelist")
        gamelist=TYPEDATA.game||[]
    }catch(error){
        gamelist=[]
    }
    SELECT.replaceChildren()
    let matched=false
    for(const ROW of gamelist){
        const CODE=String(ROW.code||"").toUpperCase()
        if(CODE&&CODE!="ZZ"){
            option(SELECT,ROW.name||CODE,CODE)
            if(CODE==SESSIONCODE){
                matched=true
            }
        }
    }
    if(!matched){
        option(SELECT,game&&game.name||SESSIONCODE,SESSIONCODE)
    }
    SELECT.value=SESSIONCODE
    SELECT.addEventListener("change",function(){
        if(!HOLDEMCODELIST.includes(SELECT.value)){
            location.href="quickhandlegacy.html?tableid="+encodeURIComponent(TABLEID)+"&quickgame="+encodeURIComponent(SELECT.value)
        }
    })
}

function buildplayercount(){
    const SELECT=EDITOR.elements.playercount
    SELECT.replaceChildren()
    option(SELECT,quicktext("counthint"),"")
    for(let i=2;i<=10;i=i+1){
        option(SELECT,String(i)+quicktext("playerunits"),String(i))
    }
}

function syncrivals(){
    let target=0
    const COUNT=Number(draft.fieldlist.playercount)
    if(COUNT>=2){
        target=COUNT-1
    }
    for(let i=1;i<=target;i=i+1){
        const KEY="rival"+i
        if(!draft.rivals[KEY]){
            draft.rivals[KEY]={"label":quicktext("rivalprefix")+i,"position":"","stack":"","read":""}
        }
    }
    for(const KEY of Object.keys(draft.rivals)){
        const NUMBER=Number(KEY.replace("rival",""))
        if(NUMBER>target){
            const RIVAL=draft.rivals[KEY]
            const USED=draft.actionlist.some(function(list){
                return list.some(function(action){
                    return action.seat==KEY
                })
            })
            const HASDATA=RIVAL.position||(RIVAL.stack||"").trim()||(RIVAL.read||"").trim()||(RIVAL.cards||"").trim()
            if(!USED&&!HASDATA){
                delete draft.rivals[KEY]
            }
        }
    }
    let maxnumber=0
    for(const KEY of Object.keys(draft.rivals)){
        maxnumber=Math.max(maxnumber,Number(KEY.replace("rival","")))
    }
    draft.rivalnumber=maxnumber
}

function renderrivals(){
    const DETAILS=document.querySelector("#rivaldetails")
    DETAILS.replaceChildren()
    for(const [KEY,RIVAL] of Object.entries(draft.rivals)){
        const ROW=document.createElement("div")
        ROW.className="rivalrow"
        ROW.setAttribute("role","group")
        ROW.setAttribute("aria-label",RIVAL.label)
        ROW.innerHTML='<div class="rivalhead"><h3></h3></div><div class="fields">'+
            '<label>'+quicktext("position")+'<select></select></label>'+
            '<label>'+quicktext("stack")+'<input type="text" maxlength="40"></label>'+
            '<label class="rivalread">'+quicktext("read")+'<input type="text" maxlength="160"></label></div>'+
            '<fieldset class="cardfield rivalcards"><legend>'+quicktext("cards")+'</legend></fieldset>'
        ROW.querySelector("h3").textContent=RIVAL.label
        const SELECT=ROW.querySelector("select")
        const INPUTLIST=ROW.querySelectorAll("input")
        INPUTLIST[0].placeholder=quicktext("estimatestack")
        INPUTLIST[1].placeholder=quicktext("readhint")
        positionoptions(SELECT)
        SELECT.value=RIVAL.position
        INPUTLIST[0].value=RIVAL.stack
        INPUTLIST[1].value=RIVAL.read
        SELECT.addEventListener("change",function(){
            RIVAL.position=SELECT.value
            renderactionseats()
            persist()
        })
        INPUTLIST[0].addEventListener("input",function(){
            RIVAL.stack=INPUTLIST[0].value
            persist()
        })
        INPUTLIST[1].addEventListener("input",function(){
            RIVAL.read=INPUTLIST[1].value
            persist()
        })
        const CARDFIELD=ROW.querySelector(".cardfield")
        mountcardfield(CARDFIELD,RIVAL.label+quicktext("opponentcards"),2,"",quicktext("cardhint"),function(value){
            RIVAL.cards=value
            persist()
        })
        CARDFIELD.querySelector(".cardentry input").value=RIVAL.cards||""
        syncfield(CARDFIELD)
        DETAILS.append(ROW)
    }
    document.querySelector("#rivalhint").textContent=quicktext("rivalhint")
}

function renderstreetselection(){
    const BUTTONLIST=document.querySelectorAll("#streetnav input")
    const PANELLIST=document.querySelectorAll(".street")
    for(let i=0;i<STREETLIST.length;i=i+1){
        BUTTONLIST[i].setAttribute("aria-pressed",String(i==streetindex))
        PANELLIST[i].dataset.active=String(i==streetindex)
    }
}

function renderactions(index){
    const ACTIONS=document.querySelectorAll(".actionlist")[index]
    ACTIONS.replaceChildren()
    for(let j=0;j<draft.actionlist[index].length;j=j+1){
        const ACTION=draft.actionlist[index][j]
        const ROW=document.createElement("li")
        ROW.textContent=playerlabel(draft,ACTION.seat)+" · "+quicktext(ACTIONKEYLIST[ACTIONLIST.indexOf(ACTION.action)])+(ACTION.amount?" "+ACTION.amount:"")
        const REMOVE=control(quicktext("remove"),function(){
            draft.actionlist[index].splice(j,1)
            persist()
            renderactions(index)
        })
        REMOVE.setAttribute("aria-label",quicktext("removeprefix")+ROW.textContent)
        ROW.append(REMOVE)
        ACTIONS.append(ROW)
    }
}

function buildstreets(){
    const NAV=document.querySelector("#streetnav")
    const STREETAREA=document.querySelector("#streets")
    for(let i=0;i<STREETLIST.length;i=i+1){
        const NAME=STREETLIST[i][0]
        NAV.append(control(NAME,function(){
            streetindex=i
            renderstreetselection()
        }))
        const PANEL=document.createElement("section")
        PANEL.className="street"
        PANEL.innerHTML=
            '<label for="note'+i+'">'+NAME+'</label>'+
            '<input type="text" class="streetnote" id="note'+i+'" name="street'+i+'" maxlength="240">'+
            (i?'<fieldset class="cardfield boardfield"><legend>'+quicktext("board")+'</legend></fieldset>':"")+
            '<details><summary>'+quicktext("actions")+'</summary><div class="detailbody">'+
            '<ol class="actionlist" aria-label="'+NAME+quicktext("actionssuffix")+'"></ol><div class="actionform">'+
            '<label>'+quicktext("actor")+'<select aria-label="'+NAME+quicktext("actorsuffix")+'"></select></label>'+
            '<label>'+quicktext("action")+'<select aria-label="'+NAME+quicktext("actionsselect")+'"></select></label>'+
            '<label>'+quicktext("amount")+'<input type="text" maxlength="40"></label>'+
            '</div></div></details>'
        const NOTEFIELD=PANEL.querySelector(".streetnote")
        NOTEFIELD.placeholder=STREETLIST[i][1]
        NOTEFIELD.insertAdjacentElement("afterend",buildquickchips(NOTEFIELD,["hero","rivalprefix","check","bet","call","raise","fold","allin"]))
        if(i>0){
            let limit=1
            let placeholder=quicktext("rankhint")
            if(i==1){
                limit=3
                placeholder=quicktext("boardhint")
            }
            mountcardfield(PANEL.querySelector(".cardfield"),NAME+quicktext("boardtitle"),limit,"board"+i,placeholder)
        }
        const SELECTLIST=PANEL.querySelectorAll("select")
        const AMOUNT=PANEL.querySelector(".actionform input")
        AMOUNT.placeholder=quicktext("amounthint")
        SELECTLIST[0].className="actionseat"
        for(const ACTION of ACTIONLIST){
            option(SELECTLIST[1],quicktext(ACTIONKEYLIST[ACTIONLIST.indexOf(ACTION)]),ACTION)
        }
        PANEL.querySelector(".actionform").append(control(quicktext("addaction"),function(){
            draft.actionlist[i].push({
                "seat":SELECTLIST[0].value,"action":SELECTLIST[1].value,"amount":AMOUNT.value.trim()
            })
            AMOUNT.value=""
            renderactions(i)
            persist()
        }))
        STREETAREA.append(PANEL)
    }
    renderstreetselection()
}

function renderactionseats(){
    for(const SELECT of document.querySelectorAll(".actionseat")){
        const PREVIOUS=SELECT.value||"hero"
        SELECT.replaceChildren()
        option(SELECT,playerlabel(draft,"hero"),"hero")
        for(const KEY of Object.keys(draft.rivals)){
            option(SELECT,playerlabel(draft,KEY),KEY)
        }
        SELECT.value=PREVIOUS
        if(!SELECT.value){
            SELECT.value="hero"
        }
    }
    for(let i=0;i<STREETLIST.length;i=i+1){
        renderactions(i)
    }
}

function meaningful(){
    const DATA=draft.fieldlist
    return ["playercount","position","cards","stack","thought","showdown","result","street0","street1","street2","street3","board1","board2","board3"].some(function(key){
        return DATA[key]?.trim()
    })||draft.actionlist.some(function(list){
        return list.length>0
    })||Object.values(draft.rivals).some(function(rival){
        return rival.position||rival.read.trim()||rival.stack.trim()||rival.cards?.trim()
    })
}

function renderview(view){
    EDITOR.hidden=view!="edit"
    document.querySelector("#list").hidden=view!="list"
    document.querySelector("#review").hidden=view!="review"
    for(const BUTTON of document.querySelectorAll(".views [data-view]")){
        BUTTON.setAttribute("aria-pressed",String(BUTTON.dataset.view==view))
        if(BUTTON.dataset.view=="list"){
            BUTTON.value=quicktext("listprefix")+recordlist.length+")"
        }
    }
    if(view=="list"){
        renderlist()
    }
}

function rendereditor(){
    EDITOR.elements.position.replaceChildren()
    positionoptions(EDITOR.elements.position)
    applyfields(EDITOR,draft.fieldlist)
    syncblindstructure()
    for(const FIELD of EDITOR.querySelectorAll(".cardfield")){
        syncfield(FIELD)
    }
    rendercontext()
    syncrivals()
    renderrivals()
    renderactionseats()
    document.querySelector("#handtitle").textContent=draft.id?quicktext("edit"):quicktext("quicknote")
    document.querySelector("#savenext").hidden=Boolean(draft.id)
    document.querySelector("#outcome").open=false
    document.querySelector("#legacyshowdown").hidden=!draft.fieldlist.showdown
    for(const DETAILS of EDITOR.querySelectorAll(".street details")){
        DETAILS.open=false
        DETAILS.querySelector(".actionform input").value=""
    }
}

function openrecord(record,reviewed){
    if(reviewed){
        reviewrecord=record
        const DATA=record.fieldlist
        const SUMMARY=document.querySelector("#reviewhand")
        SUMMARY.replaceChildren()
        const HEAD=document.createElement("p")
        HEAD.textContent=[DATA.cards||quicktext("nocards"),DATA.position,record.selfseating?quicktext("seatprefix")+record.selfseating:"",DATA.playercount?DATA.playercount+quicktext("playerunits"):"",quicktext("blindprefix")+chiplabel(DATA.smallblind)+" / "+chiplabel(DATA.bigblind)].filter(Boolean).join(" · ")
        SUMMARY.append(HEAD)
        if(DATA.stack){
            const STACK=document.createElement("p")
            STACK.textContent=quicktext("mystack")+"｜"+DATA.stack
            SUMMARY.append(STACK)
        }
        for(const [KEY,RIVAL] of Object.entries(record.rivals)){
            const OPPONENT=document.createElement("p")
            OPPONENT.textContent=[playerlabel(record,KEY),RIVAL.stack,RIVAL.read].filter(Boolean).join(" · ")
            SUMMARY.append(OPPONENT)
        }
        for(let i=0;i<STREETLIST.length;i=i+1){
            const PARTLIST=[DATA["board"+i],DATA["street"+i]]
            for(const ACTION of record.actionlist[i]){
                PARTLIST.push(playerlabel(record,ACTION.seat)+" "+quicktext(ACTIONKEYLIST[ACTIONLIST.indexOf(ACTION.action)])+(ACTION.amount?" "+ACTION.amount:""))
            }
            const DESCRIPTION=PARTLIST.filter(Boolean).join(" · ")
            if(DESCRIPTION){
                const STREET=document.createElement("p")
                STREET.textContent=STREETLIST[i][0]+"｜"+DESCRIPTION
                SUMMARY.append(STREET)
            }
        }
        const THOUGHT=document.createElement("p")
        THOUGHT.textContent=quicktext("thought")+"｜"+(DATA.thought||quicktext("noentry"))
        SUMMARY.append(THOUGHT)
        document.querySelector("#reviewoutcome").open=false
        const RESULTLIST=[]
        for(const [KEY,RIVAL] of Object.entries(record.rivals)){
            if(RIVAL.cards){
                RESULTLIST.push(playerlabel(record,KEY)+"｜"+RIVAL.cards)
            }
        }
        if(DATA.showdown){
            RESULTLIST.push(quicktext("oldshown")+"｜"+DATA.showdown)
        }
        if(DATA.result){
            RESULTLIST.push(quicktext("result")+"｜"+DATA.result)
        }
        document.querySelector("#reviewresult").textContent=RESULTLIST.join("\n")||"尚未記錄結果。"
        applyfields(REVIEWFORM,record.review||{})
        announce(document.querySelector("#reviewmessage"),"")
        renderview("review")
    }else{
        if(draft.id!=record.id){
            if(meaningful()&&!window.confirm(quicktext("replacedraft"))){
                return
            }
            draft=structuredClone(record)
        }
        persist()
        updatehandurl(record.id)
        streetindex=0
        renderstreetselection()
        rendereditor()
        announce(EDITMESSAGE,"")
        renderview("edit")
    }
}

function renderlist(){
    const LIST=document.querySelector("#savedlist")
    LIST.replaceChildren()
    if(!recordlist.length){
        const EMPTY=document.createElement("p")
        EMPTY.className="muted"
        EMPTY.textContent=quicktext("empty")
        LIST.append(EMPTY)
    }
    for(const RECORD of recordlist){
        const ROW=document.createElement("article")
        ROW.className="savedrow"
        const INFO=document.createElement("div")
        const TITLE=document.createElement("strong")
        const CAPTION=document.createElement("p")
        CAPTION.className="hint"
        TITLE.textContent=RECORD.cards||quicktext("nocards")
        CAPTION.textContent=ptformatdatetime(RECORD.createtime)+" · "+(RECORD.reviewed?quicktext("reviewed"):quicktext("pendingreview"))
        INFO.append(TITLE,CAPTION)
        const ACTIONS=document.createElement("div")
        ACTIONS.className="controls"
        ACTIONS.append(control(quicktext("complete"),function(){
            loadrecord(RECORD.id,false)
        }),control(quicktext("review"),function(){
            loadrecord(RECORD.id,true)
        }))
        ROW.append(INFO,ACTIONS)
        LIST.append(ROW)
    }
}

async function request(method,path,data=null){
    const OPTIONS={
        "method":method,
        "headers":{"Authorization":"Bearer "+TOKEN},
        "signal":AbortSignal.timeout(20000)
    }
    if(data!=null){
        OPTIONS.headers["Content-Type"]="application/json"
        OPTIONS.body=JSON.stringify(data)
    }
    let result=null
    try{
        const RESPONSE=await fetch(AJAXURL+path,OPTIONS)
        result=await RESPONSE.json()
    }catch(error){
        throw new Error(pterror("NETWORK_ERROR"))
    }
    if(!result?.success){
        throw new Error(pterror(result?.data||"ERROR_database_error"))
    }
    return result.data
}

function setbusy(value){
    busyed=value
    for(const ELEMENT of document.querySelectorAll("#editor,#review,#list,#quickviews")){
        ELEMENT.inert=value
        ELEMENT.setAttribute("aria-busy",String(value))
    }
}

function updatehandurl(id){
    const URLVALUE=new URL(location.href)
    if(id){
        URLVALUE.searchParams.set("handid",id)
    }else{
        URLVALUE.searchParams.delete("handid")
    }
    history.replaceState(history.state,"",URLVALUE)
}

async function saverecord(record){
    if(record.id){
        return await request("PUT","edithand/"+encodeURIComponent(record.id),{"quickcapture":record})
    }
    return await request("POST","newhand/"+encodeURIComponent(TABLEID),{"quickcapture":record})
}

async function refreshrecords(){
    const LISTMESSAGE=document.querySelector("#listmessage")
    announce(LISTMESSAGE,quicktext("loadhands"))
    try{
        recordlist=await request("GET","gethandlist/"+encodeURIComponent(TABLEID)+"?quickcapture=1")
        document.querySelector('.views [data-view="list"]').value=quicktext("listprefix")+recordlist.length+")"
        renderlist()
        announce(LISTMESSAGE,"")
    }catch(error){
        announce(LISTMESSAGE,error.message,true)
    }
}

async function fetchrecord(id){
    const ROW=await request("GET","gethand/"+encodeURIComponent(id))
    if(String(ROW.tableid)!=TABLEID){
        throw new Error(pterror("ERROR_hand_not_found"))
    }
    if(!ROW.quickcapture){
        if(ROW.recordtype=="quickhand"){
            location.replace("quickhandlegacy.html"+location.search)
            return null
        }
        throw new Error(pterror("ERROR_hand_not_found"))
    }
    return {...ROW.quickcapture,"id":ROW.id,"selfseating":ROW.selfseating,"created":ROW.createtime}
}

async function loadrecord(id,reviewed){
    if(busyed){
        return
    }
    setbusy(true)
    const LISTMESSAGE=document.querySelector("#listmessage")
    announce(LISTMESSAGE,quicktext("loadhands"))
    let record=null
    try{
        record=await fetchrecord(id)
        announce(LISTMESSAGE,"")
    }catch(error){
        announce(LISTMESSAGE,error.message,true)
    }finally{
        setbusy(false)
    }
    if(record){
        openrecord(record,reviewed)
    }
}

async function initquickhand(){
    if(!/^\d+$/.test(TABLEID)||HANDID&&!/^\d+$/.test(HANDID)){
        announce(PAGESTATUS,pterror("ERROR_table_not_found"),true)
        return
    }
    document.querySelector("#back").href="table.html?id="+encodeURIComponent(TABLEID)+"#2"
    if(!TOKEN){
        location.replace("signin.html")
        return
    }
    try{
        const CONTEXT=await request("GET","gethandcontext/"+encodeURIComponent(TABLEID)+"?quickcapture=1")
        if(CONTEXT.quickcaptureversion!=2){
            location.replace("quickhandlegacy.html"+location.search)
            return
        }
        table=CONTEXT.table
        const GAME=CONTEXT.game
        if(!HANDID&&GAME&&!HOLDEMCODELIST.includes(GAME.code.toUpperCase())){
            location.replace("quickhandlegacy.html?tableid="+encodeURIComponent(TABLEID))
            return
        }
        const BLINDS=CONTEXT.timerlevel
        defaults={
            "smallblind":String(BLINDS.smallblind??""),
            "bigblind":String(BLINDS.bigblind??""),
            "ante":String(BLINDS.ante??"")
        }
        if(defaults.smallblind=="0"){
            defaults.smallblind=""
        }
        if(defaults.bigblind=="0"){
            defaults.bigblind=""
        }
        const ANTE=CONTEXT.session.antemode=="ante"?quicktext("ante"):quicktext("bigblindante")
        document.querySelector("#antefieldtitle").textContent=ANTE
        blindlevellist=CONTEXT.levellist||[]
        storagekey=WEBLSNAME+"quickcapture:"+CONTEXT.userid+":"+TABLEID
        blindmemkey=WEBLSNAME+"quickblinds:"+CONTEXT.userid+":"+TABLEID
        rememberedblinds=loadrememberedblinds()
        draft=blankhand()
        let cached=null
        try{
            cached=JSON.parse(sessionStorage.getItem(storagekey)||"null")
        }catch(error){
            // A malformed or unavailable draft does not prevent recording.
        }
        if(HANDID){
            const RECORD=await fetchrecord(HANDID)
            if(!RECORD){
                return
            }
            draft=RECORD
            if(String(cached?.id)==HANDID&&cached.fieldlist){
                draft={...cached,"selfseating":RECORD.selfseating,"review":RECORD.review}
            }
        }else if(cached?.clientkey&&cached.fieldlist&&!cached.id){
            draft={...cached,"selfseating":table.selfseating}
        }
        bindquickhand()
        buildgametype(GAME)
        rendereditor()
        renderview("edit")
        announce(PAGESTATUS,"")
    }catch(error){
        announce(PAGESTATUS,error.message,true)
        document.querySelector("#reloadpage").hidden=false
    }
}

async function save(nexted){
    if(busyed){
        return
    }
    if(!EDITOR.checkValidity()){
        for(const FIELD of EDITOR.querySelectorAll(":invalid")){
            const DETAILS=FIELD.closest("details")
            if(DETAILS){
                DETAILS.open=true
            }
        }
        EDITOR.reportValidity()
        announce(EDITMESSAGE,quicktext("invalid"),true)
        return
    }
    for(const AMOUNT of EDITOR.querySelectorAll(".actionform input[type=text]")){
        if(AMOUNT.value.trim()){
            const STREET=AMOUNT.closest(".street")
            streetindex=Array.from(EDITOR.querySelectorAll(".street")).indexOf(STREET)
            renderstreetselection()
            AMOUNT.closest("details").open=true
            announce(EDITMESSAGE,quicktext("pendingaction"),true)
            AMOUNT.focus()
            return
        }
    }
    draft.fieldlist=readfields(EDITOR)
    if(!meaningful()){
        announce(EDITMESSAGE,quicktext("emptysave"),true)
        return
    }
    const RECORD=structuredClone(draft)
    setbusy(true)
    announce(EDITMESSAGE,quicktext("saving"))
    try{
        await saverecord(RECORD)
    }catch(error){
        setbusy(false)
        announce(EDITMESSAGE,error.message,true)
        return
    }
    setbusy(false)
    saverememberedblinds(RECORD.fieldlist)
    draft=blankhand()
    if(nexted){
        for(const KEY of ["smallblind","bigblind","ante"]){
            draft.fieldlist[KEY]=RECORD.fieldlist[KEY]
        }
    }
    persist()
    updatehandurl("")
    streetindex=0
    renderstreetselection()
    rendereditor()
    announce(EDITMESSAGE,nexted?quicktext("savednext"):"")
    renderview("edit")
}

function exactcards(value,limit){
    const CARDS=value.trim().split(/\s+/)
    const DISPLAY=[]
    if(CARDS.length<=limit){
        for(const CARD of CARDS){
            const MATCH=CARD.match(/^(10|[AKQJT2-9])([shdc♠♥♦♣])$/i)
            if(!MATCH){
                return []
            }
            const SUIT=SUITLIST.find(function(item){
                return item[0]==MATCH[2]||item[2]==MATCH[2].toLowerCase()
            })
            const RANK=MATCH[1].toUpperCase().replace("10","T")
            const LABEL=RANK+SUIT[0]
            if(DISPLAY.includes(LABEL)){
                return []
            }
            DISPLAY.push(LABEL)
        }
    }
    return DISPLAY
}

function mountcardfield(field,title,limit,name,placeholder,oninput){
    field.dataset.cardtitle=title
    field.dataset.cardlimit=String(limit)
    const BUTTONS=document.createElement("div")
    BUTTONS.className="controls"
    const PICKBUTTON=control(quicktext("pick"),function(){
        opencardpicker(field)
    })
    PICKBUTTON.classList.add("pickcards")
    const TEXTBUTTON=control(quicktext("type"),function(){
        const OPENED=LABEL.hidden
        showcardentry(field,OPENED)
        if(OPENED){
            INPUT.focus()
        }
    })
    TEXTBUTTON.classList.add("typecards")
    TEXTBUTTON.setAttribute("aria-label",title+quicktext("typesuffix"))
    BUTTONS.append(PICKBUTTON,TEXTBUTTON)
    const LABEL=document.createElement("label")
    LABEL.className="cardentry"
    LABEL.textContent=title+quicktext("shorthandsuffix")
    const INPUT=document.createElement("input")
    INPUT.type="text"
    if(name){
        INPUT.name=name
    }
    INPUT.maxLength=40
    INPUT.placeholder=placeholder
    INPUT.autocomplete="off"
    INPUT.addEventListener("input",function(){
        rendercardlabel(field)
        if(oninput){
            oninput(INPUT.value)
        }
    })
    LABEL.append(INPUT)
    const SUMMARY=document.createElement("p")
    SUMMARY.className="hint shorthandlabel"
    field.append(BUTTONS,LABEL,SUMMARY)
    showcardentry(field,false)
}

function syncfield(field){
    const INPUT=field.querySelector(".cardentry input")
    showcardentry(field,Boolean(INPUT.value&&!exactcards(INPUT.value,Number(field.dataset.cardlimit)).length))
}

function showcardentry(field,opened){
    field.querySelector(".cardentry").hidden=!opened
    field.querySelector(".typecards").setAttribute("aria-expanded",String(opened))
    rendercardlabel(field)
}

function rendercardlabel(field){
    const INPUT=field.querySelector(".cardentry input")
    const DISPLAY=exactcards(INPUT.value,Number(field.dataset.cardlimit))
    const PICKBUTTON=field.querySelector(".pickcards")
    PICKBUTTON.value=quicktext("pick")
    if(DISPLAY.length){
        PICKBUTTON.value=DISPLAY.join(" ")
    }
    PICKBUTTON.setAttribute("aria-label",quicktext("pickprefix")+field.dataset.cardtitle+(DISPLAY.length?" "+DISPLAY.join(" "):""))
    const SUMMARY=field.querySelector(".shorthandlabel")
    SUMMARY.textContent=""
    if(field.querySelector(".cardentry").hidden&&INPUT.value&&!DISPLAY.length){
        SUMMARY.textContent=quicktext("shorthandprefix")+INPUT.value
    }
}

function opencardpicker(field){
    const MAX=Number(field.dataset.cardlimit)
    const INPUT=field.querySelector(".cardentry input")
    const USED=[]
    for(const OTHER of EDITOR.querySelectorAll(".cardfield")){
        if(OTHER!=field){
            const CARDS=exactcards(OTHER.querySelector(".cardentry input").value,Number(OTHER.dataset.cardlimit))
            USED.push(...CARDS)
        }
    }
    let selected=exactcards(INPUT.value,MAX)
    const MODAL=document.createElement("div")
    MODAL.className="card-modal"
    MODAL.innerHTML='<div class="card-modal-body"><div class="cardmodalhead"><div><h2 class="cardpicktitle"></h2><p class="cardpicktip"></p></div><input type="button" class="control closecards"></div><div class="cardselected"></div><div class="card-picker"></div><div class="cardactions"><input type="button" class="control clearcards"><input type="button" class="control primary applycards"></div></div>'
    MODAL.querySelector(".cardpicktitle").textContent=quicktext("pickprefix")+field.dataset.cardtitle
    MODAL.querySelector(".cardpicktip").textContent=quicktext("tapcard")
    MODAL.querySelector(".closecards").value=quicktext("cancel")
    MODAL.querySelector(".clearcards").value=quicktext("clear")
    MODAL.querySelector(".applycards").value=quicktext("confirm")
    ptlockpagescroll()
    document.body.append(MODAL)
    function refreshpicker(){
        const SLOTS=MODAL.querySelector(".cardselected")
        SLOTS.replaceChildren()
        for(let i=0;i<MAX;i=i+1){
            const SLOT=document.createElement("span")
            SLOT.textContent=selected[i]||"?"
            SLOTS.append(SLOT)
        }
        renderpickergrid(MODAL.querySelector(".card-picker"),selected,MAX,USED,function(next){
            selected=next
            refreshpicker()
        })
    }
    refreshpicker()
    MODAL.querySelector(".closecards").addEventListener("click",function(){
        ptremovescrollcover(MODAL)
    })
    MODAL.querySelector(".clearcards").addEventListener("click",function(){
        selected=[]
        refreshpicker()
    })
    MODAL.querySelector(".applycards").addEventListener("click",function(){
        ptremovescrollcover(MODAL)
        INPUT.value=selected.join(" ")
        INPUT.dispatchEvent(new Event("input",{"bubbles":true}))
        showcardentry(field,false)
    })
}

function renderpickergrid(container,selected,max,used,onchange){
    container.replaceChildren()
    for(let s=0;s<SUITLIST.length;s=s+1){
        const ROW=document.createElement("div")
        ROW.className="card-suit-row"
        for(let r=0;r<RANKLIST.length;r=r+1){
            const CARD=RANKLIST[r]+SUITLIST[s][0]
            let selecteded=false
            for(let i=0;i<selected.length;i=i+1){
                if(selected[i]==CARD){
                    selecteded=true
                }
            }
            let useded=false
            for(let i=0;i<used.length;i=i+1){
                if(used[i]==CARD){
                    useded=true
                }
            }
            const DISABLED=!selecteded&&useded
            const BUTTON=document.createElement("div")
            BUTTON.setAttribute("role","button")
            BUTTON.setAttribute("tabindex","0")
            BUTTON.className="card-btn"+(selecteded?" selected":"")+(DISABLED?" disabled":"")
            BUTTON.dataset.suit=SUITLIST[s][2]
            BUTTON.setAttribute("aria-pressed",String(selecteded))
            BUTTON.setAttribute("aria-label",SUITLIST[s][1]+" "+RANKLIST[r])
            BUTTON.innerHTML='<span class="card-rank">'+RANKLIST[r]+'</span><span class="card-sym">'+SUITLIST[s][0]+'</span>'
            BUTTON.addEventListener("keydown",function(event){
                if(event.key=="Enter"||event.key==" "){
                    event.preventDefault()
                    this.click()
                }
            })
            BUTTON.addEventListener("click",function(){
                if(DISABLED){
                    return
                }
                const NEXT=selected.slice()
                let found=-1
                for(let i=0;i<NEXT.length;i=i+1){
                    if(NEXT[i]==CARD){
                        found=i
                    }
                }
                if(found>=0){
                    NEXT.splice(found,1)
                }else{
                    if(NEXT.length>=max){
                        NEXT.shift()
                    }
                    NEXT.push(CARD)
                }
                onchange(NEXT)
            })
            ROW.append(BUTTON)
        }
        container.append(ROW)
    }
}

function bindquickhand(){
    buildplayercount()
    positionoptions(EDITOR.elements.position)
    mountcardfield(document.querySelector("#herocards"),quicktext("mycards"),2,"cards",quicktext("cardhint"))
    buildstreets()
    buildblindstructure()
    const RESULTFIELD=EDITOR.querySelector("input[name=result]")
    if(RESULTFIELD){
        RESULTFIELD.closest("label").insertAdjacentElement("afterend",buildquickchips(RESULTFIELD,["resultwin","resultlose","resulttie"]))
    }
    EDITOR.addEventListener("input",function(event){
        if(event.target.name){
            draft.fieldlist=readfields(EDITOR)
            if(event.target.name=="position"){
                renderactionseats()
            }
            if(event.target.name=="playercount"){
                refreshpositions()
                syncrivals()
                renderrivals()
                renderactionseats()
            }
            rendercontext()
            if(!persist()){
                announce(EDITMESSAGE,quicktext("draftfail"),true)
            }
        }
    })
    EDITOR.addEventListener("submit",function(event){
        event.preventDefault()
        save(false)
    })
    EDITOR.noValidate=true
    document.querySelector("#savenext").addEventListener("click",function(){
        save(true)
    })
    document.querySelector("#reloadpage").addEventListener("click",function(){
        location.reload()
    })
    for(const BUTTON of document.querySelectorAll("[data-view]")){
        BUTTON.addEventListener("click",function(){
            renderview(BUTTON.dataset.view)
            if(BUTTON.dataset.view=="list"){
                refreshrecords()
            }
        })
    }
    REVIEWFORM.addEventListener("submit",async function(event){
        event.preventDefault()
        if(!busyed&&reviewrecord){
            const MESSAGE=document.querySelector("#reviewmessage")
            setbusy(true)
            announce(MESSAGE,quicktext("saving"))
            try{
                const REVIEW=readfields(REVIEWFORM)
                await request("PUT","edithand/"+encodeURIComponent(reviewrecord.id),{"quickcapturereview":REVIEW})
                reviewrecord.review=REVIEW
                if(draft.id==reviewrecord.id){
                    draft.review=REVIEW
                    persist()
                }
                announce(MESSAGE,quicktext("reviewsaved"))
            }catch(error){
                announce(MESSAGE,error.message,true)
            }finally{
                setbusy(false)
            }
        }
    })
}
initquickhand()
