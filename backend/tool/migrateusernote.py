"""Inspect the note schema; --apply creates only the additive usernote objects."""
import ast
import os
from pathlib import Path
import sys

import psycopg2

BACKEND=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BACKEND))
from api.initialize import SETTING


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if SETTING["dbname"]!="pokertrace_test":
        raise SystemExit("This tool only applies to pokertrace_test.")
    if not os.environ.get("PT_DB_PASSWORD"):
        raise SystemExit("Load localenv.cmd before running this tool.")
    source=ast.parse((BACKEND/"dbinitialize.py").read_text(encoding="utf-8-sig"))
    schema=""
    for item in source.body:
        if isinstance(item,ast.Assign):
            for target in item.targets:
                if isinstance(target,ast.Name) and target.id=="SCHEMASQL":
                    schema=ast.literal_eval(item.value).split("-- usernote START",1)[1].split("-- usernote END",1)[0]
    setting=SETTING["dbsetting"]
    connection=psycopg2.connect(dbname=SETTING["dbname"],host=setting["host"],port=setting["port"],user=setting["username"],password=setting["password"])
    try:
        with connection.cursor() as cursor:
            if "--apply" in sys.argv:
                cursor.execute(schema)
                connection.commit()
            cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='usernote' ORDER BY ordinal_position")
            columnlist=[item[0] for item in cursor.fetchall()]
            expected=["id","userid","targetuserid","color","note","createtime","updatetime"]
            if columnlist!=expected:
                print("usernote missing or incompatible; use --apply after backup if absent.")
                return 2
            cursor.execute("SELECT COUNT(*) FROM pg_constraint WHERE conrelid='public.usernote'::regclass")
            if cursor.fetchone()[0]!=7:
                print("usernote constraint verification failed")
                return 2
            print("usernote schema verified (7 columns, 7 constraints); no unrelated migration executed")
    finally:
        connection.close()
    return 0


if __name__=="__main__":
    sys.exit(main())
