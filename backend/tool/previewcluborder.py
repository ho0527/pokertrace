"""只綁 loopback 的臨時 UI 驗證站：真實前端與獨立測試後端，隔離測試帳號。

call localenv.cmd && python tool/previewcluborder.py
預設代理實際測試服務 8161；PT_CLUB_ORDER_BACKEND_PORT=8162 才啟動獨立後端。
停止後回收自行建立的帳號、token 與協會；登入資料只在記憶體，不寫檔／不輸出。
"""
import json
import mimetypes
import os
import subprocess
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen

sys.stdout.reconfigure(encoding="utf-8")
BACKEND=Path(__file__).resolve().parents[1]
ROOT=BACKEND.parent
sys.path.insert(0,str(BACKEND))
from api.initialize import SETTING
from function.sql import query,queryinsert,querytransaction
from function.thing import nowtime

DBNAME=SETTING["dbname"]
DBSETTING=SETTING["dbsetting"]
BACKENDPORT=os.environ.get("PT_CLUB_ORDER_BACKEND_PORT","8161")
if BACKENDPORT not in ["8161","8162"]:
    raise SystemExit("只允許測試服務埠 8161 或 8162")
if DBNAME!="pokertrace_test" or not DBSETTING.get("password"):
    raise SystemExit("只允許已載入設定的 pokertrace_test")
TOKEN=uuid.uuid4().hex
MARKER=uuid.uuid4().hex


def cleanupfixture(userid):
    result=querytransaction(DBNAME,[
        ["""DELETE FROM "club" WHERE "userid"=%s""",[userid]],
        ["""DELETE FROM "token" WHERE "userid"=%s""",[userid]],
        ["""DELETE FROM "apilog" WHERE "userid"=%s""",[userid]],
        ["""DELETE FROM "user" WHERE "id"=%s""",[userid]]
    ],DBSETTING)
    return result is not None


def createfixture():
    userid=queryinsert(DBNAME,"user",{
        "uid": "cluborderpreview"+MARKER,"email": MARKER+"@example.invalid","name": "協會排序測試",
        "token": TOKEN,"type": "player","permission": 1,"createtime": nowtime(),"updatetime": nowtime()
    },DBSETTING)
    if not userid:
        raise RuntimeError("隔離帳號建立失敗")
    try:
        tokenid=queryinsert(DBNAME,"token",{"userid": userid,"token": TOKEN,"createtime": nowtime()},DBSETTING)
        if not tokenid:
            raise RuntimeError("隔離登入建立失敗")
        for index in range(12):
            clubid=queryinsert(DBNAME,"club",{
                "userid": userid,"name": "示範協會 "+str(index+1),"address": "測試用地址 "+str(index+1),"ps": "隔離驗證資料",
                "createtime": nowtime(),"updatetime": nowtime()
            },DBSETTING)
            if not clubid:
                raise RuntimeError("隔離協會建立失敗")
    except BaseException:
        cleanupfixture(userid)
        raise
    return userid


USERID=createfixture()


