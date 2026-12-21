"""Durable replies and application state. Database stays outside submitted evidence."""
import sqlite3,json,threading,hashlib
from contextlib import contextmanager
from pathlib import Path
class Store:
 def __init__(self,path):
  self.path=str(path);Path(path).parent.mkdir(parents=True,exist_ok=True);self.lock=threading.RLock()
  with self.db() as c:c.execute('CREATE TABLE IF NOT EXISTS records (namespace TEXT,key TEXT,value TEXT,PRIMARY KEY(namespace,key))')
 @contextmanager
 def db(self):
  c=sqlite3.connect(self.path,timeout=30)
  try:
   with c:yield c
  finally:c.close()
 def get(self,namespace,key,default=None):
  with self.lock,self.db() as c:r=c.execute('SELECT value FROM records WHERE namespace=? AND key=?',(namespace,str(key))).fetchone()
  return json.loads(r[0]) if r else default
 def put(self,namespace,key,value):
  with self.lock,self.db() as c:c.execute('INSERT INTO records VALUES(?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value',(namespace,str(key),json.dumps(value)))
  return value
 def first(self,namespace,key,value):
  with self.lock,self.db() as c:
   c.execute('INSERT OR IGNORE INTO records VALUES(?,?,?)',(namespace,str(key),json.dumps(value)))
   r=c.execute('SELECT value FROM records WHERE namespace=? AND key=?',(namespace,str(key))).fetchone()
  return json.loads(r[0])
 def delete(self,namespace,key):
  with self.lock,self.db() as c:c.execute('DELETE FROM records WHERE namespace=? AND key=?',(namespace,str(key)))
 def all(self,namespace):
  with self.lock,self.db() as c:rows=c.execute('SELECT key,value FROM records WHERE namespace=?',(namespace,)).fetchall()
  return {k:json.loads(v) for k,v in rows}
def fingerprint(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
