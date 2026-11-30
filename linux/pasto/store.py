"""Local, transactional clipboard history. No network or macOS database writes."""
import base64
import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path

MAX_PAYLOAD = 16 * 1024 * 1024
MAC_TYPES = {'public.utf8-plain-text': 'text/plain;charset=utf-8', 'public.html': 'text/html',
             'public.png': 'image/png', 'public.jpeg': 'image/jpeg', 'public.rtf': 'application/rtf'}

def plain(payloads):
    for mime in ('text/plain;charset=utf-8', 'text/plain', 'UTF8_STRING', 'text/uri-list'):
        if mime in payloads:
            return payloads[mime].decode('utf-8', errors='replace')
    return ''

def fingerprint(payloads):
    h = hashlib.sha256()
    for mime, data in sorted(payloads.items()):
        h.update(mime.encode()); h.update(b'\0'); h.update(len(data).to_bytes(8, 'big')); h.update(data)
    return h.hexdigest()

def kind_of(payloads):
    if 'text/uri-list' in payloads or 'x-special/gnome-copied-files' in payloads: return 'files'
    if any(m.startswith('image/') for m in payloads): return 'image'
    if 'text/html' in payloads or 'application/rtf' in payloads or 'text/rtf' in payloads: return 'richText'
    text = plain(payloads).strip()
    if re.fullmatch(r'https?://\S+', text): return 'link'
    if re.fullmatch(r'#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?', text): return 'color'
    return 'text'