class PreviewHandler(BaseHTTPRequestHandler):
    BOOTSTRAPPED=False
    FAILNEXT=False
    DELAYDELETE=False

    def log_message(self,format,*args):
        pass

    def respond(self,body,contenttype="text/html; charset=utf-8",status=200):
        if isinstance(body,str):
            body=body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",contenttype)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path=self.path.split("?",1)[0]
        if path=="/" and not PreviewHandler.BOOTSTRAPPED:
            PreviewHandler.BOOTSTRAPPED=True
            setting=json.dumps({"pokertrace-signin": "1","pokertrace-token": TOKEN,"pokertrace-permission": "1","pokertrace-language": "zhtw"})
            self.respond("<!DOCTYPE html><meta charset='utf-8'><script>const SETTING="+setting+"; for(const KEY in SETTING){localStorage.setItem(KEY,SETTING[KEY])} location.replace('/frontend/clublist.html')</script>")
        elif path=="/mobile":
            self.respond("<!DOCTYPE html><html lang='zh-Hant'><meta charset='utf-8'><title>390px 手機版驗證</title><link rel='stylesheet' href='/preview.css'><iframe title='390px 協會管理' width='390' height='844' src='/frontend/clublist.html'></iframe></html>")
        elif path=="/preview.css":
            self.respond("body { margin: 0; padding: 16px; background: #09090b; display: flex; justify-content: center; } iframe { border: 0; }","text/css")
        elif path=="/control":
            self.respond("<!DOCTYPE html><html lang='zh-Hant'><meta charset='utf-8'><title>隔離測試控制</title><h1>只操作隔離測試資料</h1><form method='post' action='/fail-next'><input type='submit' value='讓下一次儲存失敗'></form><form method='post' action='/conflict'><input type='submit' value='模擬另一分頁重排'></form><form method='post' action='/delay-delete'><input type='submit' value='延遲下一次刪除'></form><form method='post' action='/empty'><input type='submit' value='清空隔離協會'></form></html>")
        elif path.startswith("/backendapi/"):
            self.proxy()
        elif path.startswith("/frontend/") or path.startswith("/material/"):
            target=(ROOT/path.lstrip("/")).resolve()
            publicroot=(ROOT/"frontend").resolve()
            if path.startswith("/material/"):
                publicroot=(ROOT/"material").resolve()
            if target.is_relative_to(publicroot) and target.is_file() and "_old_t" not in target.name:
                self.respond(target.read_bytes(),mimetypes.guess_type(target.name)[0] or "application/octet-stream")
            else:
                self.respond("Not found",status=404)
        else:
            self.respond("Not found",status=404)

    def do_POST(self):
        if self.path=="/shutdown":
            self.respond("隔離驗證站正在關閉。")
            threading.Thread(target=self.server.shutdown,daemon=True).start()
        elif self.path=="/fail-next":
            PreviewHandler.FAILNEXT=True
            self.respond("下一次排序保存會回測試錯誤。")
        elif self.path=="/conflict":
            query(DBNAME,"""UPDATE "club" SET "sortorder"=-"id" WHERE "userid"=%s""",[USERID],DBSETTING)
            self.respond("已模擬另一分頁更新順序。")
        elif self.path=="/delay-delete":
            PreviewHandler.DELAYDELETE=True
            self.respond("下一次刪除會延遲三秒，用於驗證異動鎖。")
        elif self.path=="/empty":
            query(DBNAME,"""DELETE FROM "club" WHERE "userid"=%s""",[USERID],DBSETTING)
            self.respond("隔離帳號協會已清空。")
        elif self.path.startswith("/backendapi/"):
            self.proxy()
        else:
            self.respond("Not found",status=404)

    def do_PUT(self):
        self.proxy()

    def do_DELETE(self):
        self.proxy()

    def proxy(self):
        if not self.path.startswith("/backendapi/"):
            self.respond("Not found",status=404)
            return
        if self.path=="/backendapi/editcluborder" and PreviewHandler.FAILNEXT:
            PreviewHandler.FAILNEXT=False
            self.respond(json.dumps({"success": False,"data": "ERROR_database_error"}),"application/json",500)
            return
        if self.command=="DELETE" and self.path.startswith("/backendapi/deleteclub/") and PreviewHandler.DELAYDELETE:
            PreviewHandler.DELAYDELETE=False
            threading.Event().wait(3)
        body=None
        if self.headers.get("Content-Length"):
            body=self.rfile.read(int(self.headers["Content-Length"]))
        header={"Content-Type": self.headers.get("Content-Type","application/json"),"X-Forwarded-Proto": "https"}
        if self.headers.get("Authorization"):
            header["Authorization"]=self.headers["Authorization"]
        incoming=Request("http://127.0.0.1:"+BACKENDPORT+"/"+self.path[len("/backendapi/"):],data=body,headers=header,method=self.command)
        try:
            with urlopen(incoming,timeout=15) as response:
                self.respond(response.read(),response.headers.get("Content-Type","application/json"),response.status)
        except HTTPError as error:
            self.respond(error.read(),error.headers.get("Content-Type","application/json"),error.code)
        except OSError:
            self.respond(json.dumps({"success": False,"data": "ERROR_request_timeout"}),"application/json",502)


environment=dict(os.environ)
environment["DJANGO_ALLOWED_HOSTS"]="127.0.0.1,localhost"
environment["PYTHONUTF8"]="1"
logfile=None
worker=None
server=None
try:
    if BACKENDPORT=="8162":
        logfile=open(BACKEND/"log"/"club-order-preview.log","w",encoding="utf-8")
        worker=subprocess.Popen([sys.executable,"-m","uvicorn","pokertrace.asgi:application","--host","127.0.0.1","--port","8162"],cwd=BACKEND,env=environment,stdout=logfile,stderr=subprocess.STDOUT)
    server=ThreadingHTTPServer(("127.0.0.1",9161),PreviewHandler)
    print("隔離驗證入口：http://127.0.0.1:9161/，後端 "+BACKENDPORT,flush=True)
    server.serve_forever()
except KeyboardInterrupt:
    pass
finally:
    try:
        if server:
            server.server_close()
    finally:
        try:
            if worker:
                worker.terminate()
                try:
                    worker.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait(timeout=15)
        finally:
            try:
                if logfile:
                    logfile.close()
            finally:
                print("隔離資料回收："+str(cleanupfixture(USERID)),flush=True)
