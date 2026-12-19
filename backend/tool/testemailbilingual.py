# -*- coding: utf-8 -*-
"""
Email 模板驗證：員工邀請信維持中英並列，聯絡信依資料庫語言只產生中文或英文。

## 為什麼這支存在

員工邀請信仍要守住 TASK-070 的「中文內容一字不改（只是後面補英文）」；
聯絡信則要確保 zhtw / en 模板不再混入另一種語言，而且變動內容只出現一次。

所以這裡不用肉眼：把**改動前的備份**與改動後的檔案各自算出模板，
逐行比對中文行是否原封不動存在。

## 怎麼跑

    cd backend
    python tool/testemailbilingual.py

不需要資料庫、不需要密鑰、不需要 django.setup()、**不會寄出任何信**。
信件 builder 的原始碼直接從 staff.py / contact.py 抽出來執行（見 loadfunction），
所以不必匯入整個模組，也不需要資料庫或 Django 設定。

## 這支自己被驗證過（負向測試）

把 staff.py 的中文改一個字（例如「親愛的」改成「親愛地」）再跑，
會紅在「中文行遺失」那一項並列出是哪一行。改回來就綠。

## 比對基準放在 tool/emailreference/，不是 api/*_old_t1.py

2026-08-01：這支原本讀 `api/staff_old_t1.py` 與 `api/contact_old_t1.py` 當「改動前」的基準。
那是**備份檔命名**，會被「清掉所有 _old_t 備份」這種例行整理直接掃走 ——
基準資料一旦消失，這支就不是變紅，而是連跑都跑不起來（或更糟，被當成沒事）。

所以那兩份改放 `tool/emailreference/`，內容一個位元組都沒改，只是換了身分：
它們是**測試基準資料**，不是某次修改前的備份。不要再把基準指回 _old_t 檔。
"""
import ast
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)

CHINESE=re.compile(r"[一-鿿]")
FAIL=[0]


def check(label,condition,extra=""):
    mark="OK "
    if not condition:
        mark="NG "
        FAIL[0]=FAIL[0]+1
    line="  %s%s"%(mark,label)
    if extra!="":
        line=line+"  → "+str(extra)
    print(line)


def loadfunction(path,functionname,scopeextra=None):
    """從指定的 .py 檔抽出信件 builder 的原始碼並執行，回傳該函式。

    刻意**不匯入整個模組**：`api/staff.py` 開頭是 `from .initialize import *`，
    要匯入就得先 django.setup()，而那需要 DJANGO_SECRET_KEY 之類的環境變數。
    這支測試只驗字串，不該為此要求生產環境的密鑰。
    抽函式出來執行只需要補一個 BASERUL。
    """
    source=io.open(path,encoding="utf-8").read()
    # 用 ast 取精確的函式範圍，不要用「下一個行首非空白」去猜 ——
    # 信件模板是 f-string，**裡面的每一行都是從第 0 欄開始**，
    # 那種猜法會在模板第一行就切斷，得到 unterminated f-string。
    tree=ast.parse(source)
    segment=None
    for node in tree.body:
        if isinstance(node,ast.FunctionDef) and node.name==functionname:
            segment=ast.get_source_segment(source,node)
    if segment is None:
        raise RuntimeError("%s 裡找不到頂層的 %s()"%(path,functionname))
    scope={"BASERUL": "https://test.pokertrace.net/"}
    if scopeextra:
        scope.update(scopeextra)
    exec(compile(segment,path,"exec"),scope)
    return scope[functionname]


def chineselineof(text):
    """取出含中文的行，去掉前後空白。用來比對「中文有沒有被動到」。"""
    result=[]
    for line in text.split("\n"):
        stripped=line.strip()
        if stripped and CHINESE.search(stripped):
            result.append(stripped)
    return result


print("=== 一、員工邀請信：逐一比對改動前後（8 種組合）===")
buildnew=loadfunction(os.path.join(BACKEND,"api","staff.py"),"buildverifyemail")
buildold=loadfunction(os.path.join(HERE,"emailreference","staff_before_bilingual.py"),"buildverifyemail")

# 8 種組合 = 4 種角色 x（單場 / 全域）。名字有無另外測。
COMBINATION=[]
for role in ["dealer","floor","assistant","unknownrole"]:
    COMBINATION.append((role,None))
    COMBINATION.append((role,"週五深籌碼"))

for role,sessioninfo in COMBINATION:
    oldsubject,oldbody=buildold("陳主辦","王小明",role,"TOKEN123",sessioninfo=sessioninfo)
    # 2026-11-17 user-approved terminology exception; every other Chinese character stays protected.
    oldsubject=oldsubject.replace("計分員(Dealer)","發牌員(Dealer)")
    oldbody=oldbody.replace("計分員(Dealer)","發牌員(Dealer)")
    newsubject,newbody=buildnew("陳主辦","王小明",role,"TOKEN123",sessioninfo=sessioninfo)
    label="role=%-12s session=%s"%(role,"有" if sessioninfo else "無")

    missing=[]
    for line in chineselineof(oldbody):
        if line not in newbody:
            missing.append(line)
    check(label+"  中文行全部保留",len(missing)==0,missing)

    # 主旨的中文部分也不能被動到：舊主旨整串應該是新主旨的前綴
    check(label+"  主旨中文未被改動",newsubject.startswith(oldsubject),"舊=%s 新=%s"%(oldsubject,newsubject))
    check(label+"  信件內文有補英文",("Please confirm the invitation" in newbody),"")
    check(label+"  主旨有補英文",("invites you to be " in newsubject),newsubject)
    if sessioninfo:
        check(label+"  單場說明有英文版",("applies only to the session" in newbody),"")
        check(label+"  單場說明英文帶了場次名",(sessioninfo in newbody),"")