class Store:
    def __init__(self, directory):
        self.directory = Path(directory); self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.directory / 'history.sqlite3')
        os.chmod(self.directory / 'history.sqlite3', 0o600)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, digest TEXT NOT NULL, title TEXT NOT NULL,
          text TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS item_digest ON items(digest);
        CREATE TABLE IF NOT EXISTS payloads(item_id TEXT REFERENCES items(id) ON DELETE CASCADE, mime TEXT, data BLOB, PRIMARY KEY(item_id,mime));
        CREATE TABLE IF NOT EXISTS boards(id TEXT PRIMARY KEY, name TEXT NOT NULL, color TEXT NOT NULL, position INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS membership(item_id TEXT REFERENCES items(id) ON DELETE CASCADE, board_id TEXT REFERENCES boards(id) ON DELETE CASCADE, PRIMARY KEY(item_id,board_id));
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        PRAGMA user_version=1;''')
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO boards VALUES('favorites','收藏','#f59e0b',0)")

    def setting(self, key, default=None):
        row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db: self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)', (key,json.dumps(value)))

    def capture(self, payloads, source='未知应用'):
        payloads = {m:b for m,b in payloads.items() if b and len(b)<=MAX_PAYLOAD}
        if not payloads or sum(map(len,payloads.values()))>MAX_PAYLOAD*2: return None
        digest = fingerprint(payloads); now = time.time()
        with self.db:
            row = self.db.execute('SELECT id FROM items WHERE digest=? ORDER BY updated DESC LIMIT 1',(digest,)).fetchone()
            if row:
                self.db.execute('UPDATE items SET updated=? WHERE id=?',(now,row[0])); return row[0]
            ident = str(uuid.uuid4()); text = plain(payloads); kind = kind_of(payloads)
            title = (text.strip().splitlines() or [{'image':'图片','files':'文件','richText':'富文本'}.get(kind,'内容')])[0][:120]
            self.db.execute('INSERT INTO items VALUES(?,?,?,?,?,?,?,?)',(ident,digest,title,text,kind,source,now,now))
            self.db.executemany('INSERT INTO payloads VALUES(?,?,?)',[(ident,m,b) for m,b in payloads.items()])
            self.db.execute('''DELETE FROM items WHERE id IN (SELECT id FROM items WHERE id NOT IN
              (SELECT item_id FROM membership) ORDER BY updated DESC LIMIT -1 OFFSET ?)''',(self.setting('historyLimit',1000),))
            return ident

    def rows(self, query='', board='', kind='', source='', days=0):
        clauses=[];args=[]
        if query:
            clauses.append("(instr(lower(text),lower(?))>0 OR instr(lower(title),lower(?))>0)");args += [query,query]
        if board=='__pinned__':clauses.append('id IN (SELECT item_id FROM membership)')
        elif board: clauses.append('id IN (SELECT item_id FROM membership WHERE board_id=?)');args.append(board)
        if kind:
            kinds=kind.split(',');clauses.append('kind IN ('+','.join('?' for _ in kinds)+')');args.extend(kinds)
        if source:clauses.append('source=?');args.append(source)
        if days:clauses.append('updated>=?');args.append(time.time()-int(days)*86400)
        sql='SELECT *, EXISTS(SELECT 1 FROM membership WHERE item_id=items.id) AS pinned FROM items'
        if clauses: sql+=' WHERE '+' AND '.join(clauses)
        rows=[dict(r) for r in self.db.execute(sql+' ORDER BY updated DESC LIMIT 300',args)]
        for row in rows:row['boardIDs']=[r[0] for r in self.db.execute('SELECT board_id FROM membership WHERE item_id=?',(row['id'],))]
        return rows

    def payloads(self, ident): return {r['mime']:bytes(r['data']) for r in self.db.execute('SELECT mime,data FROM payloads WHERE item_id=?',(ident,))}
    def delete(self, ident):
        with self.db: self.db.execute('DELETE FROM items WHERE id=?',(ident,))
    def pin(self, ident, board='favorites'):
        with self.db:
            exists=self.db.execute('SELECT 1 FROM membership WHERE item_id=? AND board_id=?',(ident,board)).fetchone()
            self.db.execute('DELETE FROM membership WHERE item_id=? AND board_id=?' if exists else 'INSERT INTO membership VALUES(?,?)',(ident,board))
    def boards(self):return [dict(r) for r in self.db.execute('SELECT * FROM boards ORDER BY position')]
    def sources(self):return [r[0] for r in self.db.execute("SELECT DISTINCT source FROM items ORDER BY source COLLATE NOCASE")]
    def update_board(self, ident, name, color):
        name=name.strip()[:60]
        if not name or not re.fullmatch(r'#[0-9a-fA-F]{6}',color):raise ValueError('请输入名称并选择有效颜色')
        with self.db:self.db.execute('UPDATE boards SET name=?,color=? WHERE id=?',(name,color,ident))
    def delete_board(self, ident):
        if ident=='favorites':raise ValueError('默认收藏分组不能删除')
        with self.db:self.db.execute('DELETE FROM boards WHERE id=?',(ident,))
    def clear_unpinned(self):
        with self.db:self.db.execute('DELETE FROM items WHERE id NOT IN (SELECT item_id FROM membership)')
    def add_board(self, name, color='#3576ed'):
        name=name.strip()[:60]
        if not name:return
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):raise ValueError('无效颜色')
        ident=str(uuid.uuid4())
        with self.db:self.db.execute('INSERT INTO boards VALUES(?,?,?,?)',(ident,name,color,len(self.boards())))
        return ident

    def editable_item(self, ident):
        row=self.db.execute('SELECT id,title,text,kind FROM items WHERE id=?',(ident,)).fetchone()
        if not row:raise ValueError('记录已不存在')
        if row['kind'] not in ('text','link','richText','color'):raise ValueError('目前仅支持编辑文本、链接、颜色与富文本记录')
        return dict(row)
    def edit_text(self, ident, title, text):
        original=self.editable_item(ident)
        payload=text.encode('utf-8')
        if len(payload)>MAX_PAYLOAD:raise ValueError('文本超过 16 MB 限制')
        payloads={'text/plain;charset=utf-8':payload}
        title=title.strip()[:120] or (text.strip().splitlines() or ['空文本'])[0][:120]
        if text==original['text']:
            with self.db:self.db.execute('UPDATE items SET title=?,updated=? WHERE id=?',(title,time.time(),ident))
            return
        with self.db:
            self.db.execute('UPDATE items SET title=?,text=?,kind=?,digest=?,updated=? WHERE id=?',
                (title,text,kind_of(payloads),fingerprint(payloads),time.time(),ident))
            # HTML/RTF must never retain the old content after a plain-text edit.
            self.db.execute('DELETE FROM payloads WHERE item_id=?',(ident,))
            self.db.execute('INSERT INTO payloads VALUES(?,?,?)',(ident,'text/plain;charset=utf-8',payload))

    def export_archive(self, path):
        items=[]
        for r in self.db.execute('SELECT * FROM items ORDER BY created'):
            boards=[b[0] for b in self.db.execute('SELECT board_id FROM membership WHERE item_id=?',(r['id'],))]
            items.append(dict(id=r['id'],title=r['title'],kind=r['kind'],plainText=r['text'],sourceName=r['source'],
                 createdAt=r['created']-978307200,updatedAt=r['updated']-978307200,
                 payloads={m:base64.b64encode(b).decode() for m,b in self.payloads(r['id']).items()},pinboardIDs=boards,isDeleted=False))
        data={'format':'pasto-linux-1','items':items,'pinboards':[dict(id=b['id'],name=b['name'],colorHex=b['color'],sortOrder=b['position']) for b in self.boards()]}
        path=Path(path);temp=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
        try:
            with open(temp,'x',encoding='utf-8') as f:
                os.chmod(temp,0o600);json.dump(data,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(temp,path)
        finally: temp.unlink(missing_ok=True)

    def import_archive(self, path):
        path=Path(path)
        if path.stat().st_size>256*1024*1024:raise ValueError('归档超过 256MB，请分批导入')
        data=json.loads(path.read_text()); items=data.get('items');boards=data.get('pinboards',[])
        if not isinstance(items,list) or not isinstance(boards,list):raise ValueError('不是 Pasto JSON 归档')
        count=0
        with self.db:
            for b in boards:
                self.db.execute('INSERT OR IGNORE INTO boards VALUES(?,?,?,?)',(str(b['id']),str(b['name']),str(b.get('colorHex','#3576ed')),int(b.get('sortOrder',0))))
            for item in items:
                if item.get('isDeleted'):continue
                ident=str(item['id'])
                if self.db.execute('SELECT 1 FROM items WHERE id=?',(ident,)).fetchone():continue
                payloads={}
                for mime,value in item.get('payloads',{}).items():
                    if len(value)>MAX_PAYLOAD*4//3+8:raise ValueError('单条数据过大')
                    payloads[MAC_TYPES.get(mime,mime)]=base64.b64decode(value,validate=True)
                text=item.get('plainText') or plain(payloads)
                if text and not any(m.startswith('text/plain') for m in payloads):payloads['text/plain;charset=utf-8']=text.encode()
                if sum(map(len,payloads.values()))>MAX_PAYLOAD*2:raise ValueError('单条数据过大')
                created=float(item.get('createdAt',time.time()-978307200))+978307200
                updated=float(item.get('updatedAt',created-978307200))+978307200
                self.db.execute('INSERT INTO items VALUES(?,?,?,?,?,?,?,?)',(ident,fingerprint(payloads),str(item.get('title') or text[:120]),text,str(item.get('kind','text')),str(item.get('sourceName','macOS')),created,updated))
                self.db.executemany('INSERT INTO payloads VALUES(?,?,?)',[(ident,m,b) for m,b in payloads.items()])
                for bid in item.get('pinboardIDs',[]):
                    if self.db.execute('SELECT 1 FROM boards WHERE id=?',(bid,)).fetchone():self.db.execute('INSERT OR IGNORE INTO membership VALUES(?,?)',(ident,bid))
                count+=1
        return count
