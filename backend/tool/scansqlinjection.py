# -*- coding: utf-8 -*-
"""
一次性掃描（唯讀）：找「把值直接拼進 SQL 字串」的候選。

專案的正確寫法是 query(dbname, sql_with_%s, [參數], setting) —— 值走參數化。
但有些地方用了 f-string 組 SQL（例如動態產生 IN 的 %s 佔位符），那本身沒問題，
問題在於**f-string 裡插了什麼**：插佔位符是安全的，插使用者傳來的值就不是。

用 ast 而不是 regex：要判斷 f-string 內每一段插值的來源，regex 做不到。

分類：
  safe-placeholder  插的是自己組出來的 %s 佔位符（","*n 這種）
  safe-const        插的是模組層常數或字面值
  review            插的是變數 / 函式回傳值 —— 要人工看那個值哪裡來
"""

import ast
import io
import os
import sys

HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.stdout.reconfigure(encoding="utf-8")

SQLWORD=["SELECT ","INSERT ","UPDATE ","DELETE ","ALTER ","CREATE ","WITH ","FROM ","WHERE "]


def looksql(text):
    upper=text.upper()
    for word in SQLWORD:
        if word in upper:
            return True
    return False


def describe(node,source):
    try:
        segment=ast.get_source_segment(source,node) or ""
    except Exception:
        segment=""
    return " ".join(segment.split())[:60]


def classify(node,source,constname):
    """回傳 (分類, 說明)"""
    if isinstance(node,ast.Constant):
        return ("safe-const","字面值")
    if isinstance(node,ast.Name):
        if node.id in constname:
            return ("safe-const","模組層常數 "+node.id)
        if "placeholder" in node.id.lower():
            return ("safe-placeholder","佔位符變數 "+node.id)
        return ("review","變數 "+node.id)
    if isinstance(node,ast.Call):
        segment=describe(node,source)
        if ".join(" in segment and "%s" in segment:
            return ("safe-placeholder","現組的 %s 佔位符")
        return ("review","呼叫 "+segment)
    if isinstance(node,ast.BinOp):
        left=classify(node.left,source,constname)
        right=classify(node.right,source,constname)
        if left[0]=="review" or right[0]=="review":
            return ("review",describe(node,source))
        return ("safe-placeholder",describe(node,source))
    if isinstance(node,ast.Attribute):
        return ("review","屬性 "+describe(node,source))
    if isinstance(node,ast.Subscript):
        return ("review","索引 "+describe(node,source))
    return ("review",describe(node,source))


def scanfile(path):
    source=io.open(path,encoding="utf-8").read()
    try:
        tree=ast.parse(source)
    except SyntaxError as error:
        return [],str(error)
    constname=set()
    for node in tree.body:
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name) and target.id.isupper():
                    constname.add(target.id)
    result=[]
    for node in ast.walk(tree):
        if not isinstance(node,ast.JoinedStr):
            continue
        text="".join([x.value for x in node.values if isinstance(x,ast.Constant) and isinstance(x.value,str)])
        if not looksql(text):
            continue
        for part in node.values:
            if not isinstance(part,ast.FormattedValue):
                continue
            kind,note=classify(part.value,source,constname)
            result.append({"line": node.lineno,"kind": kind,"note": note})
    return result,""


def main():
    targets=[]
    for folder in ["api","function","pokertrace"]:
        base=os.path.join(BACKEND,folder)
        if not os.path.isdir(base):
            continue
        for name in sorted(os.listdir(base)):
            if name.endswith(".py") and "_old_t" not in name and " copy" not in name:
                targets.append(os.path.join(folder,name))
    for name in sorted(os.listdir(BACKEND)):
        if name.endswith(".py") and "_old_t" not in name and " copy" not in name:
            targets.append(name)

    total={}
    rows=[]
    for relative in targets:
        found,error=scanfile(os.path.join(BACKEND,relative))
        if error:
            continue
        for item in found:
            total[item["kind"]]=total.get(item["kind"],0)+1
        if found:
            rows.append({"file": relative,"found": found})

    count=sum(total.values())
    print("# SQL 字串插值掃描")
    print()
    print("掃描 backend/api、function、pokertrace 與 backend/*.py，排除備份與暫存檔。")
    print("只看**看起來是 SQL 的 f-string**，逐一分類其中每一段插值。")
    print()
    print("| 分類 | 說明 | 筆數 |")
    print("| --- | --- | ---: |")
    print("| safe-placeholder | 插的是自己組的 %%s 佔位符 | %s |"%total.get("safe-placeholder",0))
    print("| safe-const | 插的是模組層常數或字面值 | %s |"%total.get("safe-const",0))
    print("| **review** | **插的是變數／呼叫結果，要人工確認來源** | **%s** |"%total.get("review",0))
    print("| 合計 | | %s |"%count)
    print()
    review=[]
    for row in rows:
        for item in row["found"]:
            if item["kind"]=="review":
                review.append((row["file"],item))
    if review:
        print("## review 的逐筆內容")
        print()
        for file,item in review:
            print("- `%s:%s`  %s"%(file,item["line"],item["note"]))
    else:
        print("沒有需要人工確認的插值。")
    return 0


if __name__=="__main__":
    sys.exit(main())
