import json


def seatlockread(tablerow,maxseat=None):
	value=[]
	if tablerow:
		value=tablerow.get("lockedseatlist") or []
	if isinstance(value,str):
		try:
			value=json.loads(value)
		except Exception:
			value=[]
	if not isinstance(value,list):
		value=[]
	seatlist=[]
	for item in value:
		try:
			seatno=int(item)
		except Exception:
			seatno=0
		valided=0<seatno
		if maxseat is not None and int(maxseat)<seatno:
			valided=False
		if valided and seatno not in seatlist:
			seatlist.append(seatno)
	# 從協會牌桌加入的桌有自己的座位數 (seatlimit)。場次 maxseat 比它大時，
	# 多出來的座位實際上不存在，一律視為鎖定 —— 所有排座入口都讀這一支，不必各自再判斷。
	# maxseat 是 None 代表只問「存了哪些鎖」(edittablesetting 的檢查)，不加虛擬的。
	seatlimit=0
	if tablerow:
		seatlimit=int(tablerow.get("seatlimit") or 0)
	if maxseat is not None and 0<seatlimit:
		for seatno in range(seatlimit+1,int(maxseat)+1):
			if seatno not in seatlist:
				seatlist.append(seatno)
	seatlist.sort()
	return seatlist


def seatlocknormalize(value,maxseat):
	if not isinstance(value,list):
		return None
	seatlist=[]
	for item in value:
		if isinstance(item,bool):
			return None
		try:
			seatno=int(item)
		except Exception:
			return None
		if str(item).strip()!=str(seatno) or seatno<1 or int(maxseat)<seatno or seatno in seatlist:
			return None
		seatlist.append(seatno)
	seatlist.sort()
	return seatlist


def seatlocked(tablerow,seatno,maxseat=None):
	try:
		seatno=int(seatno)
	except Exception:
		seatno=0
	return seatno in seatlockread(tablerow,maxseat)
