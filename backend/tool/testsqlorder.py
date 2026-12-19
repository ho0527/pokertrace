# -*- coding: utf-8 -*-
"""
`ORDER BY` 白名單邏輯的測試。**唯讀，不連資料庫、不需要密鑰。**

`getapilog` 與 `_fastsessionlist` 現在支援 `?order=&direction=`。
欄位名不能用 `%s`（`ORDER BY %s` 是「依這個字串常數排序」，等於沒排序），
所以只能直接插進 SQL，也就是**必須來自寫死的清單**。

這支把那兩段判斷邏輯**從原始碼抽出來執行**（不另寫一份實作），
證明不論 request 傳什麼，組出來的 `ordersql` 都只可能是清單裡的東西。

    cd backend
    python tool/testsqlorder.py

`npm run verify:sql` 的 `checksqlorder.py` 查的是「來源是不是寫死清單」（靜態），
這一支查的是「餵各種輸入進去會得到什麼」（動態）。兩個角度都要有 ——
只有靜態檢查的話，白名單寫錯（例如漏了 NULLS LAST 造成兩個方向行為不一致）不會被發現。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)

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


def extractorder(path,marker):
    """從原始碼抽出「orderof={...} 到 ordersql=... 那一段」並包成可呼叫的函式。

    抽的是**真的那段程式碼**，不是我重寫一份 —— 重寫一份就只是在測我自己的第二份。
    """
    source=io.open(os.path.join(BACKEND,path),encoding="utf-8").read()
    at=source.index(marker)
    start=source.index("orderof={",at)
    end=source.index("\n\n",source.index("ordersql=orderof[orderkey]",start))
    block=source[start:end]
    # 把區塊的縮排去掉，包進一個函式
    line=[]
    for row in block.split("\n"):
        line.append(row[1:] if row.startswith("\t") else row)
    body="def build(getvalue):\n"
    for row in line:
        body=body+"\t"+row+"\n"
    body=body+"\treturn ordersql\n"
    # 區塊裡用 request.GET.get(...)，改成呼叫傳進來的 getvalue
    body=body.replace("request.GET.get","getvalue")
    scope={}
    try:
        exec(compile(body,path,"exec"),scope)
    except Exception as error:
        # 白名單裡如果混進了非字面值（例如某個函式呼叫），抽出來執行就會炸。
        # 直接印原始 traceback 的話看不出是「白名單被動過」還是「這支工具壞了」。
        print("")
        print("**無法從 %s 抽出排序邏輯：%s**"%(path,error))
        print("最可能的原因是 orderof 裡混進了非字面值 —— 那正是不該發生的事。")
        print("靜態檢查 `python tools/audit/checksqlorder.py` 會指出是哪一個。")
        sys.exit(1)
    return scope["build"]


def fakeget(order,direction):
    def getvalue(name):
        if name=="order":
            return order
        if name=="direction":
            return direction
        return None
    return getvalue


print("=== getapilog（backend/api/user.py）===")
buildlog=extractorder("api/user.py","def getapilog(request):")
DEFAULTLOG=buildlog(fakeget(None,None))
check("沒帶參數 → 預設排序",DEFAULTLOG=='"apilog"."id" DESC',DEFAULTLOG)
for key in ["createtime","username","path","statuscode"]:
    got=buildlog(fakeget(key,"asc"))
    check("order=%s 有生效"%key,key in got or got!=DEFAULTLOG,got)
    check("order=%s 帶穩定次要排序鍵"%key,got.endswith('"apilog"."id" DESC'),got[-30:])
    check("order=%s 有 NULLS LAST"%key,"NULLS LAST" in got,"")
check("direction=desc 有生效",buildlog(fakeget("path","desc")).find(" DESC NULLS LAST")>0,buildlog(fakeget("path","desc")))
check("direction 亂填 → 退回 ASC"," ASC NULLS LAST" in buildlog(fakeget("path","; DROP TABLE x")),buildlog(fakeget("path","; DROP TABLE x")))

print("")
print("=== 注入嘗試（每一個都必須退回預設，且輸出裡不能有攻擊字串）===")
ATTACK=[
 '"; DROP TABLE "apilog"; --',
 "' OR 1=1--",
 "createtime; DELETE FROM apilog",
 "(SELECT pg_sleep(10))",
 "1",
 "",
 None,
 "CREATETIME",
 " createtime ",
]
for attack in ATTACK:
    got=buildlog(fakeget(attack,"asc"))
    safe=(got==DEFAULTLOG)
    shown=repr(attack)
    check("order=%-34s → 退回預設"%shown[:34],safe,got if not safe else "")
    if attack:
        check("   輸出不含攻擊字串",str(attack).strip() not in got or safe,"")

print("")
print("=== getsessionlist（backend/api/session.py 的 _fastsessionlist）===")
buildsession=extractorder("api/session.py","def _fastsessionlist(request,tokenuserrow):")
DEFAULTSESSION=buildsession(fakeget(None,None))
check("沒帶參數 → 預設排序",DEFAULTSESSION=='"starttime" DESC, "id" DESC',DEFAULTSESSION)
for key in ["starttime","name","profit"]:
    got=buildsession(fakeget(key,"asc"))
    check("order=%s 有生效"%key,got!=DEFAULTSESSION,got)
    check("order=%s 帶穩定次要排序鍵"%key,got.endswith('"id" DESC'),got[-16:])
for key in ["buyin","place","statprofit ; --","totalbuyin"]:
    got=buildsession(fakeget(key,"asc"))
    check("order=%-18s → 不在白名單，退回預設"%key,got==DEFAULTSESSION,got if got!=DEFAULTSESSION else "")

print("")
print("=== 白名單本身：值必須全是字面欄位名 ===")
for path,marker in [("api/user.py","def getapilog(request):"),("api/session.py","def _fastsessionlist(request,tokenuserrow):")]:
    source=io.open(os.path.join(BACKEND,path),encoding="utf-8").read()
    at=source.index(marker)
    start=source.index("orderof={",at)
    block=source[start:source.index("}",start)+1]
    # 每一組都必須是 "鍵": "字面字串"。值的第一個字元是不是雙引號就是判準。
    # （先前這裡寫成 r":\s*(?!\")[^,\n}]+"，raw string 裡的 \" 是「反斜線加引號」
    #   不是「引號」，所以那個否定前瞻根本沒有擋到東西，兩個檔案都被誤報。）
    bad=[]
    for pair in re.finditer(r'"[^"]+"\s*:\s*(.)',block):
        if pair.group(1)!="\"":
            bad.append(block[pair.start():pair.start()+40])
    check("%s 的 orderof 值全是字面字串"%path,len(bad)==0,bad[:3])

print("")
if FAIL[0]:
    print("不通過 %d 項"%FAIL[0])
    sys.exit(1)
print("全部通過")
