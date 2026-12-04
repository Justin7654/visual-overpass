from ._anvil_designer import RunRulesetTemplate
from .OutModeSelector import OutModeSelector
from .AreaSelector import AreaSelector
from anvil import *
import m3.components as m3
import anvil.server
import anvil.users
import time
import json
from .. import ruleParser
from anvil_extras import non_blocking
import traceback
import re


class RunRuleset(RunRulesetTemplate):
  def __init__(self, structure={}, topIncludes={"node":True,"way":True,"relation":True}, **properties):
    # Set Form properties and Data Bindings.
    self.init_components(**properties)

    # Any code you write here will run before the form opens.
    self.progress = []
    self.progressStartTime = time.time()
    self.dots = 0
    self.structure = structure
    self.topIncludes = topIncludes
    self.outputOptions = {"mode":"body","recurse_down":True}
    self.searchAreaItems = {"mode":"global", "locationName":"","mapBounds":""}

  def form_show(self, **event_args):
    #Get the output mode
    self.loading.visible = False

    # Show the options for the query
    self.show_output_options()
    self.show_area_selector()

    # Start the query
    self.start_run()

  def show_output_options(self):
    promptForm = OutModeSelector(item=self.outputOptions)
    chooseDefault = alert(content=promptForm, large=True, dismissible=False, buttons=[("Select",False),("Choose for me",True)])
    if chooseDefault:
      self.outputOptions = {"mode":"body","recurse_down":True}

  def show_area_selector(self):
    promptForm = AreaSelector(item=self.searchAreaItems)
    alert(content=promptForm, large=True, dismissible=False, buttons=[("Continue")])
  
  def start_run(self):
    #Start processing

    # Setup stage
    self.loading.visible = True
    self.progressStartTime = time.time()
    self.dots = 0
    self.abort.text = "Abort"
    self.retry_button.visible = False
    self.progressDots.interval = 0.3
    self.clearProgress()
    
    #Decompress structure if needed
    if str(type(self.structure)) == "<class 'anvil.LazyMedia'>":
      self.addProgress("Decompressing")
      try:
        self.structure = anvil.server.call("decompress_dict", self.structure)
      except anvil.server.RuntimeUnavailableError as err:
        return self.start_error("RuntimeUnavailableError: "+str(err))
      self.appendLastProgress("... done")

    # Parse the structure
    print("------------- PARSING STRUCTURE ----------------")
    self.addProgress("Parsing structure")
    #Add a rescurse statement at the end to get nodes inside ways and then the out mode
    parsed =  ruleParser.parse(self.structure, self.topIncludes, [])
    self.appendLastProgress('... done')
    print("Parse final result:", parsed, sep="\n")
    #Modify the parsed string to include a recurse down if selected
    if self.outputOptions["recurse_down"]:
      parsed += '(._;>;);'
    if self.searchAreaItems["mode"] == "bbox":
      parsed = f'[out:json][bbox:{self.searchAreaItems["mapBounds"]}];'+parsed
    elif self.searchAreaItems["mode"] == "location":
      print("Location mode")
    else:
      parsed = '[out:json];'+parsed
    print("-------------- STARTING QUARY -----------------")
    print("Sending:\n"+str(parsed))
    self.addProgress("Connecting to server")

    try:
      with anvil.server.no_loading_indicator:
        self.task = anvil.server.call("runQuary", parsed, self.outputOptions["mode"], anvil.users.get_user())
    except anvil.server.RuntimeUnavailableError as err:
      return self.start_error(str(err))
    
    #Set up the timer to repeatedly check if its done
    self.appendLastProgress("... done")
    self.addProgress("Waiting for Overpass API")
    self.recheckTask.interval = 0.5
  
  def onTaskSuccess(self, resultLocation):
    try:
      self.appendLastProgress("... done")
      self.addProgress("Receiving data")
      self.resultFile = anvil.server.call_s("getDataOutput", resultLocation)
      try:
        self.result = self.parse_file(self.resultFile)
      except Exception as err:
        traceback.print_exception(err)
        return self.start_error(type(err).__name__+": "+str(err))
      
      # Check for errors in the result
      if self.result is None:
        return self.start_error("Error: Parsed JSON file is empty")
      if self.result.get("remark") is not None:
        return self.start_error(self.result["remark"])
      self.appendLastProgress("... done")
      self.addProgress("Processing results")
      #Generate geoJSON
      self.geojsonFile = anvil.server.call_s('generateGeoJson', self.resultFile)
      print("Received geojson")
      if self.geojsonFile is not None:
        self.geojson = self.parse_file(self.geojsonFile)
      else:
        self.geojson = None
      open_form("RulesetResult", json=self.result, geojson=self.geojson, jsonMedia=self.resultFile, geojsonMedia=self.geojsonFile)
    except Exception as err:
      traceback.print_exception(err)
      return self.start_error(type(err).__name__ + ": "+str(err))

  def onTaskFail(self):
    self.start_error(self.errMessage)
    #self.addProgress("Attempting alternate method") #Use users browser to send request
  
  def addProgress(self, text):
    # Add how long it took for the last one to complete
    if self.progressStartTime is not None and len(self.progress) > 0:
      totalSec = (time.time() - self.progressStartTime)
      totatMs = totalSec*1000
      if totalSec < 1 and False:
        self.progress[-1] += f' ({totatMs:.0f}ms)'
      else:
        self.progress[-1] += f' ({totalSec:.2f}s)'
    
    # Append this
    self.progress.append(text)
    self.progressText.text = "\n".join(self.progress)

    # Start this timer
    self.progressStartTime = time.time()
  def appendLastProgress(self, text, appendTime=True):
    self.progress[-1] += text
    self.progressText.text = "\n".join(self.progress)
  def editLastProgress(self, text):
    self.progress[-1] = text
    self.progressText.text = "\n".join(self.progress)
  def clearProgress(self):
    self.progress = []
    self.progressText.text = ""

  def recheckTask_tick(self, **event_args):
    if self.task is None:
      return
    task = self.task

    #Check if offline. if we are, stop it
    try:
      task.is_running()
    except anvil.server.AppOfflineError:
      return self.start_error("Connection Lost")
    
    if not task.is_running():
      self.recheckTask.interval = 0
      state = task.get_termination_status()
      print("Finish state:",state)
      if state == "completed":
        return self.onTaskSuccess(task.get_return_value())
      elif state == "failed":
        try:
          task.get_error()
        except Exception as err:
          msg = str(err)
          Notification("A "+msg+" error occured: "+msg,title="error",style="warning",timeout=15).show()
          self.errMessage = msg
          print(msg)
      elif state == "killed":
        Notification("Quary task was killed",title="error",style="warning",timeout=4).show()
        self.errMessage = "Quary task was killed"
      elif state == "missing":
        Notification("Quary task went missing. This is most likely caused by an outage with our hosting provider",title="missing",timeout=4).show()
        self.errMessage = "Quary task went missing"
      self.onTaskFail()

  def progressDots_tick(self, **event_args):
    """This method is called Every [interval] seconds. Does not trigger if [interval] is 0."""
    #Loop dot amount
    self.dots += 1
    if self.dots >= 4:
      self.dots = 1
    #Create a string with the amount of dots, and append it to the current progress text
    #Dont change self.progress
    dotsToAppend = "."*self.dots
    self.progressText.text = "\n".join(self.progress) + dotsToAppend

  def abort_click(self, **event_args):
    confirmed = confirm("Are you sure you would like to abort this quary?")
    if confirmed:
      #Cancel the background task if needed
      if hasattr(self, "task") and self.task is not None and self.task.is_running():
        print("Cancelling background task")
        anvil.server.call("cancelQuary", self.task)
      print("Exiting")
      self.recheckTask.interval = 0
      self.progressDots.interval = 0
      open_form("Home")

  def start_error(self, errorText="error"):
    print("Error:",errorText)
    self.appendLastProgress("... "+errorText)
    self.progressDots.interval = 0
    self.loading.visible = False
    self.abort.text = "Exit"
    self.retry_button.visible = True

  def parse_file(self, file):
    # Possible errors:
    # - AttributeError: When the file isn't a file and doesn't have get_bytes
    # - json.JSONDecodeError: When the JSON is wrong
    decoded_json_text = file.get_bytes().decode('utf-8')
    # Clean the text from characters which will cause it to error
    # Remove ASCII control characters (0x00–0x1F) before parsing
    #cleaned_text = re.sub(r'[\x00-\x1f]+', '', decoded_json_text)
    return json.loads(decoded_json_text)

  @handle("retry_button", "click")
  def retry_button_click(self, **event_args):
    self.start_run()
