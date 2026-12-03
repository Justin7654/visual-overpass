import anvil.server
from anvil.tables import app_tables
from datetime import datetime, timedelta


@anvil.server.callable
def getKeyList():
  # Get the cache record
  currentCache = app_tables.taginfo_keys_cache.get(active=True);
  
  # Check if the cache is expired
  if not isCacheExpired(currentCache, 1):
    # Return the row
    
  
  import taginfo
  print("Querying taginfo...")
  page1 = taginfo.query.get_page_of_all_keys_with_wiki_page(1)
  page2 = taginfo.query.get_page_of_all_keys_with_wiki_page(2)
  print("Got query results")
  keys = page1+page2
  keys = [item['key'] for item in keys if 'key' in item]
  print("Returned query results")
  return keys

@anvil.server.callable
def getValueListForKey(key):
  import taginfo
  MIN_COUNT = 1000
  MAX_AMOUNT = 50
  
  page1 = taginfo.query.get_page_of_key_values(key, 1)
  values = [item['value'] for item in page1[:MAX_AMOUNT] if 'value' in item and item['count'] > MIN_COUNT]  
  return values  

def isCacheExpired(record, expireDays):
  return datetime.now() - record["timestamp"] >= timedelta(days=expireDays)