print("")
print("=== 二、名字取不到時的替代文字（中英各自要對）===")
subject,body=buildnew(None,None,"dealer","T","")
check("中文段用「您」",("親愛的 您，" in body),"")
check("中文段用「主辦人」",("主辦人 邀請您加入" in body),"")
check("英文段不是中文替代字",("Hi 您" not in body and "主辦人 has invited" not in body),"")
check("英文段用 there",("Hi there," in body),"")
check("英文段用 The host",("The host has invited" in body),"")
oldsubject,oldbody=buildold(None,None,"dealer","T","")
check("改動前的英文段會拿到中文替代字（這正是本次修掉的問題）",("Hi there," not in oldbody),"")

print("")
print("=== 三、四種角色標籤 ===")
# 冠詞一起驗：Assistant 是母音開頭要 an，其餘 a
for role,zh,en,article in [("dealer","發牌員(Dealer)","Dealer","a"),("floor","裁判(Floor)","Floor","a"),
                   ("assistant","助理(Assistant)","Assistant","an"),("other","員工","Staff","a")]:
    subject,body=buildnew("A","B",role,"T")
    check("%s 中文標籤 %s"%(role,zh),(zh in body),"")
    check("%s 英文標籤 %s %s"%(role,article,en),("as "+article+" "+en in body),"")
    check("%s 主旨冠詞正確"%role,("to be "+article+" "+en in subject),subject)

print("")
print("=== 四、contact.py 站方通知：依語言只產生單一語系 ===")
contactpath=os.path.join(BACKEND,"api","contact.py")
buildnotify=loadfunction(contactpath,"buildcontactnotifyemail")
zhsubject,zhbody=buildnotify("zhtw","王小明","user@example.com","建議","訊息本文","2026-09-21 12:00:00")
ensubject,enbody=buildnotify("en","Alex","user@example.com","Suggestion","Message body","2026-09-21 12:00:00")
check("中文通知主旨只有中文",("新聯絡訊息" in zhsubject and "New contact message" not in zhsubject),zhsubject)
check("中文通知內文沒有英文固定句",("received a new contact message" not in zhbody and "Please review" not in zhbody),"")
check("英文通知主旨只有英文",("New contact message" in ensubject and "新聯絡訊息" not in ensubject),ensubject)
check("英文通知內文沒有中文",not CHINESE.search(enbody),enbody)
check("通知變動內容只出現一次",zhbody.count("訊息本文")==1 and enbody.count("Message body")==1,"")

print("")
print("=== 五、contact.py 客服回覆：依語言只產生單一語系 ===")
buildreply=loadfunction(contactpath,"buildcontactreplyemail")
message={"name":"王小明","subject":"原主旨","message":"原始訊息"}
zhsubject,zhbody=buildreply("zhtw",message,"","客服回覆")
enmessage={"name":"Alex","subject":"Original subject","message":"Original message"}
ensubject,enbody=buildreply("en",enmessage,"","Support reply")
check("中文回覆使用原主旨",zhsubject=="Re: 原主旨",zhsubject)
check("中文回覆內文沒有英文固定句",("Here is our reply" not in zhbody and "Your original message" not in zhbody),"")
check("英文回覆使用原主旨",ensubject=="Re: Original subject",ensubject)
check("英文回覆內文沒有中文",not CHINESE.search(enbody),enbody)
check("回覆與原始訊息各出現一次",zhbody.count("客服回覆")==1 and zhbody.count("原始訊息")==1,"")

emptymessage={"name":"Alex","subject":"","message":"Original message"}
zhsubject,zhbody=buildreply("zhtw",emptymessage,"","回覆")
ensubject,enbody=buildreply("en",emptymessage,"","Reply")
check("中文空主旨回退中文",zhsubject=="Re: PokerTrace 聯絡我們",zhsubject)
check("英文空主旨回退英文",ensubject=="Re: Contact PokerTrace",ensubject)

print("")
print("=== 六、語言來源與長文不重複 ===")
newsource=io.open(contactpath,encoding="utf-8").read()
QUERYCALL=[]
def fakequery(dbname,sql,param,dbsetting):
    QUERYCALL.append((sql,param))
    result=[]
    if param and (param[0]==8 or param[0]=="english@example.com"):
        result=[{"language":"en"}]
    return result

getlanguage=loadfunction(contactpath,"getcontactemaillanguage",{
    "query": fakequery,
    "SETTING": {"dbname":"test","dbsetting":{}}
})
check("userid 的英文設定回傳英文",getlanguage(8,"ignored@example.com")=="en","")
check("管理員 Email 的英文設定回傳英文",getlanguage(None,"english@example.com",True)=="en","")
check("查無資料時回退中文",getlanguage(None,"missing@example.com")=="zhtw","")
check("管理員查詢有限定 permission",any('"permission">=4' in call[0] for call in QUERYCALL),QUERYCALL)
check("站方通知查管理員資料庫語言",("getcontactemaillanguage(None,CONTACTNOTIFYEMAIL,True)" in newsource),"")
check("客服回覆先用留言者 userid",('getcontactemaillanguage(message.get("userid"),message["email"])' in newsource),"")
# 員工邀請信沒有使用者填的長文，整段複製沒有成本問題，所以那封是中英兩段。
subject,body=buildnew("A","B","dealer","T")
check("邀請信的驗證連結兩段各一次（共 2 次）",body.count("staffverify.html?token=T")==2,body.count("staffverify.html?token=T"))

print("")
if FAIL[0]:
    print("不通過 %d 項"%FAIL[0])
    sys.exit(1)
print("全部通過")
