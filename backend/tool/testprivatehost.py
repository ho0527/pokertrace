"""執行實際端點函式，隔離資料庫與框架；可指定改前檔案確認負向測試。"""
import ast
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"backend/api/session.py"
if len(sys.argv)>1:
    SOURCE=Path(sys.argv.pop(1))
STATE={}


def response(data,statuscode=None):
    return data


def auth(request):
    if STATE["authenticated"]:
        return STATE["user"],None
    return None,{"success": False,"data": "ERROR_token_error"}


def validate(data,rule,error):
    return {"data": data,"error": None}


def query(database,sql,param,setting):
    if "MAX(CAST" in sql:
        return [{"serial": 1}]
    if 'FROM "session"' in sql and '"createtime">=' not in sql:
        return [dict(STATE["row"])]
    return []


def insert(database,table,data,setting):
    STATE["write"].append(dict(data))
    return 50


def update(database,table,data,where,setting):
    STATE["write"].append(dict(data))
    STATE["row"].update(data)


def nothing(*argument):
    return None


def settingaccess(sessionid,user):
    return dict(STATE["row"]),STATE["allowed"]


def staffaccess(sessionid,userid):
    return {"isown": userid==STATE["row"]["userid"],"isstaff": STATE["staffed"],"accessrole": ""}


def registration(row,userid):
    return None


def displaydefault(userid):
    return dict.fromkeys(["brandname","brandcolor","brandlogo","displayfields","columnorder"],"")


def nowtime():
    return "2026-11-26 12:00:00"


TREE=ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
FUNCTIONLIST=[]
for node in ast.walk(TREE):
    if isinstance(node,ast.FunctionDef) and node.name in ["_bool","_int","newsession","editsession","editsessionsettings","canviewsessiondetail","copysession"]:
        node.decorator_list=[]
        FUNCTIONLIST.append(node)
ENVIRONMENT={
    "json": json,"Response": response,"validate": validate,"query": query,
    "queryinsert": insert,"queryupdate": update,"nowtime": nowtime,
    "commonauthuser": auth,"_gettokenuser": auth,"_cansessionsetting": settingaccess,
    "getsessionstaffaccess": staffaccess,"getmyregistrationfinance": registration,
    "ensuresessionsettingcolumns": nothing,"userdisplaydefault": displaydefault,
    "notifyfollowernewsession": nothing,"_sessionchips": nothing,"_sessiontimerautostart": nothing,
    "_syncsessiontimername": nothing,
    "SETTING": {"dbname": "isolated","dbsetting": {}},
    "status": SimpleNamespace(HTTP_200_OK=200,HTTP_404_NOT_FOUND=404),
    "errorresponse": response
}
exec(compile(ast.Module(body=FUNCTIONLIST,type_ignores=[]),str(SOURCE),"exec"),ENVIRONMENT)


class PrivateHostTest(unittest.TestCase):
    def setUp(self):
        STATE.clear()
        STATE.update({"authenticated": True,"allowed": True,"staffed": False,"user": {"id": 1,"permission": 0},"write": []})
        STATE["row"]={"id": 2,"userid": 1,"private": True,"owned": True,"linkuser": False,"token": "TO2026000001"}
        self.payload={"name": "private fixture","gametype": "tournament","clubid": "24","starttime": "2026-08-29 20:00:00+00:00","endtime": "2026-08-30 01:30:00+00:00","owned": True,"linkuser": False,"private": True,"openregistration": True}
        for key in ["buyin","chip","rebuycount","rebuybuyin","winprice","totalbuyin","reentrycount","addoncount"]:
            self.payload[key]=0
        for key in ["winthing","description","place","gametypeid","limittypeid","stacktypeid","eventtypeid"]:
            self.payload[key]="1"

    def call(self,name,payload):
        request=SimpleNamespace(body=json.dumps(payload))
        if name=="newsession":
            return ENVIRONMENT[name](request)
        return ENVIRONMENT[name](request,2)

    def test_save_combination(self):
        for name in ["newsession","editsession","editsessionsettings"]:
            for linked in [False,True]:
                for privateed in [False,True]:
                    with self.subTest(endpoint=name,linked=linked,privateed=privateed):
                        payload=dict(self.payload,linkuser=linked,private=privateed)
                        self.call(name,payload)
                        self.assertEqual(STATE["write"][-1]["private"],privateed)
                        self.assertEqual(STATE["write"][-1]["linkuser"],linked)
                        if not linked and name!="editsession":
                            self.assertFalse(STATE["write"][-1]["openregistration"])

    def test_disable_link_preserves_private(self):
        self.call("editsessionsettings",{"linkuser": False})
        self.assertTrue(STATE["row"]["private"])
        self.assertFalse(STATE["row"]["openregistration"])

    def test_personal_record_stays_public(self):
        for name in ["newsession","editsession","editsessionsettings"]:
            with self.subTest(endpoint=name):
                self.call(name,dict(self.payload,owned=False))
                self.assertFalse(STATE["write"][-1]["private"])
                self.assertFalse(STATE["write"][-1]["linkuser"])

    def test_copy_retains_private(self):
        STATE["row"].update(self.payload)
        self.call("copysession",{})
        self.assertTrue(STATE["write"][0]["private"])
        self.assertFalse(STATE["write"][0]["linkuser"])

    def test_authentication_rejects_write(self):
        STATE["authenticated"]=False
        for name in ["newsession","editsession","editsessionsettings","copysession"]:
            self.call(name,self.payload)
        self.assertEqual(STATE["write"],[])

    def test_unrelated_user_rejects_write(self):
        STATE["user"]["id"]=99
        STATE["allowed"]=False
        for name in ["editsession","editsessionsettings","copysession"]:
            self.call(name,self.payload)
        self.assertEqual(STATE["write"],[])

    def test_private_detail_access(self):
        for linked in [False,True]:
            STATE["row"]["linkuser"]=linked
            for userid,permission,expected in [(1,0,True),(99,0,False),(99,4,True)]:
                with self.subTest(linked=linked,userid=userid,permission=permission):
                    self.assertEqual(ENVIRONMENT["canviewsessiondetail"](STATE["row"],{"id": userid,"permission": permission}),expected)
            STATE["staffed"]=True
            self.assertTrue(ENVIRONMENT["canviewsessiondetail"](STATE["row"],{"id": 99,"permission": 0}))
            STATE["staffed"]=False


if __name__=="__main__":
    unittest.main()
