"""場地牌桌管理與發牌員控制的 API。

牌桌管理（tablemanage.html）給主辦者、助理、裁判；發牌員控制（dealercontrol.html）給員工自己。
權限規則是固定的（rolehelper.py）：主辦者 > 助理 > 裁判 > 發牌員。

發牌員看不到其他發牌員的姓名、排桌與紀錄，所以給發牌員的端點**連欄位都不回**，
不是回了再由前端藏起來。
"""
import json
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from function.sql import query,querytransaction,queryupdate,writeauditlog
from function.thing import nowtime
from function.function import errorresponse
from .initialize import SETTING
from .authhelper import gettokenuser as commonauthuser
from .hand import boolval,intval
from .notification import ensurenotificationtable,notifyeventbatch
from .punchhelper import clubrangelist,coordinateof,staffclublist
from .rolehelper import assistantlist,contactof,higherrole,ownerrole,rolelevel,rolerefused,sessionrole
from .seatlock import seatlockread
from .staffwork import bodyof,openshiftof,opensegmentof,opentablestaffof
from .table import broadcasttablesession,tablecurrentplayers

SQLNOW="%s::timestamptz"
DEALINGLIMITMIN=10
DEALINGLIMITMAX=240
PUNCHRADIUSMIN=100
PUNCHRADIUSMAX=500
SEATLIMITMIN=2
SEATLIMITMAX=10
CLUBTABLEBATCHMAX=100
CLUBTABLENOMAX=9999


def clubof(clubid):
	row=query(SETTING["dbname"],"""SELECT*FROM "club" WHERE "id"=%s AND "deletetime" IS NULL""",[intval(clubid,0)],SETTING["dbsetting"])
	if row:
		return row[0]
	return None


def clubaccess(request,clubid,needrole):
	"""協會端點共用前置。回傳 (userrow, clubrow, role, errorresponse)。"""
	userrow,autherror=commonauthuser(request)
	if autherror:
		return (None,None,"",autherror)
	clubrow=clubof(clubid)
	if not clubrow:
		return (None,None,"",errorresponse("ERROR_club_not_found"))
	role=ownerrole(clubrow["userid"],userrow)
	if rolelevel(role)<rolelevel(needrole):
		return (userrow,clubrow,role,rolerefused(needrole,role,clubrow["userid"]))
	return (userrow,clubrow,role,None)


def clubtableaccess(request,clubtableid):
	"""協會牌桌的增改刪共用前置：助理以上。回傳 (userrow, clubtablerow, errorresponse)。"""
	userrow,autherror=commonauthuser(request)
	if autherror:
		return (None,None,autherror)
	row=query(SETTING["dbname"],"""
		SELECT ct.*,c."userid" AS ownerid FROM "clubtable" ct JOIN "club" c ON c."id"=ct."clubid" AND c."deletetime" IS NULL
		WHERE ct."id"=%s AND ct."deletetime" IS NULL
	""",[intval(clubtableid,0)],SETTING["dbsetting"])
	if not row:
		return (None,None,errorresponse("ERROR_club_table_not_found"))
	row=row[0]
	role=ownerrole(row["ownerid"],userrow)
	if rolelevel(role)<rolelevel("assistant"):
		return (None,None,rolerefused("assistant",role,row["ownerid"]))
	return (userrow,row,None)


def tablefloor(request,tableid):
	"""場次牌桌的操作共用前置：裁判以上。回傳 (userrow, tablerow, sessionrow, errorresponse)。"""
	userrow,autherror=commonauthuser(request)
	if autherror:
		return (None,None,None,autherror)
	tablerow=query(SETTING["dbname"],"""SELECT*FROM "table" WHERE "id"=%s AND "deletetime" IS NULL""",[intval(tableid,0)],SETTING["dbsetting"])
	if not tablerow:
		return (None,None,None,errorresponse("ERROR_table_not_found"))
	tablerow=tablerow[0]
	sessionrow=query(SETTING["dbname"],"""SELECT*FROM "session" WHERE "id"=%s AND "deletetime" IS NULL""",[tablerow["sessionid"]],SETTING["dbsetting"])
	if not sessionrow:
		return (None,None,None,errorresponse("ERROR_session_not_found"))
	sessionrow=sessionrow[0]
	role=sessionrole(sessionrow,userrow)
	if rolelevel(role)<rolelevel("floor"):
		return (None,None,None,rolerefused("floor",role,sessionrow["userid"],sessionrow["id"]))
	return (userrow,tablerow,sessionrow,None)


def activesessionlist(clubrow):
	"""現場要顯示的場次：24 小時內開始、結束未滿 6 小時，或還有牌桌／發牌員沒收掉。"""
	return query(SETTING["dbname"],"""
		SELECT s.* FROM "session" s
		WHERE s."clubid"=%s AND s."userid"=%s AND s."owned"=true AND s."deletetime" IS NULL
		  AND (
			(s."starttime"<="""+SQLNOW+"""+INTERVAL '24 hours' AND """+SQLNOW+"""-INTERVAL '6 hours'<=s."endtime")
			OR EXISTS(SELECT 1 FROM "tablestaff" ts WHERE ts."sessionid"=s."id" AND ts."endtime" IS NULL AND ts."deletetime" IS NULL)
			OR EXISTS(SELECT 1 FROM "table" t WHERE t."sessionid"=s."id" AND t."clubtableid" IS NOT NULL AND t."closedtime" IS NULL AND t."deletetime" IS NULL)
		  )
		ORDER BY s."starttime" ASC,s."id" ASC
	""",[clubrow["id"],clubrow["userid"],nowtime(),nowtime()],SETTING["dbsetting"]) or []


