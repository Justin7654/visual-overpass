# This module handles retreival of the tag autocompetion
import anvil.server
from anvil_extras.non_blocking import call_async
from anvil_extras.non_blocking import defer

keyList = {}
valueLists = {}

tryGetKeyListBackoff = 1
def tryGetKeyList():
  if len(keyList) > 0:
    return print("Attempt to get key list when its already loaded!")
  
  #Handlers
  def _ResultHandler(result):
    global keyList
    global tryGetKeyListBackoff
    keyList = result
    tryGetKeyListBackoff = 1
    print("Got keylist")
    
  def _ErrorHandler(err):
    global tryGetKeyListBackoff
    print("Error getting key list! ",err)
    defer(tryGetKeyList, tryGetKeyListBackoff)
    tryGetKeyListBackoff *= 2
    
  #Call the server function with non blocking
  call_async("getKeyList").on_result(_ResultHandler, _ErrorHandler)

def keyListLoaded():
  return len(keyList) > 0

def getKeyList():
  return keyList

def getValueList(key):
  try:
    if key not in keyList:
      print(f'Not requesting values since key "{key}" is not in keylist')
      return
    if valueLists.get(key) is None:
      try:
        valueLists[key] = anvil.server.call_s("getValueListForKey", key)
      except anvil.server.RuntimeUnavailableError as err:
        print("Failed to get autocomplete values for key. ",type(err),":",str(err))
        return []
    return valueLists[key]
  except anvil.server.ExecutionTerminatedError as err:
    print("Error getting value list!",err)

#Need to put inside a try statement or else designer wont work in forms where this is imported
if len(keyList) == 0:
  try:
    tryGetKeyList()
    #keyList = anvil.server.call_s("getKeyList")
  except anvil.server.SessionExpiredError:
    pass