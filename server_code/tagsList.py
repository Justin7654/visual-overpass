import anvil.server
from anvil.tables import app_tables
from datetime import datetime, timedelta, timezone
from . import compression


@anvil.server.callable
def getKeyList():  
  # Get the cache record
  currentCache = app_tables.taginfo_keys_cache.get(active=True)
  
  # Check if the cache is expired
  if currentCache is not None and not isCacheExpired(currentCache, 1):
    # Return the row
    print("Using cache")
    cached_keys_media = currentCache['data']
    cached_keys = compression.decompress_dict(cached_keys_media)
    return cached_keys
  else:
    # Cache is expired
    print("Cache is expired")    
    import taginfo
    print("Querying taginfo...")
    page1 = taginfo.query.get_page_of_all_keys_with_wiki_page(1)
    page2 = taginfo.query.get_page_of_all_keys_with_wiki_page(2)
    page3 = taginfo.query.get_page_of_all_keys_with_wiki_page(3)
    print("Got query results")
    keys = page1+page2+page3
    keys = [item['key'] for item in keys if 'key' in item]
    print("Updating cache records")
    if currentCache is None:
      app_tables.taginfo_keys_cache.add_row(timestamp=datetime.now(), data=compression.compress_dict(keys), active=True)
    else:
      currentCache['data'] = compression.compress_dict(keys);
      currentCache['timestamp'] = datetime.now()
    print("Cache updated. Returning results")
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
  cacheAge = datetime.now(timezone.utc) - record["timestamp"]
  print("Cache age: ",cacheAge)
  return cacheAge >= timedelta(minutes=5)
  #return cacheAge >= timedelta(days=expireDays)