def shiftsegmentmap(staffuseridlist,ownerid=None):
	"""每個人本班的時間段：在桌上 / 待命 / 休息。回傳 {staffuserid: {"starttime","minute","clubid","segmentlist"}}。

	工時段（staffworklog）是「在工作」，段與段之間的空檔是休息；工作段裡與上桌紀錄
	（tablestaff）重疊的部分是在桌上，其餘是待命。ownerid 有給時，只回在這位主辦者那裡上的班。
	"""
	segmentmap={}
	if not staffuseridlist:
		return segmentmap
	now=nowtime()
	shiftlist=query(SETTING["dbname"],"""
		SELECT sh."id",sh."staffuserid",sh."clubid",sh."starttime",c."name" AS clubname,c."userid" AS ownerid,
			EXTRACT(EPOCH FROM ("""+SQLNOW+"""-sh."starttime")) AS startago
		FROM "staffworkshift" sh LEFT JOIN "club" c ON c."id"=sh."clubid"
		WHERE sh."staffuserid"=ANY(%s) AND sh."endtime" IS NULL AND sh."deletetime" IS NULL
	""",[now,staffuseridlist],SETTING["dbsetting"]) or []
	worklist=query(SETTING["dbname"],"""
		SELECT w."staffuserid",
			EXTRACT(EPOCH FROM ("""+SQLNOW+"""-w."starttime")) AS startago,
			EXTRACT(EPOCH FROM ("""+SQLNOW+"""-w."endtime")) AS endago
		FROM "staffworklog" w JOIN "staffworkshift" sh ON sh."id"=w."shiftid" AND sh."endtime" IS NULL AND sh."deletetime" IS NULL
		WHERE w."staffuserid"=ANY(%s) AND w."deletetime" IS NULL
		ORDER BY w."starttime" ASC,w."id" ASC
	""",[now,now,staffuseridlist],SETTING["dbsetting"]) or []
	tablelist=query(SETTING["dbname"],"""
		SELECT ts."staffuserid",ts."tableid",t."no",s."name" AS sessionname,
			EXTRACT(EPOCH FROM ("""+SQLNOW+"""-ts."starttime")) AS startago,
			EXTRACT(EPOCH FROM ("""+SQLNOW+"""-ts."endtime")) AS endago
		FROM "tablestaff" ts
		JOIN "staffworkshift" sh ON sh."staffuserid"=ts."staffuserid" AND sh."endtime" IS NULL AND sh."deletetime" IS NULL AND sh."starttime"<=ts."starttime"
		LEFT JOIN "table" t ON t."id"=ts."tableid"
		LEFT JOIN "session" s ON s."id"=ts."sessionid"
		WHERE ts."staffuserid"=ANY(%s) AND (ts."deletetime" IS NULL OR ts."endtime" IS NOT NULL)
		ORDER BY ts."starttime" ASC,ts."id" ASC
	""",[now,now,staffuseridlist],SETTING["dbsetting"]) or []
	for shift in shiftlist:
		if ownerid is not None and shift["ownerid"] is not None and shift["ownerid"]!=ownerid:
			continue
		rawlist=[]
		previousend=None
		for work in worklist:
			if work["staffuserid"]!=shift["staffuserid"]:
				continue
			workstart=float(work["startago"])
			workend=0.0
			if work["endago"] is not None:
				workend=float(work["endago"])
			if previousend is not None and workstart<previousend:
				rawlist.append(["rest",previousend,workstart,None])
			cursor=workstart
			for item in tablelist:
				if item["staffuserid"]!=shift["staffuserid"]:
					continue
				itemend=0.0
				if item["endago"] is not None:
					itemend=float(item["endago"])
				start=min(cursor,float(item["startago"]))
				end=max(workend,itemend)
				if end<start or (item["endago"] is None and work["endago"] is None):
					if start<cursor:
						rawlist.append(["idle",cursor,start,None])
					rawlist.append(["table",start,end,item])
					cursor=end
			if workend<cursor:
				rawlist.append(["idle",cursor,workend,None])
			previousend=workend
			if work["endago"] is not None:
				previousend=float(work["endago"])
		# 最後一段一定要是「現在的狀態」，即使剛剛才切換、長度是 0
		lastkind="rest"
		lastitem=None
		for work in worklist:
			if work["staffuserid"]==shift["staffuserid"] and work["endago"] is None:
				lastkind="idle"
		if lastkind=="idle":
			for item in tablelist:
				if item["staffuserid"]==shift["staffuserid"] and item["endago"] is None:
					lastkind="table"
					lastitem=item
		if lastkind=="rest":
			if previousend is None:
				previousend=float(shift["startago"])
			rawlist.append(["rest",previousend,0.0,None])
		elif not rawlist or rawlist[len(rawlist)-1][0]!=lastkind or rawlist[len(rawlist)-1][2]!=0.0:
			rawlist.append([lastkind,0.0,0.0,lastitem])
		# 換桌、上下桌的幾秒空檔不是真的待命或休息，併掉；同桌同類的相鄰段也併成一段
		segmentlist=[]
		for i in range(len(rawlist)):
			raw=rawlist[i]
			tableid=None
			if raw[3]:
				tableid=raw[3]["tableid"]
			lasted=i==len(rawlist)-1
			previous=None
			if segmentlist:
				previous=segmentlist[len(segmentlist)-1]
			if previous and previous["kind"]==raw[0] and previous["tableid"]==tableid:
				previous["endago"]=raw[2]
			elif lasted or 30<=raw[1]-raw[2]:
				segmentlist.append({
					"kind": raw[0],
					"tableid": tableid,
					"tableno": raw[3]["no"] if raw[3] else None,
					"sessionname": (raw[3]["sessionname"] or "") if raw[3] else "",
					"startago": raw[1],
					"endago": raw[2]
				})
		# minute 是實際經過的分鐘；startago / endago 是時鐘上差幾分，前端用「現在幾點幾分」往回推才會剛好是開始的時間
		second=int(now[17:19])
		for item in segmentlist:
			item["minute"]=max(0,int(item["startago"]//60)-max(0,int(item["endago"]//60)))
			item["startago"]=max(0,int(-((second-item["startago"])//60)))
			item["endago"]=max(0,int(-((second-item["endago"])//60)))
		segmentmap[shift["staffuserid"]]={
			"starttime": shift["starttime"],
			"minute": max(0,int(shift["startago"]//60)),
			"clubid": shift["clubid"],
			"clubname": shift["clubname"] or "",
			"segmentlist": segmentlist
		}
	return segmentmap


def reentryremain(sessionrow,playerrow):
	return max(0,intval(sessionrow.get("reentrycount"),0)-intval(playerrow.get("reentrycount"),0))


def outplayerlist(sessionrow):
	"""已淘汰（現金局或不綁帳號的場次是已離桌）的玩家，最近的排最前面。"""
	itemlist=[]
	if sessionrow.get("linkuser"):
		rowlist=query(SETTING["dbname"],"""
			SELECT sp."id" AS sessionplayerid,sp."reentrycount",u."name",tp."eliminatedtime" AS outtime,tp."place",tp."outseatno",t."no" AS outtableno
			FROM "sessiontimerplayer" tp
			JOIN "sessionplayer" sp ON sp."id"=tp."sessionplayerid" AND sp."status"='confirmed' AND sp."deletetime" IS NULL
			JOIN "user" u ON u."id"=sp."userid"
			LEFT JOIN "table" t ON t."id"=tp."outtableid"
			WHERE tp."sessionid"=%s AND tp."status"='eliminated' AND tp."deletetime" IS NULL
			ORDER BY tp."eliminatedtime" DESC NULLS LAST,tp."id" DESC
		""",[sessionrow["id"]],SETTING["dbsetting"]) or []
		for row in rowlist:
			itemlist.append({
				"sessionplayerid": row["sessionplayerid"],
				"name": row["name"],
				"outtime": row["outtime"],
				"place": row["place"],
				"tableno": row["outtableno"],
				"seatno": row["outseatno"],
				"reentryremain": reentryremain(sessionrow,row)
			})
		return itemlist
	# 不綁帳號：座位是流水帳，重播一次找出離座的人。還坐在同場次任何一桌的名字不列入。
	# seating."time" 走資料庫時鐘，換算成本地時間才能跟畫面上其他時刻放在一起。
	rowlist=query(SETTING["dbname"],"""
		SELECT se."tableid",se."seatno",se."name",se."type",se."chip",t."no" AS tableno,
			"""+SQLNOW+"""-(NOW()-se."time") AS outtime /* clockmix-ok 兩邊都是資料庫時鐘，只取經過時間 */
		FROM "seating" se JOIN "table" t ON t."id"=se."tableid" AND t."deletetime" IS NULL
		WHERE t."sessionid"=%s AND se."deletetime" IS NULL
		ORDER BY se."time" ASC,se."id" ASC
	""",[nowtime(),sessionrow["id"]],SETTING["dbsetting"]) or []
	seatmap={}
	outmap={}
	for row in rowlist:
		key=str(row["tableid"])+"-"+str(row["seatno"])
		if row["type"]=="leave":
			if seatmap.get(key):
				previous=seatmap[key]
				outmap.pop(previous["name"],None)
				outmap[previous["name"]]={
					"sessionplayerid": None,
					"name": previous["name"],
					"outtime": row["outtime"],
					"place": None,
					"tableno": row["tableno"],
					"seatno": row["seatno"],
					"chip": previous["chip"],
					"reentryremain": 0
				}
			seatmap[key]=None
		else:
			seatmap[key]=row
	seatednamelist=[]
	for key in seatmap:
		if seatmap[key]:
			seatednamelist.append(seatmap[key]["name"])
	for name in outmap:
		if name and name not in seatednamelist:
			itemlist.insert(0,outmap[name])
	return itemlist


def boardtable(sessionrow,tablerow,latestchips):
	"""一張開放中的桌：座位、玩家、鎖定。座位數依實體桌與場次設定取小的。"""
	maxseat=int(sessionrow.get("maxseat") or 9)
	seatcount=maxseat
	if tablerow.get("seatlimit"):
		seatcount=min(maxseat,tablerow["seatlimit"])
	lockedlist=seatlockread(tablerow,maxseat)
	seatlist=[]
	playercount=0
	for seat in tablecurrentplayers(sessionrow,tablerow["id"]):
		player=None
		if seat.get("player"):
			playercount=playercount+1
			chip=intval(seat["player"].get("chip"),0)
			sessionplayerid=seat["player"].get("sessionplayerid")
			latestchip=intval(latestchips.get("sp:"+str(sessionplayerid)),0)
			if sessionplayerid and 0<latestchip:
				chip=latestchip
			player={
				"sessionplayerid": sessionplayerid,
				"name": seat["player"].get("name") or "",
				"chip": None if seat["player"].get("unknownchip") else chip
			}
		# 比實體桌多出來的座位不顯示，但萬一有人坐在那裡一定要看得到
		if seat["seatno"]<=seatcount or player:
			seatlist.append({
				"seatno": seat["seatno"],
				"locked": seat["seatno"] in lockedlist,
				"player": player
			})
	return {
		"id": tablerow["id"],
		"no": tablerow["no"],
		"seatcount": seatcount,
		"playercount": playercount,
		"seatlist": seatlist
	}


@api_view(["GET"])
def getvenuelist(request):
	# 我可以進來的協會：自己的、僱主的，加上目前單場受聘的那一場所在的協會（limited）。
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	rowlist=query(SETTING["dbname"],"""
		SELECT c."id",c."name",c."userid",u."name" AS ownername
		FROM "club" c JOIN "user" u ON u."id"=c."userid"
		WHERE c."deletetime" IS NULL AND (
			c."userid"=%s
			OR EXISTS(SELECT 1 FROM "userstaff" us WHERE us."userid"=c."userid" AND us."staffuserid"=%s AND us."status"='active' AND us."deletetime" IS NULL)
			OR EXISTS(
				SELECT 1 FROM "sessionstaff" ss JOIN "session" s ON s."id"=ss."sessionid" AND s."deletetime" IS NULL
				WHERE s."clubid"=c."id" AND s."userid"=c."userid" AND ss."staffuserid"=%s AND ss."status"='active' AND ss."deletetime" IS NULL
				  AND """+SQLNOW+"""<=s."endtime"+INTERVAL '6 hours'
			)
		)
		ORDER BY (c."userid"=%s) DESC,c."sortorder" ASC,c."id" ASC
	""",[userrow["id"],userrow["id"],userrow["id"],nowtime(),userrow["id"]],SETTING["dbsetting"])
	if rowlist is None:
		return errorresponse("ERROR_database_error")
	itemlist=[]
	for row in rowlist:
		role="owner"
		limited=False
		if row["userid"]!=userrow["id"]:
			# 管理員在別人的協會是被聘用的身分，這裡只看聘用，不把全站協會都當成他的
			role=ownerrole(row["userid"],{"id": userrow["id"],"permission": 0})
		if role=="":
			limited=True
			for sessionrow in activesessionlist(row):
				role=higherrole(role,sessionrole(sessionrow,userrow))
		if role!="":
			itemlist.append({
				"id": row["id"],
				"name": row["name"],
				"ownername": row["ownername"],
				"role": role,
				"limited": limited
			})
	return Response({"success": True,"data": itemlist},status.HTTP_200_OK,headers={"Cache-Control": "no-store"})


@api_view(["GET"])
def getvenueboard(request,clubid):
	# 現場：進行中場次的牌桌、玩家、發牌員，以及人力。裁判以上。
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	clubrow=clubof(clubid)
	if not clubrow:
		return errorresponse("ERROR_club_not_found")
	clubrole=ownerrole(clubrow["userid"],userrow)
	bestrole=clubrole
	sessionitemlist=[]
	sessionidlist=[]
	for sessionrow in activesessionlist(clubrow):
		role=sessionrole(sessionrow,userrow)
		bestrole=higherrole(bestrole,role)
		if rolelevel(role)<rolelevel("floor"):
			continue
		sessionidlist.append(sessionrow["id"])
		latestchips={}
		if boolval(sessionrow.get("unifiedhandrecord")) and sessionrow.get("linkuser"):
			from .timer import latestsessionchips
			latestchips=latestsessionchips(sessionrow["id"])
		tablelist=[]
		closedlist=[]
		rowlist=query(SETTING["dbname"],"""SELECT*FROM "table" WHERE "sessionid"=%s AND "deletetime" IS NULL ORDER BY "no" ASC,"id" ASC""",[sessionrow["id"]],SETTING["dbsetting"]) or []
		for tablerow in rowlist:
			if tablerow.get("closedtime"):
				closedlist.append({"id": tablerow["id"],"no": tablerow["no"],"closedtime": tablerow["closedtime"]})
			else:
				tablelist.append(boardtable(sessionrow,tablerow,latestchips))
		reentryopened=False
		if sessionrow.get("linkuser") and sessionrow["gametype"]!="cash" and 0<intval(sessionrow.get("reentrycount"),0):
			from .timer import timerregclosed
			reentryopened=not timerregclosed(sessionrow["id"],True)
		sessionitemlist.append({
			"id": sessionrow["id"],
			"name": sessionrow["name"],
			"role": role,
			"cashed": sessionrow["gametype"]=="cash",
			"linkuser": boolval(sessionrow.get("linkuser")),
			"starttime": sessionrow["starttime"],
			"reentryopened": reentryopened,
			"reentryprice": intval(sessionrow.get("reentrybuyin"),0)+intval(sessionrow.get("reentryfee"),0),
			"reentrychip": intval(sessionrow.get("reentrychip"),0) or intval(sessionrow.get("chip"),0),
			"tablelist": tablelist,
			"closedlist": closedlist,
			"outlist": outplayerlist(sessionrow)
		})
	if rolelevel(bestrole)<rolelevel("floor"):
		return rolerefused("floor",bestrole,clubrow["userid"])

	# 人力：長期聘用的發牌員，加上畫面上這幾場單場指派的。不含時薪。
	staffrowlist=query(SETTING["dbname"],"""
		SELECT u."id",u."name" FROM "user" u
		WHERE u."deletetime" IS NULL AND (
			EXISTS(SELECT 1 FROM "userstaff" us WHERE us."userid"=%s AND us."staffuserid"=u."id" AND us."role"='dealer' AND us."status"='active' AND us."deletetime" IS NULL)
			OR EXISTS(SELECT 1 FROM "sessionstaff" ss WHERE ss."sessionid"=ANY(%s) AND ss."staffuserid"=u."id" AND ss."role"='dealer' AND ss."status"='active' AND ss."deletetime" IS NULL)
		)
		ORDER BY u."name" ASC,u."id" ASC
	""",[clubrow["userid"],sessionidlist],SETTING["dbsetting"]) or []
	staffuseridlist=[]
	for row in staffrowlist:
		staffuseridlist.append(row["id"])
	segmentmap=shiftsegmentmap(staffuseridlist,clubrow["userid"])
	tablestaffrowlist=query(SETTING["dbname"],"""
		SELECT ts."id",ts."staffuserid",ts."tableid" FROM "tablestaff" ts
		WHERE ts."staffuserid"=ANY(%s) AND ts."role"='dealer' AND ts."endtime" IS NULL AND ts."deletetime" IS NULL
	""",[staffuseridlist],SETTING["dbsetting"]) or []
	stafflist=[]
	for row in staffrowlist:
		item={
			"staffuserid": row["id"],
			"name": row["name"],
			"state": "off",
			"minute": 0,
			"tableid": None,
			"tablestaffid": None,
			"shiftstarttime": None,
			"clubname": "",
			"segmentlist": []
		}
		shift=segmentmap.get(row["id"])
		if shift:
			current=shift["segmentlist"][len(shift["segmentlist"])-1]
			item["state"]=current["kind"]
			item["minute"]=current["minute"]
			item["shiftstarttime"]=shift["starttime"]
			item["segmentlist"]=shift["segmentlist"]
			if shift["clubid"]!=clubrow["id"]:
				item["clubname"]=shift["clubname"]
			for tablestaffrow in tablestaffrowlist:
				if tablestaffrow["staffuserid"]==row["id"]:
					item["tableid"]=tablestaffrow["tableid"]
					item["tablestaffid"]=tablestaffrow["id"]
		stafflist.append(item)

	return Response({
		"success": True,
		"data": {
			"club": {
				"id": clubrow["id"],
				"name": clubrow["name"],
				"dealinglimit": clubrow["dealinglimit"],
				"punchradius": clubrow["punchradius"],
				"configured": clubrow["latitude"] is not None and clubrow["longitude"] is not None
			},
			"role": bestrole,
			"clubrole": clubrole,
			"now": nowtime(),
			"contact": contactof("assistant",clubrow["userid"]),
			"owner": contactof("owner",clubrow["userid"]),
			"sessionlist": sessionitemlist,
			"stafflist": stafflist
		}
	},status.HTTP_200_OK,headers={"Cache-Control": "no-store"})


def clubtablerowlist(clubid):
	return query(SETTING["dbname"],"""
		SELECT ct."id",ct."no",ct."seatlimit",ct."disabledtime",t."id" AS tableid,s."id" AS sessionid,s."name" AS sessionname
		FROM "clubtable" ct
		LEFT JOIN "table" t ON t."clubtableid"=ct."id" AND t."closedtime" IS NULL AND t."deletetime" IS NULL
		LEFT JOIN "session" s ON s."id"=t."sessionid"
		WHERE ct."clubid"=%s AND ct."deletetime" IS NULL
		ORDER BY ct."no" ASC,ct."id" ASC
	""",[clubid],SETTING["dbsetting"])


@api_view(["GET"])
def getclubtablelist(request,clubid):
	# 協會牌桌列表。員工都看得到；不含任何發牌員資料。
	userrow,clubrow,role,accesserror=clubaccess(request,clubid,"dealer")
	if accesserror:
		return accesserror
	rowlist=clubtablerowlist(clubrow["id"])
	if rowlist is None:
		return errorresponse("ERROR_database_error")
	itemlist=[]
	for row in rowlist:
		itemlist.append({
			"id": row["id"],
			"no": row["no"],
			"seatlimit": row["seatlimit"],
			"disabled": row["disabledtime"] is not None,
			"sessionid": row["sessionid"],
			"sessionname": row["sessionname"] or ""
		})
	return Response({"success": True,"data": itemlist},status.HTTP_200_OK,headers={"Cache-Control": "no-store"})


@api_view(["POST"])
def newclubtable(request,clubid):
	# 一次新增一段桌號。中間有任何一個桌號已存在就整批不做，並回報是哪幾個。
	userrow,clubrow,role,accesserror=clubaccess(request,clubid,"assistant")
	if accesserror:
		return accesserror
	data=bodyof(request)
	startno=intval(data.get("startno"),0)
	endno=intval(data.get("endno"),0) or startno
	seatlimit=intval(data.get("seatlimit"),9)
	if startno<1 or endno<startno or CLUBTABLENOMAX<endno or CLUBTABLEBATCHMAX<endno-startno+1 or seatlimit<SEATLIMITMIN or SEATLIMITMAX<seatlimit:
		return errorresponse("ERROR_request_data_type_error")
	usedrow=query(SETTING["dbname"],"""SELECT "no" FROM "clubtable" WHERE "clubid"=%s AND %s<="no" AND "no"<=%s AND "deletetime" IS NULL ORDER BY "no" ASC""",[clubrow["id"],startno,endno],SETTING["dbsetting"])
	if usedrow is None:
		return errorresponse("ERROR_database_error")
	if usedrow:
		nolist=[]
		for row in usedrow:
			nolist.append(row["no"])
		return Response({"success": False,"data": "ERROR_club_table_duplicate","detail": {"nolist": nolist}},status.HTTP_409_CONFLICT)
	sqllist=[]
	for no in range(startno,endno+1):
		sqllist.append(["""INSERT INTO "clubtable"("clubid","no","seatlimit","createtime","updatetime")VALUES(%s,%s,%s,%s,%s)""",[clubrow["id"],no,seatlimit,nowtime(),nowtime()]])
	if querytransaction(SETTING["dbname"],sqllist,SETTING["dbsetting"]) is None:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": {"count": endno-startno+1}},status.HTTP_200_OK)


def clubtableusing(clubtableid):
	"""這張協會牌桌正在哪一場使用。沒有就回 None。"""
	row=query(SETTING["dbname"],"""
		SELECT s."name" FROM "table" t JOIN "session" s ON s."id"=t."sessionid"
		WHERE t."clubtableid"=%s AND t."closedtime" IS NULL AND t."deletetime" IS NULL LIMIT 1
	""",[clubtableid],SETTING["dbsetting"])
	if row:
		return row[0]["name"]
	return None


@api_view(["PUT"])
def editclubtable(request,clubtableid):
	# 改桌號／座位數，或停用／啟用（body 帶 disabled）。已經加進場次的桌是複本，不會跟著變。
	userrow,row,accesserror=clubtableaccess(request,clubtableid)
	if accesserror:
		return accesserror
	data=bodyof(request)
	update={}
	if "disabled" in data:
		if boolval(data.get("disabled")):
			usingname=clubtableusing(row["id"])
			if usingname is not None:
				return Response({"success": False,"data": "ERROR_club_table_used","detail": {"sessionname": usingname}},status.HTTP_409_CONFLICT)
			update["disabledtime"]=nowtime()
		else:
			update["disabledtime"]=None
	else:
		no=intval(data.get("no"),0)
		seatlimit=intval(data.get("seatlimit"),0)
		if no<1 or CLUBTABLENOMAX<no or seatlimit<SEATLIMITMIN or SEATLIMITMAX<seatlimit:
			return errorresponse("ERROR_request_data_type_error")
		usedrow=query(SETTING["dbname"],"""SELECT 1 FROM "clubtable" WHERE "clubid"=%s AND "no"=%s AND "id"<>%s AND "deletetime" IS NULL""",[row["clubid"],no,row["id"]],SETTING["dbsetting"])
		if usedrow:
			return Response({"success": False,"data": "ERROR_club_table_duplicate","detail": {"nolist": [no]}},status.HTTP_409_CONFLICT)
		update["no"]=no
		update["seatlimit"]=seatlimit
	update["updatetime"]=nowtime()
	if queryupdate(SETTING["dbname"],"clubtable",update,{"id": row["id"]},SETTING["dbsetting"]) is None:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": ""},status.HTTP_200_OK)


@api_view(["DELETE"])
def deleteclubtable(request,clubtableid):
	# 軟刪。過去場次的牌桌是自己的列，紀錄不受影響。
	userrow,row,accesserror=clubtableaccess(request,clubtableid)
	if accesserror:
		return accesserror
	usingname=clubtableusing(row["id"])
	if usingname is not None:
		return Response({"success": False,"data": "ERROR_club_table_used","detail": {"sessionname": usingname}},status.HTTP_409_CONFLICT)
	result=query(SETTING["dbname"],"""UPDATE "clubtable" SET "deletetime"=%s,"updatetime"=%s WHERE "id"=%s""",[nowtime(),nowtime(),row["id"]],SETTING["dbsetting"])
	if result is None:
		return errorresponse("ERROR_database_error")
	writeauditlog(SETTING["dbname"],SETTING["dbsetting"],userrow["id"],"clubtable","delete",row["id"],{"clubid": row["clubid"],"no": row["no"]},None,request)
	return Response({"success": True,"data": ""},status.HTTP_200_OK)


@api_view(["POST"])
def addclubtable(request,sessionid):
	# 把一或多張協會牌桌加進場次。裁判以上。全部成功或全部不做。
	# 同一張桌在這一場停用過就重新開放那一列，不另開新列，紀錄才會接在一起。
	# 場次裡已經有同桌號、還沒關聯的牌桌，就把協會牌桌關聯上去，玩家、手牌與座位數都不動。
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	sessionrow=query(SETTING["dbname"],"""SELECT*FROM "session" WHERE "id"=%s AND "deletetime" IS NULL""",[intval(sessionid,0)],SETTING["dbsetting"])
	if not sessionrow:
		return errorresponse("ERROR_session_not_found")
	sessionrow=sessionrow[0]
	role=sessionrole(sessionrow,userrow)
	if rolelevel(role)<rolelevel("floor"):
		return rolerefused("floor",role,sessionrow["userid"],sessionrow["id"])
	clubtableidlist=[]
	data=bodyof(request)
	if isinstance(data.get("clubtableidlist"),list):
		for item in data.get("clubtableidlist"):
			clubtableid=intval(item,0)
			if 0<clubtableid and clubtableid not in clubtableidlist:
				clubtableidlist.append(clubtableid)
	if not clubtableidlist or CLUBTABLEBATCHMAX<len(clubtableidlist):
		return errorresponse("ERROR_request_data_type_error")
	rowlist=query(SETTING["dbname"],"""
		SELECT ct.* FROM "clubtable" ct JOIN "club" c ON c."id"=ct."clubid" AND c."deletetime" IS NULL
		WHERE ct."id"=ANY(%s) AND ct."clubid"=%s AND c."userid"=%s AND ct."deletetime" IS NULL
		ORDER BY ct."no" ASC
	""",[clubtableidlist,sessionrow["clubid"],sessionrow["userid"]],SETTING["dbsetting"])
	if rowlist is None:
		return errorresponse("ERROR_database_error")
	if len(rowlist)!=len(clubtableidlist):
		return errorresponse("ERROR_club_table_not_found")
	existlist=query(SETTING["dbname"],"""SELECT "id","no","token","clubtableid","closedtime","deletetime" FROM "table" WHERE "sessionid"=%s ORDER BY "id" ASC""",[sessionrow["id"]],SETTING["dbsetting"])
	if existlist is None:
		return errorresponse("ERROR_database_error")
	# token 流水號取歷史最大值續編（含已刪除桌），與 table.newtable 同一個規則
	tokenprefix="TB"+str(sessionrow["token"])
	tokenno=0
	for item in existlist:
		tokentext=str(item.get("token") or "")
		if tokentext.startswith(tokenprefix) and tokentext[len(tokenprefix):].isdigit():
			tokenno=max(tokenno,int(tokentext[len(tokenprefix):]))
	sqllist=[]
	for row in rowlist:
		if row["disabledtime"] is not None:
			return errorresponse("ERROR_club_table_disabled")
		usingname=clubtableusing(row["id"])
		if usingname is not None:
			return Response({"success": False,"data": "ERROR_club_table_used","detail": {"sessionname": usingname}},status.HTTP_409_CONFLICT)
		reopenid=None
		linkid=None
		duplicated=False
		for item in existlist:
			if item["deletetime"] is None and item["clubtableid"]==row["id"]:
				reopenid=item["id"]
			elif item["deletetime"] is None and item["closedtime"] is None and item["no"]==row["no"]:
				if item["clubtableid"] is None and linkid is None:
					linkid=item["id"]
				else:
					duplicated=True
		if duplicated or (reopenid and linkid):
			return Response({"success": False,"data": "ERROR_club_table_duplicate","detail": {"nolist": [row["no"]]}},status.HTTP_409_CONFLICT)
		if linkid:
			sqllist.append(["""UPDATE "table" SET "clubtableid"=%s,"updatetime"=%s WHERE "id"=%s AND "clubtableid" IS NULL""",[row["id"],nowtime(),linkid]])
		elif reopenid:
			sqllist.append(["""UPDATE "table" SET "closedtime"=NULL,"no"=%s,"seatlimit"=%s,"updatetime"=%s WHERE "id"=%s""",[row["no"],row["seatlimit"],nowtime(),reopenid]])
		else:
			tokenno=tokenno+1
			sqllist.append(["""INSERT INTO "table"("token","sessionid","no","clubtableid","seatlimit")VALUES(%s,%s,%s,%s,%s)""",[tokenprefix+str(tokenno).zfill(2),sessionrow["id"],row["no"],row["id"],row["seatlimit"]]])
	if querytransaction(SETTING["dbname"],sqllist,SETTING["dbsetting"]) is None:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": {"count": len(sqllist)}},status.HTTP_200_OK)


@api_view(["PUT"])
def lockseat(request,tableid):
	# 鎖定／解除單一座位。整份清單改寫會蓋掉別人同時鎖的座位，所以在 SQL 裡原子增減。
	userrow,tablerow,sessionrow,accesserror=tablefloor(request,tableid)
	if accesserror:
		return accesserror
	data=bodyof(request)
	seatno=intval(data.get("seatno"),0)
	maxseat=int(sessionrow.get("maxseat") or 9)
	if seatno<1 or maxseat<seatno:
		return errorresponse("ERROR_request_data_type_error")
	if boolval(data.get("locked")):
		for seat in tablecurrentplayers(sessionrow,tablerow["id"]):
			if seat["seatno"]==seatno and seat.get("player"):
				return errorresponse("ERROR_seat_occupied_lock")
		result=query(SETTING["dbname"],"""
			UPDATE "table" SET "lockedseatlist"=(SELECT jsonb_agg(value ORDER BY value) FROM (SELECT DISTINCT value::integer AS value FROM jsonb_array_elements_text(COALESCE("lockedseatlist",'[]'::jsonb)||to_jsonb(ARRAY[%s::integer])) AS value) item),"updatetime"=%s
			WHERE "id"=%s
		""",[seatno,nowtime(),tablerow["id"]],SETTING["dbsetting"])
	else:
		result=query(SETTING["dbname"],"""
			UPDATE "table" SET "lockedseatlist"=COALESCE((SELECT jsonb_agg(value::integer ORDER BY value::integer) FROM jsonb_array_elements_text(COALESCE("lockedseatlist",'[]'::jsonb)) AS value WHERE value::integer<>%s),'[]'::jsonb),"updatetime"=%s
			WHERE "id"=%s
		""",[seatno,nowtime(),tablerow["id"]],SETTING["dbsetting"])
	if result is None:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": ""},status.HTTP_200_OK)


@api_view(["POST"])
def returntableplayer(request,tableid):
	# 從空位放回已淘汰（離桌）的玩家。
	# action=restore：剛才按錯，不收費、籌碼不變；action=reentry：再入場，收費並發新的入場編號。
	userrow,tablerow,sessionrow,accesserror=tablefloor(request,tableid)
	if accesserror:
		return accesserror
	if tablerow.get("closedtime"):
		return errorresponse("ERROR_table_closed")
	data=bodyof(request)
	seatno=intval(data.get("seatno"),0)
	maxseat=int(sessionrow.get("maxseat") or 9)
	if seatno<1 or maxseat<seatno:
		return errorresponse("ERROR_request_data_type_error")
	if seatno in seatlockread(tablerow,maxseat):
		return errorresponse("ERROR_seat_locked")
	for seat in tablecurrentplayers(sessionrow,tablerow["id"]):
		if seat["seatno"]==seatno and seat.get("player"):
			return errorresponse("ERROR_already_registered")
	picked=None
	for item in outplayerlist(sessionrow):
		if sessionrow.get("linkuser"):
			if item["sessionplayerid"]==intval(data.get("sessionplayerid"),0):
				picked=item
		elif picked is None and item["name"]==str(data.get("name") or ""):
			picked=item
	if not picked:
		return errorresponse("ERROR_player_not_eliminated")
	if not sessionrow.get("linkuser"):
		result=query(SETTING["dbname"],"""INSERT INTO "seating"("tableid","seatno","buyin","time","name","type","chip","createtime")VALUES(%s,%s,%s,NOW(),%s,%s,%s,NOW())""",[tablerow["id"],seatno,0,picked["name"],"buyin",picked["chip"] or sessionrow.get("chip") or 0],SETTING["dbsetting"])
		if result is None:
			return errorresponse("ERROR_database_error")
		return Response({"success": True,"data": ""},status.HTTP_200_OK)
	if str(data.get("action") or "")=="reentry":
		from .sessionplayer import _canreentry,_restorereentry
		from .timer import timerregclosed
		sessionplayerrow=query(SETTING["dbname"],"""SELECT*FROM "sessionplayer" WHERE "id"=%s""",[picked["sessionplayerid"]],SETTING["dbsetting"])
		if not sessionplayerrow or sessionrow["gametype"]=="cash" or not _canreentry(sessionrow,sessionplayerrow[0]) or timerregclosed(sessionrow["id"],True):
			return errorresponse("ERROR_reentry_unavailable")
		return _restorereentry(sessionrow,sessionplayerrow[0],sessionplayerrow[0].get("note") or "",tablerow["id"],seatno)
	from .timer import revivetimerplayersql
	sqllist=[["""UPDATE "sessionplayer" SET "tableid"=%s,"seatno"=%s,"updatetime"=NOW() WHERE "id"=%s""",[tablerow["id"],seatno,picked["sessionplayerid"]]]]
	for item in revivetimerplayersql(sessionrow["id"],picked["sessionplayerid"]):
		sqllist.append(item)
	if querytransaction(SETTING["dbname"],sqllist,SETTING["dbsetting"]) is None:
		return errorresponse("ERROR_database_error")
	broadcasttablesession(sessionrow)
	return Response({"success": True,"data": ""},status.HTTP_200_OK)


@api_view(["PUT"])
def editclubsetting(request,clubid):
	# 連續發牌上限、打卡中心點與半徑。只有主辦者。
	userrow,clubrow,role,accesserror=clubaccess(request,clubid,"owner")
	if accesserror:
		return accesserror
	data=bodyof(request)
	update={}
	if "dealinglimit" in data:
		dealinglimit=intval(data.get("dealinglimit"),0)
		if dealinglimit<DEALINGLIMITMIN or DEALINGLIMITMAX<dealinglimit:
			return errorresponse("ERROR_request_data_type_error")
		update["dealinglimit"]=dealinglimit
	if "punchradius" in data:
		punchradius=intval(data.get("punchradius"),0)
		if punchradius<PUNCHRADIUSMIN or PUNCHRADIUSMAX<punchradius:
			return errorresponse("ERROR_request_data_type_error")
		update["punchradius"]=punchradius
	if "latitude" in data or "longitude" in data:
		latitude,longitude=coordinateof(data)
		if latitude is None:
			return errorresponse("ERROR_request_data_type_error")
		update["latitude"]=latitude
		update["longitude"]=longitude
	if not update:
		return errorresponse("ERROR_request_data_not_found")
	update["updatetime"]=nowtime()
	if queryupdate(SETTING["dbname"],"club",update,{"id": clubrow["id"]},SETTING["dbsetting"]) is None:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": ""},status.HTTP_200_OK)


@api_view(["GET"])
def getdealercontrol(request):
	# 發牌員控制頁：只有自己的目前這桌、本班紀錄，以及上班協會的牌桌列表。
	# 絕對不可以加入其他員工的資料（規則 K）。
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	clubrowlist=staffclublist(userrow["id"])
	shiftrow=openshiftof(userrow["id"])
	shift=shiftsegmentmap([userrow["id"]]).get(userrow["id"])
	state="off"
	if not clubrowlist and not shiftrow:
		state="unemployed"
	if shift:
		state=shift["segmentlist"][len(shift["segmentlist"])-1]["kind"]
	clublist=[]
	currentclub=None
	for row in clubrowlist:
		clublist.append({
			"id": row["id"],
			"name": row["name"],
			"ownername": row["ownername"],
			"configured": row["latitude"] is not None and row["longitude"] is not None
		})
		if shiftrow and shiftrow.get("clubid")==row["id"]:
			currentclub=row
	if currentclub is None and clubrowlist:
		currentclub=clubrowlist[0]
	mytableid=None
	tablestaffrow=opentablestaffof(userrow["id"])
	if tablestaffrow:
		mytableid=tablestaffrow["tableid"]
	tablelist=[]
	contact={"role": "","name": ""}
	dealinglimit=60
	if currentclub:
		contact=contactof("assistant",currentclub["userid"])
		dealinglimit=currentclub["dealinglimit"]
		for row in clubtablerowlist(currentclub["id"]) or []:
			if row["disabledtime"] is None:
				tablelist.append({
					"no": row["no"],
					"seatlimit": row["seatlimit"],
					"sessionname": row["sessionname"] or "",
					"mined": mytableid is not None and row["tableid"]==mytableid
				})
	return Response({
		"success": True,
		"data": {
			"state": state,
			"playerid": userrow["playerid"],
			"now": nowtime(),
			"dealinglimit": dealinglimit,
			"contact": contact,
			"club": {
				"id": currentclub["id"],
				"name": currentclub["name"],
				"ownername": currentclub["ownername"]
			} if currentclub else None,
			"clublist": clublist,
			"shift": shift,
			"tablelist": tablelist
		}
	},status.HTTP_200_OK,headers={"Cache-Control": "no-store"})


@api_view(["POST"])
def checkpunchrange(request):
	# 目前位置離可以打卡的協會多遠。只回距離，不回協會座標；座標走 body，不進網址與存取紀錄。
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	latitude,longitude=coordinateof(bodyof(request))
	if latitude is None:
		return errorresponse("ERROR_location_required")
	return Response({"success": True,"data": clubrangelist(userrow["id"],latitude,longitude)},status.HTTP_200_OK,headers={"Cache-Control": "no-store"})


@api_view(["POST"])
def requeststaff(request):
	# 請助理（沒有助理就是主辦者）處理一件事，走站內通知。
	# kind：dealerchange 裁判申請換發牌員 / relief 本人在桌上要休息或下班 /
	#       startproxy 代打上班卡 / endproxy 補下班卡 / clubtable 修改協會牌桌 /
	#       punchrange 設定打卡範圍 / clubsetting 修改協會設定（後兩個只有主辦者能做）
	userrow,autherror=commonauthuser(request)
	if autherror:
		return autherror
	data=bodyof(request)
	kind=str(data.get("kind") or "")
	name=str(userrow["name"] or "")
	ownerid=None
	sessionid=None
	needrole="assistant"
	title=""
	message=""
	if kind=="dealerchange":
		userrow,tablerow,sessionrow,accesserror=tablefloor(request,data.get("tableid"))
		if accesserror:
			return accesserror
		ownerid=sessionrow["userid"]
		sessionid=sessionrow["id"]
		title="申請換發牌員 Dealer change request"
		message=name+"申請第 "+str(tablerow["no"])+" 桌換發牌員（"+str(sessionrow["name"])+"）。"
		english=name+" requests a dealer change at table "+str(tablerow["no"])+" ("+str(sessionrow["name"])+")."
		staffuserid=intval(data.get("staffuserid"),0)
		if 0<staffuserid:
			staffrow=query(SETTING["dbname"],"""
				SELECT u."name" FROM "user" u WHERE u."id"=%s AND u."deletetime" IS NULL AND (
					EXISTS(SELECT 1 FROM "userstaff" us WHERE us."staffuserid"=u."id" AND us."userid"=%s AND us."status"='active' AND us."deletetime" IS NULL)
					OR EXISTS(SELECT 1 FROM "sessionstaff" ss WHERE ss."staffuserid"=u."id" AND ss."sessionid"=%s AND ss."status"='active' AND ss."deletetime" IS NULL)
				)
			""",[staffuserid,ownerid,sessionid],SETTING["dbsetting"])
			if not staffrow:
				return errorresponse("ERROR_staff_not_found")
			message=message+"建議換上"+str(staffrow[0]["name"])+"。"
			english=english+" Suggested dealer: "+str(staffrow[0]["name"])+"."
		message=message+english
	elif kind=="relief":
		tablestaffrow=opentablestaffof(userrow["id"])
		if not tablestaffrow:
			return errorresponse("ERROR_tablestaff_not_found")
		row=query(SETTING["dbname"],"""SELECT t."no",s."id",s."name",s."userid" FROM "table" t JOIN "session" s ON s."id"=t."sessionid" WHERE t."id"=%s""",[tablestaffrow["tableid"]],SETTING["dbsetting"])
		if not row:
			return errorresponse("ERROR_table_not_found")
		ownerid=row[0]["userid"]
		sessionid=row[0]["id"]
		title="發牌員請求換人 Relief request"
		message=name+"在第 "+str(row[0]["no"])+" 桌（"+str(row[0]["name"])+"）等人接手。"+name+" is waiting for relief at table "+str(row[0]["no"])+" ("+str(row[0]["name"])+")."
	elif kind in ["startproxy","endproxy","punchrange"]:
		clubid=intval(data.get("clubid"),0)
		if kind=="endproxy":
			shiftrow=openshiftof(userrow["id"])
			if not shiftrow:
				return errorresponse("ERROR_staff_not_clockedin")
			clubid=intval(shiftrow.get("clubid"),0) or clubid
		picked=None
		for row in staffclublist(userrow["id"]):
			if picked is None and (clubid==0 or row["id"]==clubid):
				picked=row
		if not picked:
			return errorresponse("ERROR_staff_unemployed")
		ownerid=picked["userid"]
		if kind=="startproxy":
			title="請求代打上班卡 Clock-in help"
			message=name+"在"+str(picked["name"])+"無法定位，請代打上班卡。"+name+" cannot use location at "+str(picked["name"])+". Please clock them in."
		elif kind=="endproxy":
			title="請求補下班卡 Clock-out help"
			message=name+"已離開"+str(picked["name"])+"，請補打下班卡。"+name+" has left "+str(picked["name"])+". Please clock them out."
		else:
			needrole="owner"
			title="請設定打卡範圍 Punch area needed"
			message=str(picked["name"])+"還沒設定打卡範圍，"+name+"目前不能打卡。"+str(picked["name"])+" has no punch area yet, so "+name+" cannot clock in."
	elif kind in ["clubtable","clubsetting"]:
		clubrow=clubof(data.get("clubid"))
		if not clubrow:
			return errorresponse("ERROR_club_not_found")
		if ownerrole(clubrow["userid"],userrow)=="":
			return errorresponse("ERROR_no_permission")
		ownerid=clubrow["userid"]
		if kind=="clubtable":
			title="請求修改協會牌桌 Club table request"
			message=name+"請你協助修改"+str(clubrow["name"])+"的協會牌桌。"+name+" asks you to update the tables of "+str(clubrow["name"])+"."
		else:
			needrole="owner"
			title="請求修改協會設定 Club setting request"
			message=name+"請你協助修改"+str(clubrow["name"])+"的協會設定。"+name+" asks you to update the settings of "+str(clubrow["name"])+"."
	else:
		return errorresponse("ERROR_request_data_type_error")

	useridlist=[]
	if needrole=="assistant":
		for row in assistantlist(ownerid,sessionid):
			if row["id"]!=userrow["id"]:
				useridlist.append(row["id"])
	if not useridlist:
		useridlist.append(ownerid)
	# 同一個人一分鐘內送同樣的內容只算一次，免得連按把助理的通知洗掉
	ensurenotificationtable()
	duplicaterow=query(SETTING["dbname"],"""
		SELECT 1 FROM "notification" WHERE "userid"=ANY(%s) AND "type"='staffrequest' AND "message"=%s AND "createtime">"""+SQLNOW+"""-INTERVAL '1 minute' LIMIT 1
	""",[useridlist,message,nowtime()],SETTING["dbsetting"])
	if duplicaterow:
		return errorresponse("ERROR_request_duplicate")
	if notifyeventbatch(useridlist,sessionid,"staffrequest",title,message)==0:
		return errorresponse("ERROR_database_error")
	return Response({"success": True,"data": contactof(needrole,ownerid,sessionid)},status.HTTP_200_OK)
