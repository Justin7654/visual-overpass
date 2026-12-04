import anvil.server
from anvil.tables import app_tables
from datetime import datetime, timedelta, timezone
import time
from . import compression

KEY_CACHE_AGE = 10
VALUE_CACHE_AGE = 30

@anvil.server.callable
def getKeyList():  
  # Get the cache record
  currentCache = app_tables.taginfo_keys_cache.get(active=True)
  
  # Check if the cache is expired
  if currentCache is not None and not isCacheExpired(currentCache, KEY_CACHE_AGE):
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
      currentCache['data'] = compression.compress_dict(keys)
      currentCache['timestamp'] = datetime.now()
    print("Cache updated. Starting cacheCleanup task and returning results")
    anvil.server.launch_background_task("cleanupCache") #Only doing it when this cache gets invalid (10 days) is a good way to schedule it
    return keys

@anvil.server.callable
def getValueListForKey(key):
  # Check if it is in the cache
  foundCache = app_tables.taginfo_values_cache.get(keyName=key)

  # Check if its not expired
  if foundCache is not None and not isCacheExpired(foundCache, VALUE_CACHE_AGE):
    # Use the cache instead
    print("getValueListForKey: returning cached list")
    return compression.decompress_dict(foundCache['data'])

  # Otherwise, query taginfo
  print("getValueListForKey: returning fresh result")
  import taginfo
  MIN_COUNT = 1000
  MAX_AMOUNT = 50
  
  page1 = taginfo.query.get_page_of_key_values(key, 1)
  values = [item['value'] for item in page1[:MAX_AMOUNT] if 'value' in item and item['count'] > MIN_COUNT]

  # Update the cache
  compressedValues = compression.compress_dict(values, level=20)
  if foundCache is None:
    print("getValueListForKey: added new cache record")
    app_tables.taginfo_values_cache.add_row(
      timestamp=datetime.now(),
      keyName=key,
      data=compressedValues
    )
  else:
    print("getValueListForKey: updated existing cache record")
    foundCache['timestamp'] = datetime.now()
    foundCache['data'] = compressedValues
  
  return values  

def isCacheExpired(record, expireDays):
  cacheAge = datetime.now(timezone.utc) - record["timestamp"]
  print("Cache age: "+str(cacheAge))
  return cacheAge >= timedelta(days=expireDays)

@anvil.server.background_task()
def cleanupCache():
  print("Starting cache cleanup task")
  
  # Loop through every cached value
  cleaned = 0
  kept = 0
  for row in app_tables.taginfo_values_cache.search():
    if isCacheExpired(row, VALUE_CACHE_AGE):
      print(row['keyName']+"...cleaned")
      row.delete()
      cleaned += 1
    else:
      print(row['keyName']+"...ok")
      kept += 1
  print("taginfo_values_cache cleanup complete. Cleaned "+str(cleaned)+" records and kept "+str(kept))
