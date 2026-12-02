from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from app.backup import copy_database
from app.database.connection import initialize_database, connect
from app.database.migrate import migrate

class BackupTests(TestCase):
 def test_backup_restore_and_overwrite_protection(self):
  with TemporaryDirectory() as root:
   source=Path(root)/'original.db'; snapshot=Path(root)/'backup.db'; restored=Path(root)/'restored.db'
   initialize_database(source); migrate(source)
   with connect(source,write=True) as db: db.execute("INSERT INTO guest_sessions(token_hash,expires_at) VALUES ('hash',123)")
   copy_database(source,snapshot); copy_database(snapshot,restored)
   with connect(restored) as db: self.assertEqual(db.execute('SELECT count(*) FROM guest_sessions').fetchone()[0],1)
   with self.assertRaises(FileExistsError): copy_database(source,restored)
   with self.assertRaises(ValueError): copy_database(source,source)
