import unittest, rescue as r
from unittest.mock import patch
class Tests(unittest.TestCase):
 def test_lost(self):
  c=r.start(dict(awb='A',brand='B',reason_code='CUSTOMER_REFUSED',customer={},address={}),'key')
  with patch.object(r,'api',side_effect=[TimeoutError(),dict(status='RTO')]) as m:
   r.turn(c,'Cancel it')
   assert not m.called
   r.turn(c,'yes')
   r.turn(c,'yes')
   assert c['state']=='Resolved' and m.call_count==2
