from anvil.tables import app_tables

print("Starting cache cleanup task")
  
# Loop through every cached value
cleaned = 0
for row in app_tables.taginfo_values_cache.search():
  print(row['keyName']+"...cleaned")
  row.delete()
  cleaned += 1
print("taginfo_values_cache cleanup complete. Cleaned "+str(cleaned)+" records")