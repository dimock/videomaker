#!/usr/bin/python

from datetime import datetime, timedelta
from math import floor

def read_datetime(s):
  try:
    return datetime.strptime(s, "%M:%S")
  except ValueError as e:
    try:
      return datetime.strptime(s, "%M:%S.%f")
    except ValueError as e:
      return datetime.strptime("00:00", "%M:%S") + timedelta(microseconds=float(s)*1e6)

def datetime2timedelta(t):
  return timedelta(hours=t.hour, minutes=t.minute, seconds=t.second, microseconds=t.microsecond)

def read_in_seconds(s):
  return datetime2timedelta(read_datetime(s)).total_seconds()

def datetime2string(t):
  if t.microsecond > 0:
    return t.strftime("%M:%S.%f")
  else:
    return t.strftime("%M:%S")

def time2srttime(t):
  s = int(floor(t))
  ms = int(floor((t - s) * 1000))
  m = s // 60
  s = s % 60
  h = m // 60
  m = m % 60
  srt = "%02d:%02d:%d,%03d" % (h, m, s, ms)
  return srt


