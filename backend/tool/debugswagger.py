# -*- coding: utf-8 -*-
"""swagger 端點回 500，這裡直接呼叫產生 spec 的函式取得真正的錯誤。唯讀。"""
import os
import sys
import traceback

sys.stdout.reconfigure(encoding="utf-8")
HERE=os.path.dirname(os.path.abspath(__file__))
BACKEND=os.path.dirname(HERE)
sys.path.insert(0,BACKEND)
os.environ.setdefault("DJANGO_SETTINGS_MODULE","pokertrace.settings")
# ALLOWED_HOSTS 是 runserver.cmd 用環境變數設的，獨立腳本不會載到 runserver.cmd，
# 所以要自己補，否則 build_absolute_uri() 會炸 DisallowedHost 而蓋掉真正的錯誤。
os.environ.setdefault("DJANGO_ALLOWED_HOSTS","127.0.0.1,localhost,test.pokertrace.net")
import django
django.setup()

from django.test import RequestFactory
from api import swagger

factory=RequestFactory()
# RequestFactory 預設的 Host 是 testserver，不在 ALLOWED_HOSTS 裡，
# 會在 build_absolute_uri() 炸 DisallowedHost —— 那是測試工具的問題不是端點的問題，
# 所以要帶一個真正允許的 Host。
request=factory.get("/swagger.json",HTTP_HOST="127.0.0.1")

print("=== buildpaths() ===")
try:
    paths=swagger.buildpaths()
    print("  成功，%d 個路徑"%len(paths))
except Exception:
    traceback.print_exc()

print("")
print("=== openapispec(request) ===")
try:
    spec=swagger.openapispec(request)
    print("  成功，keys=%s"%list(spec.keys()))
except Exception:
    traceback.print_exc()

print("")
print("=== openapijson(request) ===")
try:
    resp=swagger.openapijson(request)
    print("  成功，status=%s，%d bytes"%(resp.status_code,len(resp.content)))
except Exception:
    traceback.print_exc()

print("")
print("=== swaggerui(request) ===")
try:
    resp=swagger.swaggerui(request)
    print("  成功，status=%s，%d bytes"%(resp.status_code,len(resp.content)))
except Exception:
    traceback.print_exc()

