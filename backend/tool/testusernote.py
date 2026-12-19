"""Real PostgreSQL/API tests using disposable accounts. --keep retains UI fixtures."""
import contextlib
import datetime
import io
import json
import os
from pathlib import Path
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

BACKEND=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BACKEND))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
import django
django.setup()
from rest_framework.test import APIRequestFactory
from api.initialize import SETTING
from api import usernote,user
from function.sql import query,querytransaction
from function.thing import nowtime

FIXTURE=BACKEND/"backup"/"usernote-ui-fixture.json"


def execute(sql,param=None):
    result=query(SETTING["dbname"],sql,param or [],SETTING["dbsetting"],errorredacted=True)
    assert result is not None,"Database operation failed"
    return result


def cleanup(data):
    for sessionid in data.get("sessionidlist",[]):
        execute('DELETE FROM "sessiontimebank" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessiontimerlevel" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessiontimerpayout" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessiontimerconfig" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessionchip" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessiontimerplayer" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessiontimer" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "sessionplayer" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "table" WHERE "sessionid"=%s',[sessionid])
        execute('DELETE FROM "session" WHERE "id"=%s',[sessionid])
    for clubid in data.get("clubidlist",[]):
        execute('DELETE FROM "club" WHERE "id"=%s',[clubid])
    for account in data.get("accountlist",[]):
        execute('DELETE FROM "blockbanuser" WHERE "userid"=%s OR "blockbanuserid"=%s',[account["id"],account["id"]])
        execute('DELETE FROM "token" WHERE "userid"=%s',[account["id"]])
        execute('DELETE FROM "user" WHERE "id"=%s',[account["id"]])


def send(account,method,data,target=None,scheme="Bearer"):
    factory=APIRequestFactory()
    path="/getusernotelist"
    if method=="PUT":
        path="/editusernote/"+str(target)
    request=factory.generic(method,path,json.dumps(data),content_type="application/json",HTTP_AUTHORIZATION=scheme+" "+account["token"])
    if method=="PUT":
        response=usernote.editusernote(request,str(target))
    else:
        response=usernote.getusernotelist(request)
    assert response["Cache-Control"]=="no-store"
    return response


