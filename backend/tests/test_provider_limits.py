import asyncio
from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from app.database.migrate import migrate
from unittest.mock import patch
from app.services.provider_limits import RateLimitedProvider

class ProviderError(Exception): pass
class Provider:
 async def generate(self,**kwargs): return 'ok'
class ProviderLimitTests(TestCase):
 def test_limit_is_shared_and_expires(self):
  provider=RateLimitedProvider(Provider(),ProviderError,limit=2)
  with patch('app.services.provider_limits.time.monotonic',return_value=10):
   self.assertEqual(asyncio.run(provider.generate()),'ok'); self.assertEqual(asyncio.run(provider.generate()),'ok')
   with self.assertRaises(ProviderError): asyncio.run(provider.generate())
  with patch('app.services.provider_limits.time.monotonic',return_value=71): self.assertEqual(asyncio.run(provider.generate()),'ok')

 def test_limit_is_shared_between_instances_and_transactions_finish_before_provider(self):
  with TemporaryDirectory() as root:
   db=Path(root)/'rate.db'; migrate(db)
   left=RateLimitedProvider(Provider(),ProviderError,limit=2); right=RateLimitedProvider(Provider(),ProviderError,limit=2)
   left.bind_database(db); right.bind_database(db)
   def run(provider):
    try: return asyncio.run(provider.generate())
    except ProviderError: return 'limited'
   with ThreadPoolExecutor(max_workers=4) as pool:
    results=list(pool.map(run,[left,right,left,right]))
   self.assertEqual(results.count('ok'),2); self.assertEqual(results.count('limited'),2)
