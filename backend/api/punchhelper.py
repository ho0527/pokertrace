"""定位打卡：員工能在哪些協會打卡、離協會多遠、在不在範圍內。

距離一律由後端算，前端只送座標。這裡**不防偽造定位**（使用者定案：員工視為善意使用者）。
協會的座標不回給員工，只回距離與半徑。
"""
import math
from function.sql import query
from function.thing import nowtime
from .initialize import SETTING

EARTHRADIUSMETER=6371000


def coordinateof(data):
	"""body 的 latitude / longitude。缺少或不合理回 (None,None)。"""
	latitude=None
	longitude=None
	try:
		latitude=float(data.get("latitude"))
		longitude=float(data.get("longitude"))
	except (TypeError,ValueError):
		latitude=None
		longitude=None
	if latitude is None or not (-90<=latitude and latitude<=90 and -180<=longitude and longitude<=180):
		latitude=None
		longitude=None
	return (latitude,longitude)


def distanceof(latitude,longitude,targetlatitude,targetlongitude):
	"""兩點的直線距離（公尺，haversine）。"""
	startradian=math.radians(latitude)
	endradian=math.radians(targetlatitude)
	latitudegap=math.radians(targetlatitude-latitude)
	longitudegap=math.radians(targetlongitude-longitude)
	value=math.sin(latitudegap/2)**2+math.cos(startradian)*math.cos(endradian)*math.sin(longitudegap/2)**2
	return int(round(2*EARTHRADIUSMETER*math.asin(min(1,math.sqrt(value)))))


def staffclublist(staffuserid):
	"""員工可以打卡的協會：長期僱主名下全部協會，加上單場指派且還沒結束的那一場所在的協會。"""
	return query(SETTING["dbname"],"""
		SELECT c."id",c."userid",c."name",c."latitude",c."longitude",c."punchradius",c."dealinglimit",u."name" AS ownername
		FROM "club" c JOIN "user" u ON u."id"=c."userid"
		WHERE c."deletetime" IS NULL AND (
			EXISTS(
				SELECT 1 FROM "userstaff" us
				WHERE us."userid"=c."userid" AND us."staffuserid"=%s AND us."status"='active' AND us."deletetime" IS NULL
			) OR EXISTS(
				SELECT 1 FROM "sessionstaff" ss JOIN "session" s ON s."id"=ss."sessionid" AND s."deletetime" IS NULL
				WHERE s."clubid"=c."id" AND s."userid"=c."userid" AND ss."staffuserid"=%s AND ss."status"='active' AND ss."deletetime" IS NULL
				  AND %s::timestamptz<=s."endtime"+INTERVAL '6 hours'
			)
		)
		ORDER BY c."sortorder" ASC,c."id" ASC
	""",[staffuserid,staffuserid,nowtime()],SETTING["dbsetting"]) or []


def clubrangelist(staffuserid,latitude,longitude):
	"""每個可打卡協會的距離與是否在範圍內。還沒設定範圍的協會 configured=False。"""
	itemlist=[]
	for row in staffclublist(staffuserid):
		item={
			"clubid": row["id"],
			"name": row["name"],
			"ownerid": row["userid"],
			"ownername": row["ownername"],
			"radius": row["punchradius"],
			"configured": row["latitude"] is not None and row["longitude"] is not None,
			"distance": None,
			"inranged": False
		}
		if item["configured"] and latitude is not None:
			item["distance"]=distanceof(latitude,longitude,row["latitude"],row["longitude"])
			item["inranged"]=item["distance"]<=row["punchradius"]
		itemlist.append(item)
	return itemlist


def punchclubof(staffuserid,data,clubid=None):
	"""決定這次打卡算在哪個協會。回傳 (協會項目, 錯誤碼)。

	clubid 有給就只認那一個（使用者在重疊範圍裡選的，或下班卡要回到上班的協會）。
	"""
	picked=None
	error=""
	latitude,longitude=coordinateof(data)
	itemlist=clubrangelist(staffuserid,latitude,longitude)
	if clubid:
		filterlist=[]
		for item in itemlist:
			if str(item["clubid"])==str(clubid):
				filterlist.append(item)
		itemlist=filterlist
	configuredlist=[]
	inrangelist=[]
	for item in itemlist:
		if item["configured"]:
			configuredlist.append(item)
		if item["inranged"]:
			inrangelist.append(item)
	if not itemlist:
		error="ERROR_staff_unemployed"
	elif not configuredlist:
		error="ERROR_punch_range_unset"
	elif latitude is None:
		error="ERROR_location_required"
	elif not inrangelist:
		error="ERROR_punch_out_of_range"
	elif 1<len(inrangelist):
		error="ERROR_punch_club_required"
	else:
		picked=inrangelist[0]
	return (picked,error)