def parallelsaving(pair):
    response=send(pair[0],"PUT",{"color": "#60a5fa","note": "Concurrent test"},pair[1])
    assert response.data["success"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    assert SETTING["dbname"]=="pokertrace_test" and os.environ.get("PT_DB_PASSWORD"),"Test DB credentials required"
    if "--cleanup" in sys.argv:
        if FIXTURE.exists():
            cleanup(json.loads(FIXTURE.read_text(encoding="utf-8")))
            FIXTURE.unlink()
        print("Disposable UI fixtures cleaned")
        return
    assert not FIXTURE.exists(),"Clean prior UI fixtures first"
    data={"accountlist": [],"sessionidlist": [],"clubidlist": []}
    kepted=False
    try:
        for index in range(4):
            token=uuid.uuid4().hex
            identifier=execute('INSERT INTO "user"("uid","email","name","token","permission","playerid","type","createtime","updatetime") VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)',[
                "usernote-test-"+token,token+"@example.invalid","Note Test "+str(index),token,4 if index==2 else 1,"N"+token[:7],"player",nowtime(),nowtime()
            ])
            execute('INSERT INTO "token"("userid","token","createtime") VALUES(%s,%s,%s)',[identifier,token,nowtime()])
            data["accountlist"].append({"id": identifier,"token": token,"name": "Note Test "+str(index)})
        author,target,other,deleted=data["accountlist"]
        assert send(author,"POST",{"targetuseridlist": []}).data["data"]==[]
        assert send(author,"PUT",{"color": "#34D399","note": "Author private"},target["id"]).data["data"]["color"]=="#34d399"
        assert send(other,"POST",{"targetuseridlist": [target["id"]]}).data["data"]==[]
        assert send(target,"POST",{"targetuseridlist": [target["id"]]}).data["data"]==[]
        assert send(other,"PUT",{"color": "#60a5fa","note": "Independent"},target["id"]).data["success"]
        assert send(author,"POST",{"targetuseridlist": [target["id"],target["id"]]}).data["data"][0]["note"]=="Author private"
        for invalid in [True,0,-1,"1",9223372036854775808]:
            assert send(author,"POST",{"targetuseridlist": [invalid]}).status_code==400
        assert send(author,"POST",{"targetuseridlist": [target["id"]]*100}).data["success"]
        assert send(author,"POST",{"targetuseridlist": [target["id"]]*101}).status_code==400
        for payload in [{"color": "red","note": ""},{"color": "#fff","note": ""},{"color": "","note": "x"*1001},{"color": "","note": "\x00"},{"color": "","note": "\ud800"},{"color": "","note": "","userid": other["id"]}]:
            assert send(author,"PUT",payload,target["id"]).status_code==400
        assert send(author,"PUT",{"color": "","note": "😀"*1000},target["id"]).data["success"]
        assert send(author,"PUT",{"color": "","note": ""},author["id"]).status_code==400
        assert not send(author,"POST",{"targetuseridlist": []},scheme="XBearer").data["success"]
        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(parallelsaving,[(author,target["id"])]*4))
        assert execute('SELECT COUNT(*) AS count FROM "usernote" WHERE "userid"=%s AND "targetuserid"=%s',[author["id"],target["id"]])[0]["count"]==1
        assert send(author,"PUT",{"color": "","note": "  \n"},target["id"]).data["success"]
        assert send(author,"PUT",{"color": "","note": ""},target["id"]).data["success"]
        assert send(author,"POST",{"targetuseridlist": [target["id"]]}).data["data"]==[]
        assert send(author,"PUT",{"color": "","note": "Clear on delete"},deleted["id"]).data["success"]
        factory=APIRequestFactory()
        request=factory.delete("/deleteuser/"+str(deleted["id"]),HTTP_AUTHORIZATION="Bearer "+other["token"])
        assert user.deleteuser(request,str(deleted["id"])).data["success"]
        assert execute('SELECT COUNT(*) AS count FROM "usernote" WHERE "targetuserid"=%s',[deleted["id"]])[0]["count"]==0
        assert send(author,"PUT",{"color": "","note": ""},deleted["id"]).status_code==404
        assert not send(deleted,"POST",{"targetuseridlist": []}).data["success"]
        execute('INSERT INTO "blockbanuser"("userid","blockbanuserid","type","time") VALUES(%s,%s,%s,%s)',[other["id"],target["id"],"ban","inf"])
        assert not send(target,"POST",{"targetuseridlist": []}).data["success"]
        execute('DELETE FROM "blockbanuser" WHERE "blockbanuserid"=%s',[target["id"]])
        capture=io.StringIO()
        sentinel="PRIVATE-NOTE-MUST-NOT-LEAK"
        with contextlib.redirect_stdout(capture):
            assert query(SETTING["dbname"],"SELECT %s::integer",[sentinel],SETTING["dbsetting"],errorredacted=True) is None
        assert sentinel not in capture.getvalue()
        capture=io.StringIO()
        with contextlib.redirect_stdout(capture):
            assert query(SETTING["dbname"],"SELECT %s::integer",[sentinel],SETTING["dbsetting"]) is None
        assert sentinel in capture.getvalue(),"Default query diagnostics changed"
        capture=io.StringIO()
        with contextlib.redirect_stdout(capture):
            assert querytransaction(SETTING["dbname"],[["SELECT %s::integer",[sentinel]]],SETTING["dbsetting"],errorredacted=True) is None
        assert sentinel not in capture.getvalue()
        mysqlsetting={"host": "localhost","username": "","password": "","port": 3306,"sqltype": "mysql"}
        for operation in [query,querytransaction]:
            for redacted in [True,False]:
                capture=io.StringIO()
                with patch("function.sql.MySQLdb.connect",side_effect=RuntimeError(sentinel)):
                    with contextlib.redirect_stdout(capture):
                        if operation==query:
                            assert operation("fixture","SELECT 1",[],mysqlsetting,errorredacted=redacted) is None
                        else:
                            assert operation("fixture",[["SELECT 1",[]]],mysqlsetting,errorredacted=redacted) is None
                assert (sentinel in capture.getvalue())!=redacted
        execute('UPDATE "user" SET "deletetime"=NULL WHERE "id"=%s',[deleted["id"]])
        assert send(author,"PUT",{"color": "","note": "Cascade test"},deleted["id"]).data["success"]
        execute('DELETE FROM "user" WHERE "id"=%s',[deleted["id"]])
        assert execute('SELECT COUNT(*) AS count FROM "usernote" WHERE "targetuserid"=%s',[deleted["id"]])[0]["count"]==0
        print("PASS: real DB author/admin/subject isolation, validation, Unicode, concurrent save, idempotent clear, soft/hard deletion, banned token, PostgreSQL/MySQL redacted/default diagnostics")
        if "--keep" in sys.argv:
            start=(datetime.datetime.now()+datetime.timedelta(days=1)).strftime("%Y-%m-%d 18:00:00")
            for owner in [author,target]:
                clubid=execute('INSERT INTO "club"("userid","name","address","ps","createtime","updatetime") VALUES(%s,%s,%s,%s,%s,%s)',[owner["id"],"Note Test Club","Test address","",nowtime(),nowtime()])
                data["clubidlist"].append(clubid)
                sessionid=execute('INSERT INTO "session"("userid","clubid","name","token","owned","linkuser","openregistration","private","gametype","starttime","endtime","createtime","updatetime") VALUES(%s,%s,%s,%s,true,true,true,false,%s,%s,%s,%s,%s)',[owner["id"],clubid,"Private note verification",uuid.uuid4().hex[:15],"tournament",start,start,nowtime(),nowtime()])
                data["sessionidlist"].append(sessionid)
                tableid=execute('INSERT INTO "table"("sessionid","no","name","token","createtime","updatetime") VALUES(%s,1,%s,%s,%s,%s)',[sessionid,"Note Test Table",uuid.uuid4().hex[:15],nowtime(),nowtime()])
                if owner==author:
                    data["tableid"]=tableid
                for index,account in enumerate([author,target,other]):
                    if account["id"]!=owner["id"]:
                        execute('INSERT INTO "sessionplayer"("sessionid","userid","status","registertime","confirmtime","tableid","seatno","serialno","startchip") VALUES(%s,%s,%s,%s,%s,%s,%s,%s,20000)',[sessionid,account["id"],"confirmed",nowtime(),nowtime(),tableid,index+1,index+1])
            assert send(author,"PUT",{"color": "#34d399","note": "長文字完整保存。"*50},target["id"]).data["success"]
            FIXTURE.write_text(json.dumps(data),encoding="utf-8")
            kepted=True
            print("Disposable UI fixtures retained for browser verification; tokens were not printed")
    finally:
        if not kepted:
            cleanup(data)


if __name__=="__main__":
    main()
