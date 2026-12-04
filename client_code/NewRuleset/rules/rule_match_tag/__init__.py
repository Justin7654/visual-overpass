from ._anvil_designer import rule_match_tagTemplate
from anvil import *
import m3.components as m3
import anvil.server
from .... import tagsManager
from anvil_extras.non_blocking import defer


class rule_match_tag(rule_match_tagTemplate):
  def __init__(self, lastTag=False, **properties):
    # Set Form properties and Data Bindings.
    self.init_components(**properties)
    
    self.keySuggestionsLoaded = False
    if tagsManager.keyListLoaded():
      self.keySuggestionsLoaded = True
      self.key.suggestions = tagsManager.getKeyList()
    self.tag = {
      "type": "Match Tag",
      "key": "",
      "value": "",
      "not": False,
    }
    if lastTag:
      self.key.text = lastTag["key"]
      self.value.text = lastTag["value"]
      self.notSwitch.checked = lastTag["not"]
      defer(self.key_change, 3) #Updates key suggestions
      self.value_change()
      self.notSwitch_change()
      defer(self.key_lost_focus, 4) #Updates value suggestions
    # Any code you write here will run before the form opens.

  def key_change(self, **event_args):
    """This method is called when the text in this text box is edited"""
    self.key.text = self.key.text.lstrip()
    self.tag["key"] = self.key.text
    if tagsManager.keyListLoaded():
      self.keySuggestionsLoaded = True
      self.key.suggestions = tagsManager.getKeyList()

  def value_change(self, **event_args):
    """This method is called when the text in this text box is edited"""
    self.value.text = self.value.text.lstrip()
    self.tag["value"] = self.value.text

  def notSwitch_change(self, **event_args):
    """This method is called when this checkbox is checked or unchecked"""
    self.tag["not"] = self.notSwitch.checked

  def key_lost_focus(self, **event_args):
    #Trim the text
    self.key.text = self.key.text.strip()
    #Apply suggestions to the value box
    self.value.suggestions = []
    self.value.suggestions = tagsManager.getValueList(self.key.text)
