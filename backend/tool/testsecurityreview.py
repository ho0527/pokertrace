"""驗證 2026-09-21 原始碼審查的四項發現。

一般模式檢查目前原始碼；--selftest 另外確認修正前的 _old_t 備份會被抓到，
避免檢查器只會對正常結果報綠燈。
"""

import argparse
import ast
import pathlib
import sys


try:
	sys.stdout.reconfigure(encoding="utf-8",errors="replace")
	sys.stderr.reconfigure(encoding="utf-8",errors="replace")
except Exception:
	pass


ROOT=pathlib.Path(__file__).resolve().parents[2]
USERPATH=ROOT/"backend"/"api"/"user.py"
WEBSOCKETPATH=ROOT/"backend"/"api"/"timerwebsocket.py"
DATABASEPATH=ROOT/"backend"/"dbinitialize.py"
BACKUPPATH=ROOT/"backend"/"backup"/"backup_db.py"
RESTOREPATH=ROOT/"backend"/"backup"/"restore_db.py"


def functiontext(path,name,classname=""):
	source=path.read_text(encoding="utf-8")
	tree=ast.parse(source)
	nodelist=tree.body
	if classname:
		for node in tree.body:
			if isinstance(node,ast.ClassDef) and node.name==classname:
				nodelist=node.body
	for node in nodelist:
		if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name==name:
			return ast.get_source_segment(source,node) or ""
	raise ValueError(str(path)+" 找不到 "+(classname+"." if classname else "")+name)


def checkidentity(userpath,databasepath):
	issuelist=[]
	signintext=functiontext(userpath,"signin")
	databasetext=databasepath.read_text(encoding="utf-8")
	if 'WHERE "email"=%s' in signintext or 'UPDATE "user" SET "uid"=%s' in signintext:
		issuelist.append("登入仍會以可編輯 email 查找或合併帳號")
	if "email varchar(100) NOT NULL UNIQUE" in databasetext:
		issuelist.append("user.email 仍有 UNIQUE，可被預先搶佔而阻擋首次登入")
	if 'ALTER TABLE public."user" DROP CONSTRAINT IF EXISTS user_email_key;' not in databasetext:
		issuelist.append("沒有移除現有資料庫的 user_email_key")
	return issuelist


def checkwebsocket(path):
	issuelist=[]
	source=path.read_text(encoding="utf-8")
	receivetext=functiontext(path,"receive","HandWebsocket")
	timertext=functiontext(path,"timer_update","TimerWebsocket")
	handtext=functiontext(path,"hand_update","HandWebsocket")
	if "self.writeallowed" in source:
		issuelist.append("HandWebsocket 仍快取連線時的寫入權限")
	if "await self._checkwriteallowed(token)" not in receivetext:
		issuelist.append("hand.timer.local 寫入前沒有重查權限")
	if "await self._checkreadallowed(self.token)" not in timertext:
		issuelist.append("timer.update 送出前沒有重查讀取權限")
	if "await self._checkreadallowed(self.token)" not in handtext:
		issuelist.append("hand.update 送出前沒有重查讀取權限")
	return issuelist


def checkmigration(path):
	issuelist=[]
	source=path.read_text(encoding="utf-8")
	for field in ["chipsets","toolfavorites"]:
		if "RAISE WARNING '"+field+" migrate" in source:
			issuelist.append(field+" 遷移仍會吞掉單列錯誤後繼續刪欄")
		if "RAISE EXCEPTION '"+field+" migrate failed" not in source:
			issuelist.append(field+" 遷移失敗時沒有中止 transaction")
	return issuelist


def checkbackup(backuppath,restorepath):
	issuelist=[]
	backuptext=backuppath.read_text(encoding="utf-8")
	restoretext=restorepath.read_text(encoding="utf-8")
	if 'DB_NAME=env("PT_DB_NAME", defaultdbname())' not in backuptext:
		issuelist.append("備份腳本沒有以本機 initialize.py 作為預設資料庫來源")
	if 'SOURCE_DB=env("PT_DB_NAME", defaultdbname())' not in restoretext:
		issuelist.append("還原腳本沒有以本機 initialize.py 作為預設資料庫來源")
	return issuelist


def currentissuelist():
	issuelist=[]
	issuelist.extend(checkidentity(USERPATH,DATABASEPATH))
	issuelist.extend(checkwebsocket(WEBSOCKETPATH))
	issuelist.extend(checkmigration(DATABASEPATH))
	issuelist.extend(checkbackup(BACKUPPATH,RESTOREPATH))
	return issuelist


def selftest():
	olduser=ROOT/"backend"/"api"/"user_old_t1.py"
	oldwebsocket=ROOT/"backend"/"api"/"timerwebsocket_old_t1.py"
	olddatabase=ROOT/"backend"/"dbinitialize_old_t2.py"
	assert len(currentissuelist())==0
	assert 0<len(checkidentity(olduser,olddatabase))
	assert 0<len(checkwebsocket(oldwebsocket))
	assert 0<len(checkmigration(olddatabase))
	print("selftest 通過：修正前備份會被抓到，目前原始碼通過。")


def main():
	parser=argparse.ArgumentParser()
	parser.add_argument("--selftest",action="store_true")
	argument=parser.parse_args()
	if argument.selftest:
		selftest()
	else:
		issuelist=currentissuelist()
		if issuelist:
			for issue in issuelist:
				print("FAIL: "+issue)
			sys.exit(1)
		print("通過：身分索引、WebSocket 重驗、遷移保全與備份預設值均符合預期。")


if __name__=="__main__":
	main()
