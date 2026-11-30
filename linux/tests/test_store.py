import base64,json,tempfile,unittest
from pathlib import Path
from pasto.store import Store
class StoreTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name)
 def tearDown(self):self.store.db.close();self.tmp.cleanup()
 def test_multiformat_dedup_search_and_reopen(self):
  p={'text/plain;charset=utf-8':'你好 Pasto'.encode(),'text/html':b'<b>Pasto</b>'}
  ident=self.store.capture(p);self.assertEqual(ident,self.store.capture(p));self.assertEqual(len(self.store.rows()),1)
  self.assertEqual(self.store.rows('你好')[0]['kind'],'richText');self.assertEqual(self.store.payloads(ident),p)
  self.store.db.close();self.store=Store(self.tmp.name);self.assertEqual(self.store.payloads(ident),p)
 def test_pinned_items_survive_retention_and_delete_cascades(self):
  self.store.set_setting('historyLimit',2);ident=self.store.capture({'text/plain':b'pinned'});self.store.pin(ident)
  for i in range(5):self.store.capture({'text/plain':str(i).encode()})
  self.assertEqual(len(self.store.rows()),3);self.assertEqual(len(self.store.rows(board='favorites')),1)
  self.store.delete(ident);self.assertFalse(self.store.payloads(ident));self.assertFalse(self.store.rows(board='favorites'))
 def test_mac_import_roundtrip_and_idempotence(self):
  path=Path(self.tmp.name)/'mac.json';path.write_text(json.dumps({'pinboards':[{'id':'b','name':'实用','colorHex':'#123456','sortOrder':1}], 'items':[{'id':'x','kind':'text','title':'旧记录','plainText':'你好','payloads':{'public.utf8-plain-text':base64.b64encode('你好'.encode()).decode()},'pinboardIDs':['b'],'createdAt':100,'updatedAt':200}]}))
  self.assertEqual(self.store.import_archive(path),1);self.assertEqual(self.store.import_archive(path),0)
  self.assertEqual(self.store.rows(board='b')[0]['created'],978307300)
  self.assertEqual(self.store.payloads('x')['text/plain;charset=utf-8'],'你好'.encode())
  self.store.export_archive(Path(self.tmp.name)/'export.json')
  other=Store(Path(self.tmp.name)/'other');self.assertEqual(other.import_archive(Path(self.tmp.name)/'export.json'),1);other.db.close()
 def test_invalid_archive_rolls_back_everything(self):
  path=Path(self.tmp.name)/'bad.json';path.write_text(json.dumps({'pinboards':[{'id':'b','name':'bad'}],'items':[{'id':'valid','payloads':{'text/plain':'eA=='}},{'id':'bad','payloads':{'text/plain':'not base64!'}}]}))
  with self.assertRaises(ValueError):self.store.import_archive(path)
  self.assertEqual(self.store.rows(),[]);self.assertEqual(len(self.store.boards()),1)
 def test_literal_search_and_files(self):
  ident=self.store.capture({'text/uri-list':b'file:///tmp/a%20b.txt\r\n'})
  self.assertEqual(self.store.rows()[0]['kind'],'files');self.assertEqual(self.store.rows('%')[0]['id'],ident)
if __name__=='__main__':unittest.main()

class OrganizationTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name)
 def tearDown(self):self.store.db.close();self.tmp.cleanup()
 def test_combined_filters_and_multiple_pinboards(self):
  first=self.store.capture({'text/plain':b'alpha'},'Editor')
  second=self.store.capture({'text/plain':b'https://example.com'},'Browser')
  third=self.store.capture({'text/plain':b'#aabbcc'},'Editor')
  board=self.store.add_board('Work','#22b985');self.store.pin(first,board);self.store.pin(first)
  self.assertEqual(set(self.store.rows(board='__pinned__')[0]['boardIDs']),{board,'favorites'})
  self.assertEqual([r['id'] for r in self.store.rows(kind='text,color',source='Editor',days=1)], [third,first])
  self.assertEqual([r['id'] for r in self.store.rows('alpha',board,'text','Editor',1)],[first])
  with self.store.db:self.store.db.execute('UPDATE items SET updated=0 WHERE id=?',(first,))
  self.assertEqual(self.store.rows(board=board,days=1),[])
  self.store.pin(first,board);self.assertEqual(self.store.rows(board=board),[])
  self.assertEqual(len(self.store.rows(board='favorites')),1)
 def test_delete_board_and_clear_history_preserve_other_pins(self):
  item=self.store.capture({'text/plain':b'keep'});other=self.store.capture({'text/plain':b'remove'})
  board=self.store.add_board('Work');self.store.pin(item,board);self.store.pin(item)
  self.store.update_board(board,'Office','#9966cc');self.assertEqual(self.store.boards()[1]['name'],'Office')
  self.store.delete_board(board);self.assertEqual(len(self.store.rows()),2)
  self.assertEqual(self.store.rows(board='favorites')[0]['id'],item)
  self.store.clear_unpinned();self.assertEqual([r['id'] for r in self.store.rows()],[item]);self.assertFalse(self.store.payloads(other))
  with self.assertRaises(ValueError):self.store.delete_board('favorites')

class EditTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name)
 def tearDown(self):self.store.db.close();self.tmp.cleanup()
 def test_edit_full_text_replaces_stale_rich_formats_preserving_pins(self):
  ident=self.store.capture({'text/plain':b'old','text/html':b'<b>old</b>','application/rtf':b'old rtf'})
  self.store.pin(ident);before=self.store.rows()[0]['created'];text='新的正文\n'+'x'*5000
  self.store.edit_text(ident,'新标题',text)
  item=self.store.editable_item(ident);self.assertEqual(item['text'],text);self.assertEqual(item['title'],'新标题')
  self.assertEqual(self.store.payloads(ident),{'text/plain;charset=utf-8':text.encode()})
  row=self.store.rows(board='favorites')[0];self.assertEqual(row['created'],before);self.assertEqual(row['id'],ident)
  self.assertEqual(self.store.capture({'text/plain;charset=utf-8':text.encode()}),ident)
 def test_title_only_keeps_rich_payload_and_unsupported_edit_is_atomic(self):
  payloads={'text/plain':b'keep','text/html':b'<b>keep</b>'};ident=self.store.capture(payloads)
  self.store.edit_text(ident,'renamed','keep');self.assertEqual(self.store.payloads(ident),payloads)
  image=self.store.capture({'image/png':b'png'})
  with self.assertRaises(ValueError):self.store.edit_text(image,'bad','bad')
  self.assertEqual(self.store.payloads(image),{'image/png':b'png'})
 def test_edit_reclassifies_and_persists(self):
  ident=self.store.capture({'text/plain':b'plain'});self.store.edit_text(ident,'','https://example.com')
  self.assertEqual(self.store.rows(kind='link')[0]['id'],ident)
  self.store.db.close();self.store=Store(self.tmp.name);self.assertEqual(self.store.editable_item(ident)['text'],'https://example.com')
