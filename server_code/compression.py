import anvil.server
#from compression import zstd
from backports import zstd
import time
#import pyzstd

#Input: Uncompressed bytestring
#Output: BlobMedia of compressed bytes (application/zstd)
def compress_bytes(byteData, level=None):
  startTime = time.time()
  #compressed = pyzstd.compress(byteData, level=level) #Eligable for training?
  compressed = zstd.compress(byteData, level=level)
  totalTime = (time.time() - startTime)*1000
  print(f'Compress took {totalTime:.0f}ms')
  #Calculate saved amount
  prev, after = calculate_mb(byteData), calculate_mb(compressed)
  print(f'Saved {prev-after:.2f}mb from compression ({prev:.2f} -> {after:.2f})')
  return anvil.BlobMedia("application/zstd", compressed)

#Input: BlobMedia of compressed bytes (application/zstd)
#Output: Uncompressed bytestring
def decompress_to_bytes(blobMedia):
  #original = pyzstd.decompress(blobMedia.get_bytes(), level=level)
  original = zstd.decompress(blobMedia.get_bytes())
  return original

def compress_dict(data, level=None):
  byteData = encode_dict_to_byte(data)
  return compress_bytes(byteData, level=level)

@anvil.server.callable
def decompress_dict(data):
  return decode_byte_to_dict(decompress_to_bytes(data))

def encode_dict_to_byte(dict):
  import json
  #print("Ecoding: ",dict)
  return json.dumps(dict).encode('utf-8')

def decode_byte_to_dict(byte):
  import json
  return json.loads(byte.decode('utf-8'))

def calculate_mb(bytestring):
  return len(bytestring)/1_000_000