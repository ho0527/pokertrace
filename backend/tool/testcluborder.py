"""協會排序整合測試：只在 pokertrace_test 建立隔離帳號，完成後回收。

從專案根目錄執行：cmd /d /c "cd backend && call localenv.cmd && python tool/testcluborder.py"
加 --http 另測試已更新的 8161 服務；不輸出或保存登入 token。
"""
import json
import os
import sys
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request,urlopen

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
HTTPED="--http" in sys.argv
HTTPPORT=os.environ.get("PT_CLUB_ORDER_TEST_PORT","8161")
if HTTPPORT not in ["8161","8162"]:
    raise SystemExit("只允許測試服務埠 8161 或 8162")
if HTTPED:
    sys.argv.remove("--http")
import django
django.setup()
from django.test import RequestFactory
from api import club as clubapi
from api.initialize import SETTING
from function.sql import query,queryinsert,querytransaction
from function.thing import nowtime

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]
FACTORY=RequestFactory()
if DBNAME!="pokertrace_test" or not DBSETTING.get("password"):
    raise SystemExit("只允許已載入設定的 pokertrace_test")


def request(view,token,body=None,method="put"):
    header={}
    if token:
        header["HTTP_AUTHORIZATION"]="Bearer "+token
    if method=="get":
        incoming=FACTORY.get("/getclublist",**header)
    else:
        incoming=getattr(FACTORY,method)("/",data=json.dumps(body),content_type="application/json",**header)
    return view(incoming)


def failedtransaction(dbname,sqllist,setting):
    return querytransaction(dbname,sqllist+[["SELECT 1/0",[]]],setting)


class ClubOrderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.USERIDLIST=[]
        cls.TOKENLIST=[]
        for index in range(2):
            marker=uuid.uuid4().hex
            token=uuid.uuid4().hex
            userid=queryinsert(DBNAME,"user",{
                "uid": "clubordertest"+marker,
                "email": marker+"@example.invalid",
                "name": "Club order integration test",
                "token": token,
                "type": "player",
                "permission": 1+index*3,
                "createtime": nowtime(),
                "updatetime": nowtime()
            },DBSETTING)
            if not userid:
                raise RuntimeError("無法建立隔離測試帳號")
            cls.USERIDLIST.append(userid)
            cls.TOKENLIST.append(token)
            queryinsert(DBNAME,"token",{"userid": userid,"token": token,"createtime": nowtime()},DBSETTING)

    @classmethod
    def tearDownClass(cls):
        result=querytransaction(DBNAME,[
            ["""DELETE FROM "blockbanuser" WHERE "blockbanuserid"=ANY(%s)""",[cls.USERIDLIST]],
            ["""DELETE FROM "club" WHERE "userid"=ANY(%s)""",[cls.USERIDLIST]],
            ["""DELETE FROM "token" WHERE "userid"=ANY(%s)""",[cls.USERIDLIST]],
            ["""DELETE FROM "apilog" WHERE "userid"=ANY(%s)""",[cls.USERIDLIST]],
            ["""DELETE FROM "user" WHERE "id"=ANY(%s)""",[cls.USERIDLIST]]
        ],DBSETTING)
        if result is None:
            raise RuntimeError("隔離測試資料回收失敗")

    def setUp(self):
        query(DBNAME,"""DELETE FROM "club" WHERE "userid"=ANY(%s)""",[self.USERIDLIST],DBSETTING)
        self.clubidlist=[]
        for index in range(12):
            clubid=queryinsert(DBNAME,"club",{
                "userid": self.USERIDLIST[0],"name": "Club "+str(index+1),"address": "Test venue","ps": "",
                "createtime": nowtime(),"updatetime": nowtime()
            },DBSETTING)
            self.assertIsNotNone(clubid)
            self.clubidlist.append(clubid)
        self.foreignid=queryinsert(DBNAME,"club",{
            "userid": self.USERIDLIST[1],"name": "Other owner","address": "Test venue","ps": ""
        },DBSETTING)

    def readidlist(self):
        response=request(clubapi.getclublist,self.TOKENLIST[0],method="get")
        self.assertTrue(response.data["success"])
        return [item["id"] for item in response.data["data"]]

    def reorder(self,clubidlist,previousidlist=None):
        if previousidlist is None:
            previousidlist=self.clubidlist
        return request(clubapi.editcluborder,self.TOKENLIST[0],{"clubidlist": clubidlist,"previousidlist": previousidlist})

    def test_persist_and_append_and_delete(self):
        self.assertEqual(self.readidlist(),self.clubidlist)
        target=list(reversed(self.clubidlist))
        response=self.reorder(target)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.readidlist(),target)
        created=request(clubapi.newclub,self.TOKENLIST[0],{"name": "Appended","address": "Test venue"},"post")
        self.assertTrue(created.data["success"])
        current=self.readidlist()
        self.assertEqual(current[:-1],target)
        removed=clubapi.deleteclub(FACTORY.delete("/",HTTP_AUTHORIZATION="Bearer "+self.TOKENLIST[0]),current[-1])
        self.assertTrue(removed.data["success"])
        self.assertEqual(self.readidlist(),target)
        response=self.reorder(self.clubidlist,self.clubidlist)
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.readidlist(),target)

    def test_invalid_payload_never_writes(self):
        badlist=[None,{},[],[True],[-1],[0],[1.5],["1"],[9223372036854775808],self.clubidlist+[self.clubidlist[0]]]
        for value in badlist:
            with self.subTest(value=type(value).__name__):
                response=self.reorder(value)
                self.assertEqual(response.data["success"],False)
                self.assertEqual(self.readidlist(),self.clubidlist)
        for body in [None,[],{},"text",{"clubidlist": self.clubidlist}]:
            response=request(clubapi.editcluborder,self.TOKENLIST[0],body)
            self.assertFalse(response.data["success"])
        incoming=FACTORY.put("/",data="{",content_type="application/json",HTTP_AUTHORIZATION="Bearer "+self.TOKENLIST[0])
        self.assertFalse(clubapi.editcluborder(incoming).data["success"])

    def test_foreign_missing_and_deleted_id_never_writes(self):
        for target in [self.clubidlist[:-1],self.clubidlist+[self.foreignid],self.clubidlist[:-1]+[9223372036854775807]]:
            response=self.reorder(target,target)
            self.assertEqual(response.status_code,409)
            self.assertEqual(self.readidlist(),self.clubidlist)
        query(DBNAME,"""UPDATE "club" SET "deletetime"=%s WHERE "id"=%s""",[nowtime(),self.clubidlist[-1]],DBSETTING)
        self.assertEqual(self.reorder(self.clubidlist).status_code,409)
        self.assertEqual(self.readidlist(),self.clubidlist[:-1])

    def test_authentication_banned_and_deleted_account(self):
        for token in [None,"invalid"]:
            response=request(clubapi.editcluborder,token,{"clubidlist": self.clubidlist,"previousidlist": self.clubidlist})
            self.assertFalse(response.data["success"])
        queryinsert(DBNAME,"blockbanuser",{"userid": self.USERIDLIST[1],"blockbanuserid": self.USERIDLIST[0],"type": "ban","time": "inf"},DBSETTING)
        try:
            self.assertEqual(self.reorder(self.clubidlist).data["data"],"ERROR_user_banned")
        finally:
            query(DBNAME,"""DELETE FROM "blockbanuser" WHERE "blockbanuserid"=%s""",[self.USERIDLIST[0]],DBSETTING)
        query(DBNAME,"""UPDATE "user" SET "deletetime"=%s WHERE "id"=%s""",[nowtime(),self.USERIDLIST[0]],DBSETTING)
        try:
            self.assertEqual(self.reorder(self.clubidlist).data["data"],"ERROR_user_not_found")
            with patch.object(clubapi,"gettokenuser",return_value=({"id": self.USERIDLIST[0]},None)):
                self.assertEqual(self.reorder(self.clubidlist).data["data"],"ERROR_no_permission")
                response=request(clubapi.newclub,self.TOKENLIST[0],{"name": "No orphan","address": "Test"},"post")
                self.assertFalse(response.data["success"])
        finally:
            query(DBNAME,"""UPDATE "user" SET "deletetime"=NULL WHERE "id"=%s""",[self.USERIDLIST[0]],DBSETTING)
        self.assertEqual(self.readidlist(),self.clubidlist)

    def test_database_failure_rolls_back_complete_order(self):
        with patch.object(clubapi,"querytransaction",side_effect=failedtransaction):
            response=self.reorder(list(reversed(self.clubidlist)))
        self.assertEqual(response.data["data"],"ERROR_database_error")
        self.assertEqual(self.readidlist(),self.clubidlist)

    def test_admin_cannot_reorder_others_but_can_delete_inactive_owner_club(self):
        response=request(clubapi.editcluborder,self.TOKENLIST[1],{"clubidlist": self.clubidlist,"previousidlist": self.clubidlist})
        self.assertEqual(response.status_code,409)
        query(DBNAME,"""UPDATE "user" SET "deletetime"=%s WHERE "id"=%s""",[nowtime(),self.USERIDLIST[0]],DBSETTING)
        try:
            incoming=FACTORY.delete("/",HTTP_AUTHORIZATION="Bearer "+self.TOKENLIST[1])
            self.assertTrue(clubapi.deleteclub(incoming,self.clubidlist[0]).data["success"])
        finally:
            query(DBNAME,"""UPDATE "user" SET "deletetime"=NULL WHERE "id"=%s""",[self.USERIDLIST[0]],DBSETTING)
        self.assertEqual(self.readidlist(),self.clubidlist[1:])

    def test_two_simultaneous_reorders(self):
        barrier=threading.Barrier(2)
        def run(target):
            barrier.wait(timeout=10)
            return self.reorder(target).status_code
        targetlist=[list(reversed(self.clubidlist)),self.clubidlist[1:]+self.clubidlist[:1]]
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultlist=list(executor.map(run,targetlist))
        self.assertEqual(sorted(resultlist),[200,409])
        self.assertIn(self.readidlist(),targetlist)

    def test_reorder_concurrent_with_new_club(self):
        barrier=threading.Barrier(2)
        target=list(reversed(self.clubidlist))
        def reorder():
            barrier.wait(timeout=10)
            return self.reorder(target).status_code
        def create():
            barrier.wait(timeout=10)
            return request(clubapi.newclub,self.TOKENLIST[0],{"name": "Concurrent","address": "Test"},"post").status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            reorderfuture=executor.submit(reorder)
            createfuture=executor.submit(create)
            reordered=reorderfuture.result(timeout=20)
            self.assertEqual(createfuture.result(timeout=20),200)
        current=self.readidlist()
        self.assertEqual(len(current),13)
        self.assertIn(reordered,[200,409])
        expected=self.clubidlist
        if reordered==200:
            expected=target
        self.assertEqual(current[:-1],expected)

    def test_reorder_concurrent_with_delete(self):
        barrier=threading.Barrier(2)
        target=list(reversed(self.clubidlist))
        def reorder():
            barrier.wait(timeout=10)
            return self.reorder(target).status_code
        def remove():
            barrier.wait(timeout=10)
            incoming=FACTORY.delete("/",HTTP_AUTHORIZATION="Bearer "+self.TOKENLIST[0])
            return clubapi.deleteclub(incoming,self.clubidlist[0]).status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            reorderfuture=executor.submit(reorder)
            deletefuture=executor.submit(remove)
            reordered=reorderfuture.result(timeout=20)
            self.assertEqual(deletefuture.result(timeout=20),200)
        expected=self.clubidlist[1:]
        if reordered==200:
            expected=target[:-1]
        self.assertIn(reordered,[200,409])
        self.assertEqual(self.readidlist(),expected)

    @unittest.skipUnless(HTTPED,"加 --http 驗證正在執行的測試服務")
    def test_live_http_service(self):
        target=list(reversed(self.clubidlist))
        header={"Authorization": "Bearer "+self.TOKENLIST[0],"Content-Type": "application/json","X-Forwarded-Proto": "https"}
        incoming=Request("http://127.0.0.1:"+HTTPPORT+"/editcluborder",data=json.dumps({"clubidlist": target,"previousidlist": self.clubidlist}).encode(),headers=header,method="PUT")
        try:
            with urlopen(incoming,timeout=15) as response:
                result=json.load(response)
        except HTTPError as error:
            self.fail("測試服務排序回應 "+str(error.code))
        self.assertTrue(result["success"])
        incoming=Request("http://127.0.0.1:"+HTTPPORT+"/getclublist",headers=header)
        with urlopen(incoming,timeout=15) as response:
            result=json.load(response)
        self.assertEqual([item["id"] for item in result["data"]],target)


if __name__=="__main__":
    unittest.main(verbosity=2)
