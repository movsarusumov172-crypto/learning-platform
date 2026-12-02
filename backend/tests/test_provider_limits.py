import asyncio
from unittest import TestCase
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
