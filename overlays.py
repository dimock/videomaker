#!/usr/bin/python

import os, string, os.path, sys, re, argparse, subprocess, shutil, math, vlc, time, tkinter
from datetime import datetime, timedelta
from mvcommon import read_datetime, datetime2timedelta, datetime2string, read_in_seconds, time2srttime

projectsFolder = ""
inputFile = ""
outputFile = ""
inputName = ""
ox, oy, ow, oh, cx, cy, cw, ch = 0, 50, 50, 50, 0, 0, 100, 100


parser = argparse.ArgumentParser("Add overlays to each command in given input file")
parser.add_argument('-i', help='Input commands file', default="fragments.txt", type=str, dest='inputFile')
parser.add_argument('-o', help='Output commands file', default="fragments_ovl.txt", type=str, dest='outputFile')
parser.add_argument('-v', help='Overlay video file name', required=True, type=str, dest='overlayFile')
parser.add_argument('-dt', help='Add delta time to each timestamp', default="0", type=str, dest='deltaTime')
parser.add_argument('-pn', help='Project name', default='proj1', type=str, dest='projectName')
parser.add_argument('-ox', help='Overlay left position', default='0', type=str, dest='ox')
parser.add_argument('-oy', help='Overlay top position', default='50', type=str, dest='oy')
parser.add_argument('-ow', help='Overlay width', default='50', type=str, dest='ow')
parser.add_argument('-oh', help='Overlay height', default='50', type=str, dest='oh')
parser.add_argument('-cx', help='Overlay crop left position', default='0', type=str, dest='cx')
parser.add_argument('-cy', help='Overlay crop top position', default='0', type=str, dest='cy')
parser.add_argument('-cw', help='Overlay crop width', default='100', type=str, dest='cw')
parser.add_argument('-ch', help='Overlay crop height', default='100', type=str, dest='ch')

def initialize():
  global args, deltaTime, inputFile, outputFile, cx, cy, cw, ch, ox, oy, ow, oh
  args = parser.parse_args(sys.argv[1:])
  deltaTime = datetime2timedelta(read_datetime(args.deltaTime))  
  with open(os.path.join( os.path.split(os.path.realpath(__file__))[0], "makevideo.cfg" ), "rt") as f:
    for line in f.readlines():
      p = line.split()
      for i in range(0, len(p), 2):
        x = p[i]
        if i+1 < len(p)-1:
          break
        key = x.lstrip().rstrip()
        value = p[i+1].lstrip().rstrip()
        if key == "PROJECTS_FOLDER":
          projectsFolder = value
  outputFile = os.path.join(projectsFolder, args.projectName, args.outputFile)
  inputFile = os.path.join(projectsFolder, args.projectName, args.inputFile)
  ox = int(args.ox)
  oy = int(args.oy)
  ow = int(args.ow)
  oh = int(args.oh)
  cx = int(args.cx)
  cy = int(args.cy)
  cw = int(args.cw)
  ch = int(args.ch)
  if ox + ow > 100:
    ox = 100 - ow
  if oy + oh > 100:
    oy = 100 - oh
  if cw < 0:
    cw = int(ow*ch/oh)
  elif ch < 0:
    ch = int(oh*cw/ow)
  if cx + cw > 100:
    cx = 100 - cw
  if cy + ch > 100:
    cy = 100 - ch


# 20261220_153838.mp4 ts 05:23 te 06:02 v {MAIN_VOLUME} r 1 f 0.5

ro = re.compile(r'([a-z\d_\.\-]+)(\s+)(ts)(\s+)([\d\:]+)(\s+)(te)(\s+)([\d\:]+)', re.I)
rr = re.compile(r'(r)(\s+)(\d+)')

def addOverlay(line, outlines):
  s = ro.search(line)
  if not s:
    return outlines
  ts = read_datetime(s.groups()[4]) + deltaTime
  ts = datetime2string(ts)
  print(ts)
  r = 1
  s = rr.search(line)
  if s:
    r = s.groups()[2]
  outlines.append(f"{args.overlayFile} ovlts {ts} ovlx {ox} ovly {oy} ovlw {ow} ovlh {oh} cropx {cx} cropy {cy} cropw {cw} croph {ch} r {r}")
  outlines.append(line)
  outlines.append(f"{args.overlayFile} ovlend")
  outlines.append("")
  return outlines


def makeOverlays():
  outlines = []
  with open(inputFile, 'rt') as f:
    lines = f.readlines()
    for line in lines:
      if len(line) == 0:
        continue
      if line[-1] == '\n':
        line = line[:-1]
      outlines = addOverlay(line, outlines)
  print(outlines)
  with open(outputFile, 'wt') as f:
    f.write('\n'.join(outlines))

if __name__ == "__main__":
  initialize()
  makeOverlays()
