# -*- coding: utf-8 -*-
"""
TASK-055：盤點後端 Python 裡的中文字串。

用 ast 而不是 regex：註解與 docstring 佔了後端中文的絕大多數，regex 分不出
「註解」與「會回給使用者的字串」。ast 只看得到真正的字串常值，**註解天生就不會
出現在結果裡**——這正是我們要的，註解不需要翻譯。

docstring 會被 ast 當成字串常值，所以另外判斷並歸類為 docstring 排除。

分類（依字串所在的呼叫或位置判斷）：

  log      印到主控台 / log 檔的：printcolorhaveline、print、printcolor
  message  會回給使用者的：Response / dict 裡的 title、message、name 等
  error    錯誤碼字串（errorresponse 的參數）——這類通常是 ASCII 代碼，有中文才要注意
  sql      SQL 字串裡的中文（多半是預設值或註解，要個別看）
  other    以上都不是，要人工判斷

用法：
    cd backend
    python tool\\scanpythontext.py > ..\\ai\\artifacts\\分析與國際化擴充\\inventory-後端中文.md
"""

import ast
import io
import os
import sys

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)

LOGFUNCTION=["printcolorhaveline","printcolor","print"]
MESSAGEFUNCTION=["asyncsendmail","send_mail","notifyevent","notifyeventbatch"]
ERRORFUNCTION=["errorresponse"]
MESSAGEKEY=["title","message","name","text","note","reason","detail"]


def hascjk(text):
    for char in text:
        if "一"<=char<="鿿":
            return True
    return False


def collectfile(path):
    source=io.open(path,encoding="utf-8").read()
    try:
        tree=ast.parse(source)
    except SyntaxError as error:
        return [],str(error)

    # docstring 的節點位置先收集起來，後面用來排除
    docstringline=set()
    for node in ast.walk(tree):
        if isinstance(node,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            body=getattr(node,"body",[])
            if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
                docstringline.add(body[0].value.lineno)

    # 每個字串常值的分類：先把「呼叫的參數」與「dict 的值」標記起來
    kindmap={}
    for node in ast.walk(tree):
        if isinstance(node,ast.Call):
            name=""
            if isinstance(node.func,ast.Name):
                name=node.func.id
            if isinstance(node.func,ast.Attribute):
                name=node.func.attr
            kind=""
            if name in LOGFUNCTION:
                kind="log"
            if name in ERRORFUNCTION:
                kind="error"
            if name in MESSAGEFUNCTION:
                kind="message"
            if kind:
                for argument in list(node.args)+[k.value for k in node.keywords]:
                    for sub in ast.walk(argument):
                        if isinstance(sub,ast.Constant) and isinstance(sub.value,str):
                            kindmap[id(sub)]=kind
        if isinstance(node,ast.Dict):
            for index in range(len(node.keys)):
                key=node.keys[index]
                if isinstance(key,ast.Constant) and isinstance(key.value,str) and key.value in MESSAGEKEY:
                    value=node.values[index]
                    for sub in ast.walk(value):
                        if isinstance(sub,ast.Constant) and isinstance(sub.value,str):
                            kindmap.setdefault(id(sub),"message")

    result=[]
    for node in ast.walk(tree):
        if not isinstance(node,ast.Constant):
            continue
        if not isinstance(node.value,str):
            continue
        if not hascjk(node.value):
            continue
        if node.lineno in docstringline:
            continue
        kind=kindmap.get(id(node),"")
        if not kind:
            # 正規表示式裡的中文是**比對用的樣式**不是文案，翻掉會直接讓解析失效，
            # 必須跟 UI 文案分開看。
            if chr(92)+"d" in node.value or "(?:" in node.value or chr(92)+"s*" in node.value:
                kind="pattern"
        if not kind:
            lowered=node.value.upper()
            if "SELECT " in lowered or "INSERT " in lowered or "UPDATE " in lowered or "CREATE TABLE" in lowered:
                kind="sql"
            else:
                kind="other"
        result.append({
            "line": node.lineno,
            "kind": kind,
            "text": " ".join(node.value.split())[:70]
        })
    result.sort(key=lambda x:x["line"])
    return result,""


def main():
    targets=[]
    for folder in ["api","function","pokertrace"]:
        base=os.path.join(BACKEND,folder)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if not name.endswith(".py"):
                continue
            if "_old_t" in name or " copy" in name:
                continue
            targets.append(os.path.join(folder,name))
    for name in sorted(os.listdir(BACKEND)):
        if name.endswith(".py") and "_old_t" not in name and " copy" not in name:
            targets.append(name)

    total={}
    rows=[]
    for relative in targets:
        found,error=collectfile(os.path.join(BACKEND,relative))
        if error:
            rows.append({"file": relative,"found": [],"error": error})
            continue
        for item in found:
            total[item["kind"]]=total.get(item["kind"],0)+1
        rows.append({"file": relative,"found": found,"error": ""})

    count=sum([len(r["found"]) for r in rows])
    print("# 後端中文字串盤點（TASK-055）")
    print()
    print("由 `backend/tool/scanpythontext.py` 產生（Python `ast`，非 regex）。掃描 `backend/api`、`backend/function`、`backend/pokertrace` 與 `backend/*.py`，排除 `_old_t` 備份與 `* copy` 暫存檔。")
    print()
    print("**註解不在結果裡**：`ast` 看不到註解，這是刻意的——註解不需要翻譯。docstring 會被當成字串常值，已另外判斷並排除。")
    print()
    print("## 總量")
    print()
    print("| 分類 | 說明 | 筆數 |")
    print("| --- | --- | ---: |")
    print("| message | 會回給使用者的文案（Response / dict 的 title、message 等） | %s |"%total.get("message",0))
    print("| log | 只印到主控台 / log 檔，使用者看不到 | %s |"%total.get("log",0))
    print("| error | errorresponse 的參數（通常是 ASCII 代碼，有中文才要注意） | %s |"%total.get("error",0))
    print("| sql | SQL 字串裡的中文（多半是預設值） | %s |"%total.get("sql",0))
    print("| pattern | 正規表示式的比對樣式，**不可翻譯**（翻掉會讓解析失效） | %s |"%total.get("pattern",0))
    print("| other | 以上都不是，要人工判斷 | %s |"%total.get("other",0))
    print("| **合計** | | **%s** |"%count)
    print()
    print("## 逐檔")
    print()
    print("| 檔案 | message | log | error | sql | pattern | other | 小計 |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in rows:
        if not row["found"]:
            continue
        per={}
        for item in row["found"]:
            per[item["kind"]]=per.get(item["kind"],0)+1
        print("| %s | %s | %s | %s | %s | %s | %s | %s |"%(
            row["file"],per.get("message",0),per.get("log",0),per.get("error",0),per.get("sql",0),per.get("pattern",0),per.get("other",0),len(row["found"])))
    print()
    print("## message 分類的逐筆內容（真的會被使用者看到的，不抽樣）")
    print()
    for row in rows:
        items=[x for x in row["found"] if x["kind"]=="message"]
        if not items:
            continue
        print("### %s（%s 筆）"%(row["file"],len(items)))
        print()
        for item in items:
            print("- L%s  %s"%(item["line"],item["text"]))
        print()
    print("## other 分類的逐筆內容（要人工判斷的）")
    print()
    for row in rows:
        items=[x for x in row["found"] if x["kind"]=="other"]
        if not items:
            continue
        print("### %s（%s 筆）"%(row["file"],len(items)))
        print()
        for item in items:
            print("- L%s  %s"%(item["line"],item["text"]))
        print()
    return 0


if __name__=="__main__":
    sys.exit(main())
