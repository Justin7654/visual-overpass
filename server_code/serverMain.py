import anvil.users
import anvil.tables as tables
from anvil.tables import app_tables
import anvil.server
import time
from . import compression

@anvil.server.callable(require_user=True)
def getUserRulesets():
  currentUser = anvil.users.get_user()
  return app_tables.user_rulesets.search(
    tables.order_by("date", ascending=False),
    user = currentUser
  )
  

@anvil.server.callable(require_user=True)
def saveRuleset(name, structure, topLayerIncludes):
  from datetime import datetime
  #Modify input data
  if name == "":
    name = "Unnamed Ruleset"
  name = getSafeRulesetName(name)
  structure = compression.compress_dict(structure)
  #Get new data
  user = anvil.users.get_user()
  date = datetime.now()
  #Uploud
  app_tables.user_rulesets.add_row(
    user=user,
    date=date,
    name=name,
    savedStructure=structure,
    topLayerIncludeTypes=topLayerIncludes
  )

@anvil.server.callable(require_user=True)
def updateRuleset(row, name, structure, topLayerIncludes):  
  #row = app_tables.user_rulesets.get_by_id(rowID)
  row["name"] = name
  row["savedStructure"] = compression.compress_dict(structure)
  row["topLayerIncludeTypes"] = topLayerIncludes
  

@anvil.server.callable(require_user=True)
def deleteRuleset(ruleset):
  ruleset.delete()

@anvil.server.callable
def runQuary(quaryText, outMode, user):
  user = anvil.users.get_user()
  task = anvil.server.launch_background_task("runQuaryTask", quaryText, outMode, user)
  return task

@anvil.server.callable
def cancelQuary(task):
  task.kill()

@anvil.server.background_task()
def runQuaryTask(quaryText, outMode, user):
  try:
    import overpass
    import json

    # Debugging when JSON fails
    _orig_loads = json.loads

    def safe_loads(s, *args, **kwargs):
        try:
            return _orig_loads(s, *args, strict=False, **kwargs)
        except json.JSONDecodeError as e:
            print(f"JSON Error: {e}")
            print("Around error:", repr(s[max(0, e.pos - 100):e.pos + 100]))
            print("End of response:", repr(s[-300:]))
            raise

    overpass.api.json.loads = safe_loads


    quaryText += f'out {outMode};'
    print("Final queryText vlaue before handing to overpass library: "+quaryText)
    api = overpass.API(user_agent="VisualOverpassAnvilApp/1.0 (justinolsen2007@gmail.com)", timeout=999, debug=True)
    response = api.get(quaryText, verbosity=outMode, responseformat="json", build=False)
    return uploudQueryDataOutput(response, user)
  except Exception as err:
    raise Exception(type(err).__name__ + ": "+str(err))

@anvil.server.callable()
def uploudQueryDataOutput(response, user):
  contentFile = compression.compress_dict(response) #anvil.BlobMedia("application/json", encode_dict_to_byte(response))
  size = len(contentFile.get_bytes())/1_000_000
  newRow = app_tables.data_output.add_row(data=contentFile, user=user, size=size)
  return newRow.get_id()
  

@anvil.server.callable
def getDataOutput(row_id):
  row = app_tables.data_output.get_by_id(row_id)
  if row and row['user'] == anvil.users.get_user():
    print("(getDataOutput) Found row and it is owned by the user")
    newFile = anvil.BlobMedia("application/json", compression.decompress_to_bytes(row['data']))
    print("(GetDataOutput) Decompressed and packaged into application")
    #row.delete()
    return newFile

@anvil.server.callable
def generateGeoJson(data):
  import osm2geojson
  print("Decoding data")
  data = compression.decode_byte_to_dict(data.get_bytes())
  print("Converting to GeoJSON")
  try:
    result = osm2geojson.json2geojson(data, log_level='ERROR')
    print("Packaging to BlobMedia")
    return anvil.BlobMedia("application/geo+json", compression.encode_dict_to_byte(result))
  except KeyError:
    #KeyError: 'lon' at /home/anvil/.env/lib/python3.10/site-packages/osm2geojson/main.py, line 186
    # ^ This means the json doesn't contain location data
    return None

@anvil.server.callable
def generateKmlMediafromGeoJson(geojson, filename):
  from geo2kml import to_kml
  geojson = compression.decode_byte_to_dict(geojson.get_bytes())
  data = to_kml(geojson)
  return anvil.BlobMedia("application/vnd.google-earth.kml+xml", data.encode(), name=filename)

@anvil.server.callable
def renew_session(): #Cliant can call this every once in a while to prevent the session from expiring
  return True

def getSafeRulesetName(name):
  def nameFree(name): return all([x["name"] != name for x in existingRulesets])
  def getNewName(num): return name+f' ({num})'
  existingRulesets = getUserRulesets()
  if not nameFree(name):
    num = 1
    while not nameFree(getNewName(num)):
      num += 1
    return getNewName(num)
  else:
    return name