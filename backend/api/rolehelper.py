"""角色層級：主辦者 > 助理 > 裁判 > 發牌員。

規則是固定的，沒有權限表也沒有設定頁。每個動作只問一件事：「最低要哪個角色」。
管理員（permission>=4）視同主辦者。

權限不足時一律回 rolerefused()，讓前端能說清楚三件事：需要什麼角色、你是什麼角色、該找誰。
"""
from rest_framework import status
from rest_framework.response import Response
from function.sql import query
from .initialize import SETTING

ROLELEVEL={"dealer": 1,"floor": 2,"assistant": 3,"owner": 4}


def rolelevel(role):
	return ROLELEVEL.get(role or "",0)


def higherrole(role,otherrole):
	if rolelevel(role)<rolelevel(otherrole):
		return otherrole
	return role


def ownerrole(ownerid,userrow):
	"""這個人在某位主辦者底下（長期聘用）的角色。沒有關係回空字串。"""
	if ownerid is None or not userrow:
		return ""
	if ownerid==userrow["id"] or 4<=int(userrow["permission"]):
		return "owner"
	role=""
	row=query(SETTING["dbname"],"""SELECT "role" FROM "userstaff" WHERE "userid"=%s AND "staffuserid"=%s AND "status"='active' AND "deletetime" IS NULL""",[ownerid,userrow["id"]],SETTING["dbsetting"])
	for item in row or []:
		role=higherrole(role,item["role"])
	return role


def sessionrole(sessionrow,userrow):
	"""這個人在某一場的角色：單場指派優先，沒有才看長期聘用（與 hand.sessionaccess 同一個順序）。"""
	if not sessionrow or not userrow:
		return ""
	if sessionrow["userid"]==userrow["id"] or 4<=int(userrow["permission"]):
		return "owner"
	role=""
	row=query(SETTING["dbname"],"""SELECT "role" FROM "sessionstaff" WHERE "sessionid"=%s AND "staffuserid"=%s AND "status"='active' AND "deletetime" IS NULL""",[sessionrow["id"],userrow["id"]],SETTING["dbsetting"])
	for item in row or []:
		role=higherrole(role,item["role"])
	if role=="":
		role=ownerrole(sessionrow["userid"],userrow)
	return role


def assistantlist(ownerid,sessionid=None):
	"""可以處理人力的助理。回傳 [{"id","name"}]，長期聘用與本場指派都算。"""
	return query(SETTING["dbname"],"""
		SELECT DISTINCT u."id",u."name" FROM "user" u
		WHERE u."deletetime" IS NULL AND (
			EXISTS(SELECT 1 FROM "userstaff" us WHERE us."staffuserid"=u."id" AND us."userid"=%s AND us."role"='assistant' AND us."status"='active' AND us."deletetime" IS NULL)
			OR EXISTS(SELECT 1 FROM "sessionstaff" ss WHERE ss."staffuserid"=u."id" AND ss."sessionid"=%s AND ss."role"='assistant' AND ss."status"='active' AND ss."deletetime" IS NULL)
		)
		ORDER BY u."id" ASC
	""",[ownerid,sessionid],SETTING["dbsetting"]) or []


def contactof(needrole,ownerid,sessionid=None):
	"""權限不足時可以找誰。需要主辦者、或現場沒有助理時，就是主辦者本人。"""
	if needrole!="owner":
		row=assistantlist(ownerid,sessionid)
		if row:
			return {"role": "assistant","name": row[0]["name"]}
	row=query(SETTING["dbname"],"""SELECT "name" FROM "user" WHERE "id"=%s AND "deletetime" IS NULL""",[ownerid],SETTING["dbsetting"])
	name=""
	if row:
		name=row[0]["name"]
	return {"role": "owner","name": name}


def rolerefused(needrole,role,ownerid,sessionid=None):
	# 不是這位主辦者的人（role 為空）只回一般的無權限，不透露主辦者或助理是誰。
	if role=="":
		return Response({"success": False,"data": "ERROR_no_permission"},status.HTTP_403_FORBIDDEN)
	return Response({
		"success": False,
		"data": "ERROR_role_required",
		"detail": {
			"needrole": needrole,
			"role": role,
			"contact": contactof(needrole,ownerid,sessionid)
		}
	},status.HTTP_403_FORBIDDEN)
