import ast
from pathlib import Path


ROOT=Path(__file__).resolve().parents[2]
TIMERSOURCE=(ROOT/"backend"/"api"/"timer.py").read_text(encoding="utf-8")
HANDSOURCE=(ROOT/"backend"/"api"/"hand.py").read_text(encoding="utf-8")


def intval(value,default=0):
	try:
		return int(value)
	except (TypeError,ValueError):
		return default


def boolval(value):
	return bool(value)


def timerseconds(item):
	return intval(item.get("dur"),20)*60


def loadfunction(source,name,namespace):
	tree=ast.parse(source)
	for node in tree.body:
		if isinstance(node,ast.FunctionDef) and node.name==name:
			module=ast.Module(body=[node],type_ignores=[])
			exec(compile(module,"<extracted>","exec"),namespace)
			return namespace[name]
	raise AssertionError("找不到函式: "+name)


def equal(actual,expected,label):
	if actual!=expected:
		raise AssertionError(label+"，預期 "+repr(expected)+"，實際 "+repr(actual))


applyhandcountstate=loadfunction(TIMERSOURCE,"applyhandcountstate",{
	"intval": intval,
	"boolval": boolval,
	"timerseconds": timerseconds
})

state={
	"currentIndex": 0,
	"secondsLeft": 0,
	"running": True,
	"regClosed": False,
	"schedule": [
		{"type": "level","timemode": "hands","handTargetCount": 10,"handCount": 8,"regCloseAfter": True},
		{"type": "level","timemode": "time","dur": 15}
	]
}
client={
	"currentIndex": 0,
	"schedule": [
		{"handCount": 9}
	]
}
result=applyhandcountstate(state,client)
equal(result["currentIndex"],0,"剩餘一手時不提前換級")
equal(result["schedule"][0]["handCount"],9,"完成手數正確儲存")

client["schedule"][0]["handCount"]=10
result=applyhandcountstate(state,client)
equal(result["currentIndex"],1,"剩餘手數歸零自動換級")
equal(result["secondsLeft"],900,"換級後使用下一項時間")
equal(result["running"],False,"自動換級後維持暫停")
equal(result["regClosed"],True,"自動換級套用關閉報名設定")
equal(result["schedule"][0]["handCount"],10,"換級時保留完成手數")

laststate={
	"currentIndex": 0,
	"schedule": [
		{"type": "level","timemode": "hands","handTargetCount": 1,"handCount": 0}
	]
}
lastclient={"currentIndex": 0,"schedule": [{"handCount": 1}]}
result=applyhandcountstate(laststate,lastclient)
equal(result["currentIndex"],0,"最後一項歸零時不超出賽程")

handtree=ast.parse(HANDSOURCE)
advancehandsource=""
for node in handtree.body:
	if isinstance(node,ast.FunctionDef) and node.name=="advancehandcount":
		advancehandsource=ast.get_source_segment(HANDSOURCE,node) or ""
equal('item.get("timemode")=="hands"' in advancehandsource,True,"完成實際手牌時辨識 hands 模式")
equal('item.get("timemode")=="handcount"' in advancehandsource,False,"不再使用舊的 handcount 模式值")

print("Backend hand countdown auto-advance tests passed")
