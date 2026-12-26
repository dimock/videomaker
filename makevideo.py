#!/usr/bin/python

import os, string, os.path, sys, re, argparse, subprocess, shutil, math
from datetime import datetime, timedelta
from copy import deepcopy
from functools import reduce
from mvcommon import read_datetime, datetime2timedelta, datetime2string, read_in_seconds, time2srttime

defaultProjectsFolder = ""
partPrefix = 'p'
videoExt = '.mp4'
srtExt = '.srt'
videoWidth = 1920
videoHeight = 1080
audioSampleRate = 44100
videoCodec = "h264"
frameRate = 25
ffmpeg_name = "ffmpeg"
ffprobe_name = "ffprobe"
colorKey = "white"
fragment_size = 10
videoTimebase = 90000
snapshotsExt = ['.jpg', '.png', '.jpeg']

debug_no_ffmpeg_exec = False

with open(os.path.splitext(os.path.realpath(__file__))[0] + ".cfg", "rt") as f:
  for line in f.readlines():
    p = line.split()
    for i in range(0, len(p), 2):
      x = p[i]
      if i+1 < len(p)-1:
        break
      key = x.lstrip().rstrip()
      value = p[i+1].lstrip().rstrip()
      if key == "PROJECTS_FOLDER":
        defaultProjectsFolder = value
      if key == "VIDEO_EXT":
        videoExt = value
      if key == "VIDEO_WIDTH":
        videoWidth = int(value)
      if key == "VIDEO_HEIGHT":
        videoHeight = int(value)
      if key == "AUDIO_SAMPLE_RATE":
        audioSampleRate = int(value)
      if key == "VIDEO_CODEC":
        videoCodec = value
      if key == "FRAME_RATE":
        frameRate = int(value)
      if key == "FFMPEG_NAME":
        ffmpeg_name = value
      if key == "FFPROBE_NAME":
        ffprobe_name = value
      if key == "COLOR_KEY":
        colorKey = value
      if key == "FRAGMENT_SIZE":
        fragment_size = int(value)
      if key == "VIDEO_TIMEBASE":
        videoTimebase = int(value)

parser = argparse.ArgumentParser("Simple video maker based on ffmpeg")
parser.add_argument('-s', help='Source moves folder', default="src", type=str, dest='sourceFolder')
parser.add_argument('-im', help='Images folder', default="images", type=str, dest='imagesFolder')
parser.add_argument('-ss', help='Snapshots folder', default="snapshots", type=str, dest='snapshotsFolder')
parser.add_argument('-sn', help='Sounds folder', default="sounds", type=str, dest='soundsFolder')
parser.add_argument('-w', help='Working folder', default="work", type=str, dest='workingFolder')
parser.add_argument('-tmp', help='Temporary folder', default="temp", type=str, dest='temporaryFolder')
parser.add_argument('-pf', help='Projects folder', default=defaultProjectsFolder, type=str, dest='projectsFolder')
parser.add_argument('-pn', help='Project name', default='proj1', type=str, dest='projectName')
parser.add_argument('-o', help='Output moves folder', default="output", type=str, dest='outputFolder')
parser.add_argument('-if', help='Input file', default="", type=str, dest='inputFile')
parser.add_argument('-of', help='Output file', default="", type=str, dest='outputFile')
parser.add_argument('-mk', help='Make project with subfolders', action="store_true", dest='makeProject')
parser.add_argument('-mg', help='Merge all video parts', action="store_true", dest='mergeVideos')
parser.add_argument('-c', help='Cut all videos', action="store_true", dest='cutVideos')
parser.add_argument('-clean', help='Clean temporary video fragments in working folder', action="store_true", dest='cleanTemp')
parser.add_argument('-cpy', help='Copy source files from given folder according to project configuration', default="", type=str, dest='copyFolder')
parser.add_argument('-tl', help='Print time lines', action="store_true", dest='timeLines')
parser.add_argument('-so', help='Rebuild sound only', action="store_true", dest='soundOnly')
parser.add_argument('-rm', help='Remove old output file if exists', action="store_true", dest='removeOld')
parser.add_argument('-wb', help='Convert webm to mp4', action="store_true", dest='webm')
parser.add_argument('-st', help='Create subtitles file', action="store_true", dest='subtitles', default=False)
parser.add_argument('-print', help='Print all commands', action="store_true", dest='printCommands', default=False)


args = parser.parse_args(sys.argv[1:])

projectFolder = os.path.join(args.projectsFolder, args.projectName)
imagesFolder = os.path.join(projectFolder, args.imagesFolder)
snapshotsFolder = os.path.join(projectFolder, args.snapshotsFolder)
soundsFolder = os.path.join(projectFolder, args.soundsFolder)
sourceFolder = os.path.join(projectFolder, args.sourceFolder)
workingFolder = os.path.join(projectFolder, args.workingFolder)
temporaryFolder = os.path.join(projectFolder, args.temporaryFolder)
outputFolder = os.path.join(projectFolder, args.outputFolder)
gimpFolder = os.path.join(projectFolder, "gimp")
configFileName = os.path.join(projectFolder, args.projectName+'.cfg')
textsFileName = os.path.join(projectFolder, args.projectName+'.txt')
outputFileName = args.outputFile
subtitlesName = ""

if len(outputFileName) == 0:
  outputFileName = args.projectName + videoExt
subtitlesName = os.path.splitext(outputFileName)[0] + srtExt

def make_project():
  if not os.path.exists(projectFolder):
    os.makedirs(projectFolder)
  if not os.path.exists(sourceFolder):
    os.makedirs(sourceFolder)
  if not os.path.exists(workingFolder):
    os.makedirs(workingFolder)
  if not os.path.exists(temporaryFolder):
    os.makedirs(temporaryFolder)
  if not os.path.exists(outputFolder):
    os.makedirs(outputFolder)
  if not os.path.exists(gimpFolder):
    os.makedirs(gimpFolder)
  if not os.path.exists(imagesFolder):
    os.makedirs(imagesFolder)
  if not os.path.exists(snapshotsFolder):
    os.makedirs(snapshotsFolder)
  if not os.path.exists(soundsFolder):
    os.makedirs(soundsFolder)
  if not os.path.exists(configFileName):
    with open(configFileName, "wt") as f:
      f.write("# Write your project config here\n")
      f.write("#\n")
  if not os.path.exists(textsFileName):
    with open(textsFileName, "wt") as f:
      f.write("# Add texts here\n")
  print(f"Project {args.projectName} is created in {projectFolder}")

def cleanTemporaryFolder():
  for file in filter(lambda x: os.path.splitext(x)[1] == videoExt or os.path.splitext(x)[1] == ".txt", os.listdir(temporaryFolder)):
    if args.soundOnly and file == "video_temp" + videoExt:
      print("skip", file)
      continue
    print('delete', os.path.join(temporaryFolder, file))
    os.remove(os.path.join(temporaryFolder, file))


class FFText:
  text = ""
  tstart = 0.0
  tend = 100.0
  size0 = 24
  size1 = 24
  color = "white"
  x0 = 0.0
  y0 = 0.0
  x1 = 0.0
  y1 = 0.0
  alignv0 = 'c'
  alignh0 = 'c'
  alignv1 = 'c'
  alignh1 = 'c'
  fadet = 0.0
  scolor = None
  shadowx = 0
  shadowy = 0
  subtitle = True
  onscreen = True


  def __init__(self, txt):
    self.text = txt

  def ffmpeg_filter(self, deltat):
    ts = self.tstart*deltat/100.0
    te = self.tend*deltat/100.0
    ta = ts + self.fadet
    tb = te - self.fadet
    if tb < ta:
      raise ValueError(f"{self.text} time incorrect. fade {self.fadet} > fragment time {deltat}")
    ft = self.fadet
    text = re.sub(r"([:])", r"\\\1", self.text)
    filter_strs = [f"drawtext=text='{text}'"]
    filter_strs += [f"fontcolor={self.color}"]
    if not(self.scolor is None):
      filter_strs += [f"shadowcolor={self.scolor}"]
      filter_strs += [f"shadowx={self.shadowx}"]
      filter_strs += [f"shadowy={self.shadowy}"]
    if self.size1 == self.size0:
      filter_strs += [f"fontsize={self.size0}"]
    else:
      filter_strs += [f"fontsize={self.size0}+t*({self.size1}-{self.size0})/{deltat}"]
    if ft > 0:
      filter_strs += [f"alpha='if(lt(t,{ts}),0,if(lt(t,{ta}),(t-{ts})/{ft},if(lt(t,{tb}),1,if(lt(t,{te}),({tb}-t+{ft})/{ft},0))))'"]
    else:
      filter_strs += [f"alpha='if(lt(t,{ts}),0,if(lt(t,{te}),1,0))'"]
    x0 = float(self.x0)*0.01
    y0 = float(self.y0)*0.01
    x1 = float(self.x1)*0.01
    y1 = float(self.y1)*0.01
    vx0,vx1,vy0,vy1 = "","","",""
    if self.alignh0 == 'l':
      vx0 = f"w*{x0}"
    elif self.alignh0 == 'r':
      vx0 = f"(w*{x0}-text_w)"
    elif self.alignh0 == 'c':
      vx0 = f"(w*{x0}-text_w/2)"
    else:
      raise ValueError(f"incorrect horizontal alignment for x0 {self.alignh0} for {self.text}")
    if self.alignh1 == 'l':
      vx1 = f"w*{x1}"
    elif self.alignh1 == 'r':
      vx1 = f"(w*{x1}-text_w)"
    elif self.alignh1 == 'c':
      vx1 = f"(w*{x1}-text_w/2)"
    else:
      raise ValueError(f"incorrect horizontal alignment for x1 {self.alignh1} for {self.text}")
    if self.alignv0 == 'u':
      vy0 = f"h*{y0}"
    elif self.alignv0 == 'd':
      vy0 = f"(h*{y0}-text_h)"
    elif self.alignv0 == 'c':
      vy0 = f"(h*{y0}-text_h/2)"
    else:
      raise ValueError(f"incorrent vertical alignment for y0 {self.alignv0} for {self.text}")
    if self.alignv1 == 'u':
      vy1 = f"h*{y1}"
    elif self.alignv1 == 'd':
      vy1 = f"(h*{y1}-text_h)"
    elif self.alignv1 == 'c':
      vy1 = f"(h*{y1}-text_h/2)"
    else:
      raise ValueError(f"incorrent vertical alignment for y1 {self.alignv1} for {self.text}")
    filter_strs += [ f"x={vx0}+({vx1}-{vx0})*t/{deltat}" ]
    filter_strs += [ f"y={vy0}+({vy1}-{vy0})*t/{deltat}" ]
    filter_str = ':'.join(filter_strs)
    return filter_str

class FFSound:
  index = -1
  isound = -1
  tstart = 0.0
  tend = 0.0
  vstart = 0.0
  vend = 0.0
  tfade = 0.0
  fname = ''
  svolume = 0.0
  istart = -1
  iend = -1
  sound_filter = ""
  voutname = ""
  aoutname = ""
  duration = 0.0
  asample_rate = audioSampleRate
  deltat = 0.0
  silent = False


  def parseAudioInfo(self):
    if not os.path.exists(self.fname):
      return
    p = subprocess.run([ffprobe_name, '-v', 'error', '-show_streams', self.fname], encoding='utf-8',stdout=subprocess.PIPE)
    streams_info = p.stdout.lstrip().rstrip().split('\n')
    streams = []
    for sval in streams_info:
      if sval == "[STREAM]":
        streams.append([])
        continue
      if len(streams) > 0:
        streams[-1].append(sval.split("="))
    for strm in streams:
     if len(list(filter(lambda x: len(x) > 1 and x[0].lstrip().rstrip() =="codec_type" and x[1].lstrip().rstrip() == "audio", strm))) > 0:
       for vals in strm:
        if len(vals) < 2:
          continue
        key, value = vals[0].lstrip().rstrip(), vals[1].lstrip().rstrip()
        if key == "sample_rate":
          self.asample_rate = int(value)
        if key == "duration":
          self.duration = float(value)

  def calculate_deltat(self, ffcmds_list):
    self.deltat = 0.0
    for i in range(self.istart, self.iend):
      if ffcmds_list[i].create_out:
       self.deltat += ffcmds_list[i].part_deltat()
    self.tend += self.deltat
 
  def update_index(self, isound):
    self.isound = isound

  def __repr__(self):
    s = []
    keys = set()
    for k in vars(FFSound):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in vars(self):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in keys:
      v = getattr(self, k)
      s += [f"{k}={v}"]
    return f"{self.index}: " + " ".join(s)


  def ffmpeg_file(self):
    return ['-i', self.fname]

  def ffsilent_filter(self):
    self.aoutname = f"asnd{self.index}"
    self.sound_filter = f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}[{self.aoutname}]"

  def split_by_fade(self):
    if self.silent or self.tfade <= 0:
      return None
    if self.deltat < 2*self.tfade:
      raise ValueError(f"audio time duration {self.deltat} less then fade time {self.tfade} at position {self.istart}")
    t0 = self.tstart
    t1 = self.tstart + self.tfade
    t2 = self.tend - self.tfade
    t3 = self.tend
    v0 = 0.0
    v1 = 1.0
    v2 = 1.0
    v3 = 0.0
    ffsnds = []
    ffsnd01 = deepcopy(self)
    ffsnd01.tstart = t0
    ffsnd01.tend = t1
    ffsnd01.vstart = v0
    ffsnd01.vend = v1
    ffsnd01.deltat = t1 - t0
    ffsnds += [ffsnd01]
    if t2 > t1:
      ffsnd12 = deepcopy(self)
      ffsnd12.tstart = t1
      ffsnd12.tend = t2
      ffsnd12.vstart = v1
      ffsnd12.vend = v2
      ffsnd12.deltat = t2 - t1
      ffsnds += [ffsnd12]
    ffsnd23 = deepcopy(self)
    ffsnd23.tstart = t2
    ffsnd23.tend = t3
    ffsnd23.vstart = v2
    ffsnd23.vend = v3
    ffsnd23.deltat = t3 - t2
    ffsnds += [ffsnd23]
    return ffsnds
 
  def split_by_deltat(self, dt0):
    dt1 = self.deltat - dt0
    ffsnds = [None, None]
    vcenter = self.vstart + (self.vend - self.vstart) * dt0 / self.deltat
    if dt0 > 1e-3:
      ffsnds[0] = deepcopy(self)
      ffsnds[0].tstart = self.tstart
      ffsnds[0].tend = self.tstart + dt0
      ffsnds[0].deltat = dt0
      ffsnds[0].vstart = self.vstart
      ffsnds[0].vend = vcenter
    if dt1 > 1e-3:
      ffsnds[1] = deepcopy(self)
      ffsnds[1].tstart = self.tstart + dt0
      ffsnds[1].tend = self.tend
      ffsnds[1].deltat = dt1
      ffsnds[1].vstart = vcenter
      ffsnds[1].vend = self.vend
    return ffsnds


  def ffmpeg_filter(self):
    if self.silent:
      self.ffsilent_filter()
      return
    asndname = f"asnd{self.index}"
    t0 = self.tstart
    t1 = self.tend
    if t1 < t0:
      raise ValueError(f"audio time {t0} {t1} incorrect for {self.fname} at position {self.istart}")
    tt = [[t0, t1, self.vstart, self.vend]]
    i = 0
    while i < len(tt):
      if tt[i][1] < tt[i][0]:
        raise ValueError(f"audio time segment {tt[i][0]} - {tt[i][1]} incorrect for {self.fname} at position {self.istart}")
      if tt[i][1]-tt[i][0]==0:
        del tt[i]
        continue
      if tt[i][0] >= self.duration:
        for j in range(i, len(tt)):
          tt[j][0] -= self.duration
          tt[j][1] -= self.duration
        continue
      if tt[i][1] > self.duration:
        t0 = tt[i][0]
        t1 = tt[i][1]
        v0 = tt[i][2]
        v1 = tt[i][3]
        vd = v0 + (v1 - v0) * (self.duration - t0) / (t1 - t0)
        del tt[i]
        tt.insert(i, [t0, self.duration, v0, vd])
        tt.insert(i+1, [0.0, t1-self.duration, vd, v1])
        for j in range(i+2, len(tt)):
          tt[j][0] -= duration
          tt[j][1] -= duration
      i += 1
    ffsnd_filters = []
    avnames = []
    for i, t in enumerate(tt):
      avname = f"asnd{self.index}_{i}"
      if len(tt) == 1:
        avname = asndname
      t0 = t[0]
      t1 = t[1]
      v0 = t[2]
      v1 = t[3]
      tfilters = [ f"[{self.isound}:a]atrim=start={t0}:end={t1},asetpts=PTS-STARTPTS,volume={self.svolume}" ]
      if v1 > v0:
        tfilters += [ f"afade=t=in:d={t1-t0}:silence={v0}:unity={v1}" ]
      elif v1 < v0:
        tfilters += [ f"afade=t=out:d={t1-t0}:silence={v1}:unity={v0}" ]
      tfilters += [f"aresample={self.asample_rate}"]
      ffsnd_filters += [ ",".join(tfilters) + f"[{avname}]" ]
      avnames += [ f"[{avname}]" ]
    if len(tt) > 1:
      ffsnd_filters += ["".join(avnames) + f"concat=n={len(avnames)}:v=0:a=1[{asndname}]"]
    self.aoutname = asndname
    self.sound_filter = ";".join(ffsnd_filters)

class FFBase:
  index = -1
  ifname = ""
  frate = 1.0
  volume = 0.0
  tstart = "00:00"
  tvideo = True
  width = videoWidth
  height = videoHeight
  iwidth = 0.0
  iheight = 0.0
  voutname = None
  aoutname = None
  cropw = 0
  croph = 0
  cropx = 0
  cropy = 0
  crop = False
  asample_rate= audioSampleRate
  vcodec = videoCodec
  framerate = frameRate
  duration = 0.0
  nosound = True

  def __init__(self, index, ifname, tvideo):
    self.index = index
    self.ifname = ifname
    self.tvideo = tvideo
 
  def parseVideoInfo(self, streams_info):
    streams = []
    for sval in streams_info:
      if sval == "[STREAM]":
        streams.append([])
        continue
      if len(streams) > 0:
        streams[-1].append(sval.split("="))
    for strm in streams:
      if len(list(filter(lambda x: len(x) > 1 and x[0].lstrip().rstrip() =="codec_type" and x[1].lstrip().rstrip() == "video", strm))) > 0:
        for vals in strm:
          if len(vals) < 2:
            continue
          key, value = vals[0].lstrip().rstrip(), vals[1].lstrip().rstrip()
          if key == "width":
            if self.tvideo:
              self.width = int(value)
            else:
              self.iwidth = int(value)
          if key == "height":
            if self.tvideo:
              self.height = int(value)
            else:
              self.iheight = int(value)
          if key == "codec_name":
            self.vcodec = value
          if key == "r_frame_rate":
            self.framerate = int(eval(value))
          try:
            if key == "duration" and self.duration == 0:
              self.duration = float(value)
          except ValueError:
            pass
 
class FFCmd(FFBase):
  icmd = -1
  fname = ''
  snapshot_name = ''
  tdelta = ''
  deltat = 0.0
  volume = 1.0
  fadet = 0.0
  overlay = False
  fadeup = False
  fadedown = False
  create_out = True
  overlay_black = False
  video_filters = ""
  audio_filters = ""
  itexts = []
  texts = {}
  tcolor = False
  tsnap = False
  color = ""
  iline = -1
  base = False
  createSnapshot = False
  part_duration = 0.0

  def __init__(self, iline, index, ifname, tvideo):
    super().__init__(index, ifname, tvideo)
    self.iline = iline
    self.fname = os.path.join(workingFolder, partPrefix + "_" + str(self.index) + videoExt)
    #print(f"FFCmd.ifname = {self.ifname}")
    if os.path.exists(self.ifname):
      p = subprocess.run([ffprobe_name, '-v', 'error', '-show_streams', self.ifname], encoding='utf-8',stdout=subprocess.PIPE)
      streams_info = p.stdout.lstrip().rstrip().split('\n')
      self.parseVideoInfo(streams_info)
    self.parseVideoPart()
    print(f"FFCmd.width = {self.width}; FFCmd.height = {self.height}")

  def extractDuration(self, filename):
      p = subprocess.run([ffprobe_name, '-v', 'error', '-show_streams', filename], encoding='utf-8',stdout=subprocess.PIPE)
      streams_info = p.stdout.lstrip().rstrip().split('\n')
      streams = []
      for sval in streams_info:
        if sval == "[STREAM]":
          streams.append([])
          continue
        if len(streams) > 0:
          streams[-1].append(sval.split("="))
      for strm in streams:
        if len(list(filter(lambda x: len(x) > 1 and x[0].lstrip().rstrip() =="codec_type" and x[1].lstrip().rstrip() == "video", strm))) > 0:
          for vals in strm:
            if len(vals) < 2:
              continue
            key, value = vals[0].lstrip().rstrip(), vals[1].lstrip().rstrip()
            try:
              if key == "duration" and self.part_duration == 0:
                self.part_duration = float(value)
                print(f"part_duration={self.part_duration}")
                break
            except ValueError:
              pass

  def extractDurationAndSound(self, filename):
      p = subprocess.run([ffprobe_name, '-v', 'error', '-show_streams', filename], encoding='utf-8',stdout=subprocess.PIPE)
      streams_info = p.stdout.lstrip().rstrip().split('\n')
      streams = []
      for sval in streams_info:
        if sval == "[STREAM]":
          streams.append([])
          continue
        if len(streams) > 0:
          streams[-1].append(sval.split("="))
      for strm in streams:
        if len(list(filter(lambda x: len(x) > 1 and x[0].lstrip().rstrip() =="codec_type" and x[1].lstrip().rstrip() == "video", strm))) > 0:
          for vals in strm:
            if len(vals) < 2:
              continue
            key, value = vals[0].lstrip().rstrip(), vals[1].lstrip().rstrip()
            try:
              if key == "duration" and self.part_duration == 0:
                self.part_duration = float(value)
                print(f"part_duration={self.part_duration}")
                break
            except ValueError:
              pass
        elif len(list(filter(lambda x: len(x) > 1 and x[0].lstrip().rstrip() =="codec_type" and x[1].lstrip().rstrip() == "audio", strm))) > 0:
          self.nosound = False
#          print(self.fname, 'Audio stream:', strm)
          for vals in strm:
            if len(vals) < 2:
              continue
            key, value = vals[0].lstrip().rstrip(), vals[1].lstrip().rstrip()
            if key == "sample_rate":
              self.asample_rate = int(value)

  def parseVideoPart(self):
    if os.path.exists(self.fname) and self.tvideo:
      self.extractDurationAndSound(self.fname)


  def calculateDuration(self):
    if not self.create_out:
      print("fragment {self.index} does not produce output")
      return
    cofile = os.path.join(temporaryFolder, "color_fragment" +  videoExt)
    tsfile = os.path.join(temporaryFolder, "snapshot_fragment.jpg")
    ffmpeg_cmds = [ffmpeg_name]
    if self.tcolor:
      video_filters = f"color={self.color}:s={self.width}x{self.height}:d={self.deltat},fps={self.framerate},setsar=1[v1]"
      audio_filters = f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}[a1]"
    elif not self.tvideo:
      if self.tsnap:
        if not self.createSnapshot:
          return
        ifname = tsfile
        if not os.path.exists(self.ifname):
          raise RuntimeError(f"file {self.ifname} not found while calculating part duration")
        cmdarr = [ffmpeg_name, '-ss', self.tstart, '-i', self.ifname, '-frames:v', '1', '-q:v', '2', '-update', 'true', tsfile]
        subprocess.run(cmdarr, cwd=projectFolder)
        print(f"create snapshot: f{' '.join(cmdarr)}")
      else: # image
        ifname = self.ifname
      ffmpeg_cmds += ['-loop', '1', '-framerate', f"{self.framerate}", '-t', f"{self.deltat}", "-i", ifname]
      video_filters = f"[0:v]fps={self.framerate},setsar=1[v1]"
      audio_filters = f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}[a1]"
    filters_str = video_filters + ';' + audio_filters
    ffmpeg_cmds += ['-filter_complex', filters_str]
    ffmpeg_cmds += ['-map', "[v1]", '-map', "[a1]", "-c:a", "aac", "-r", f"{frameRate}", "-video_track_timescale", f"{videoTimebase}", cofile ]
    subprocess.run(ffmpeg_cmds, cwd=projectFolder)
    ffcmd_str =  " ".join(ffmpeg_cmds)
    print("create temp. mp4 file: " + ffcmd_str)
    self.extractDuration(cofile)
    if os.path.exists(cofile):
      os.remove(cofile)
    if os.path.exists(tsfile):
      os.remove(tsfile)
    print(f"part {self.index} duration = {self.part_duration}")



  def part_deltat(self):
    if self.part_duration > 0 and self.frate > 0:
      return self.part_duration / self.frate
    else:
      return self.deltat

  def deltat_frate1(self):
    return self.part_deltat() * self.frate
 
  def __repr__(self):
    s = []
    keys = set()
    for k in vars(FFBase):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__') and k != 'texts':
        keys.add(k)
    for k in vars(FFCmd):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__') and k != 'texts':
        keys.add(k)
    for k in vars(self):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__') and k != 'texts':
        keys.add(k)
    for k in vars(super()):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__') and k != 'texts':
        keys.add(k)
    for k in keys:
      v = getattr(self, k)
      s += [f"{k}={v}"]
    return f"{self.index}: " + " ".join(s)

  def to_string(self):
    tstart = read_datetime(self.tstart)
    dt = timedelta(seconds=self.deltat*self.frate) 
    tend = tstart + dt
    te = datetime2string(tend) 
    s = f"{self.fname} ts {self.tstart} te {te} v {self.volume} r {self.frate} up {self.fadeup} down {self.fadedown} f {self.fadet} createout {self.create_out} w {self.width} h {self.height} color {self.tcolor} has_sound {not self.nosound}"
    return s

  def cut_video_part(self):
    cmdarr = None
    if self.tsnap and self.createSnapshot:
      cmdarr = [ffmpeg_name, '-ss', self.tstart, '-i', self.ifname, '-frames:v', '1', '-q:v', '2', '-update', 'true', self.snapshot_name]
    elif self.tvideo:
      cmdarr = [ffmpeg_name, '-ss', self.tstart,  '-i', self.ifname, '-c', 'copy', '-t', self.tdelta, self.fname]
    if cmdarr:
      subprocess.run(cmdarr, cwd=projectFolder)



  def verify(self):
    if self.tvideo:
      tstart = read_datetime(self.tstart)
      dt = timedelta(seconds=self.deltat*self.frate) 
      tend = tstart + dt
      tdur = datetime2timedelta(tend)
      stend = str(tend)
      sduration = str(timedelta(seconds=self.duration))
      if tdur.total_seconds() > self.duration:
        raise ValueError(f"{self.iline}  {self.ifname} fragment end time {stend} is greater than clip duration {sduration}")


  def ffmpeg_filter(self):
    vname, aname =  f"vout{self.index}", f"aout{self.index}"
    ftype = 'in' if self.fadeup else 'out'
    video_filters = []
    audio_filters = []
    if self.tvideo:
      video_filters += [f"[{self.icmd}:v]setpts=({1.0/self.frate})*(PTS-STARTPTS)"]
      if self.crop:
        cw = int(self.width*self.cropw/100)
        ch = int(self.height*self.croph/100)
        cx = int(self.width*self.cropx/100)
        cy = int(self.height*self.cropy/100)
        video_filters += [f"crop={cw}:{ch}:{cx}:{cy}"]
        video_filters += [f"scale={self.width}:{self.height},setsar=1"]
      if self.nosound:
        audio_filters += [f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}"]
      else:
        audio_filters += [f"[{self.icmd}:a]atempo={self.frate},volume={self.volume}"]
    elif self.tcolor:
      video_filters += [f"color={self.color}:s={self.width}x{self.height}:d={self.deltat},fps={self.framerate},setsar=1"]
      audio_filters += [f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}"]
    else: # image
      video_prefix = f"[{self.icmd}:v]"
      if self.crop:
        cw = int(self.iwidth*self.cropw/100)
        ch = int(self.iheight*self.croph/100)
        cx = int(self.iwidth*self.cropx/100)
        cy = int(self.iheight*self.cropy/100)
        video_filters += [f"{video_prefix}crop={cw}:{ch}:{cx}:{cy}"]
        video_prefix = ""
      video_filters += [f"{video_prefix}scale={self.width}:{self.height},fps={self.framerate},setsar=1"]
      audio_filters += [f"anullsrc=r={self.asample_rate}:cl=stereo:d={self.deltat}"]
    vname1,aname1 = vname,aname
    for i in self.itexts:
      ftxt = self.texts[i]
      if ftxt.onscreen:
        video_filters.append(ftxt.ffmpeg_filter(self.deltat))
    if self.fadeup or self.fadedown:
      video_filters += [f"fade=t={ftype}:alpha=1:d={self.fadet}"]
      audio_filters += [f"afade=t={ftype}:d={self.fadet}"]
    video_filters = [','.join(video_filters) + f"[{vname}]"]
    audio_filters = [','.join(audio_filters) + f"[{aname}]"]
    if self.overlay:
      video_filters += [f"[vout{self.index-1}][{vname}]overlay[{vname}]"]
      audio_filters += [f"[aout{self.index-1}][{aname}]acrossfade=d={self.fadet}[{aname}]"]
    elif self.overlay_black:
      bkgnd = f"bkgnd{self.index}"
      video_filters += [f"color=black:s={self.width}x{self.height}:d={self.fadet},setsar=1[{bkgnd}];[{bkgnd}][{vname}]overlay[{vname}]"]
    self.video_filters = ";".join(video_filters)
    self.audio_filters = ";".join(audio_filters)
    if self.create_out:
      self.voutname = vname
      self.aoutname = aname

  def update_index(self, icmd):
    self.icmd = icmd

  def ffmpeg_file(self):
    if self.tvideo:
      return ['-i', self.fname]
    elif not self.tcolor:
      if self.deltat <= 0: 
        raise ValueError(f"deltat in line {self.iline} is incorrect {self.deltat}")
      ifname = self.ifname
      if self.tsnap:
        ifname = self.snapshot_name
      return ['-loop', '1', '-framerate', f"{self.framerate}", '-t', f"{self.deltat}", "-i", ifname]
    else:
      return None

  def updateLast(self):
    self.fadedown = self.fadet > 0
    self.create_out = True
    self.overlay_black = self.fadedown


class FFOverlay(FFBase):
  frate = 1.0
  ovlx = 0 
  ovly = 0
  ovlw = 0
  ovlh = 0
  scale = False
  ioverlay = -1
  ioverlay_start = -1
  ioverlay_end = -1
  blank = False
  overlay_filters = ""

  def __init__(self, ifname, tvideo):
    super().__init__(-1, ifname, tvideo)
    if os.path.exists(ifname):
      p = subprocess.run([ffprobe_name, '-v', 'error', '-show_streams', self.ifname], encoding='utf-8',stdout=subprocess.PIPE)
      streams_info = p.stdout.lstrip().rstrip().split('\n')
      self.parseVideoInfo(streams_info)

  def __repr__(self):
    s = []
    keys = set()
    for k in vars(FFBase):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in vars(FFOverlay):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in vars(self):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in vars(super()):
      v = getattr(self, k)
      if not callable(v) and not k.startswith('__'):
        keys.add(k)
    for k in keys:
      v = getattr(self, k)
      s += [f"{k}={v}"]
    return f"{self.index}: " + " ".join(s)

  def to_string(self):
    deltat = self.deltat * self.frate
    s = f"{self.ifname} ts {self.tstart} istart {self.ioverlay_start} iend {self.ioverlay_end} r {self.frate} blank {self.blank} dt {deltat}"
    return s

  def ffmpeg_file(self):
    if self.tvideo:
      return ['-ss', self.tstart, '-i', self.ifname]
    else:
      return ['-loop', '1', '-t', f"{self.deltat}", "-i", self.ifname]

  def calculate_deltat(self, ffcmds_list):
    self.deltat = 0.0
    for i in range(self.ioverlay_start, self.ioverlay_end):
      if ffcmds_list[i].create_out:
        self.deltat += ffcmds_list[i].part_deltat()

  def verify(self):
    if self.tvideo:
      tstart = read_datetime(self.tstart)
      dt = timedelta(seconds=self.deltat*self.frate)
      tend = tstart + dt
      tdur = datetime2timedelta(tend)
      stend = str(tend)
      sduration = str(timedelta(seconds=self.duration))
      if tdur.total_seconds() > self.duration:
        raise ValueError(f"{self.index} {self.ifname} overlay end time {stend} is greater than clip duration {sduration}")

  def update_index(self, ioverlay):
    self.ioverlay = ioverlay
 
  def blank_filter(self):
    self.voutname = f"vovl{self.index}"
    self.overlay_filters = f"color={colorKey}:s={self.width}x{self.height}:d={self.deltat},setsar=1[{self.voutname}]"

  def split_by_deltat(self, dt0):
    dt1 = self.deltat - dt0
    if dt1 < 0:
      raise ValueError(f"{self.index} overlay duration is incorrect {dt1}")
    ffovls = [None, None]
    tstart = read_datetime(self.tstart)
    ddt0 = timedelta(seconds=dt0*self.frate)
    if dt0 > 1e-3:
      ffovls[0] = deepcopy(self)
      ffovls[0].deltat = dt0
      ffovls[0].tstart = self.tstart
    if dt1 > 1e-3:
      ffovls[1] = deepcopy(self)
      ffovls[1].deltat = dt1
      ffovls[1].tstart = datetime2string(tstart + ddt0)
    return ffovls


  def ffmpeg_filter(self):
    if self.blank:
      self.blank_filter()
      return
    bkgnd = f"bkgnd{self.index}"
    deltat = self.deltat * self.frate
    vovlname = f"vovl{self.index}"
    filters_prefix = f"[{self.ioverlay}:v]"
    tmp_filters = []
    if self.tvideo:
      tmp_filters += [f"trim=start=0:end={deltat},setpts=(PTS-STARTPTS)*({1.0/self.frate})"]
    scale = self.scale
    sw,sh = 0,0
    if self.crop:
      if self.tvideo:
        cw = int(self.width*self.cropw/100)
        ch = int(self.height*self.croph/100)
        cx = int(self.width*self.cropx/100)
        cy = int(self.height*self.cropy/100)
      else:
        cw = int(self.iwidth*self.cropw/100)
        ch = int(self.iheight*self.croph/100)
        cx = int(self.iwidth*self.cropx/100)
        cy = int(self.iheight*self.cropy/100)
        sw = int(self.width*self.cropw/100)
        sh = int(self.height*self.croph/100)
        scale = True
      tmp_filters += [f"crop={cw}:{ch}:{cx}:{cy}"]
    if self.scale:
      sw = int(self.width*self.ovlw/100)
      sh = int(self.height*self.ovlh/100)
    if scale:
      tmp_filters += [f"scale={sw}:{sh}"]
    if not self.tvideo and not self.crop and not scale:
      tmp_filters += [f"scale={self.width}:{self.height}"]
    if not self.tvideo:
      tmp_filters += [f"setsar=1"]
    ox = int(self.ovlx*self.width/100)
    oy = int(self.ovly*self.height/100)
    filters = [filters_prefix +  ",".join(tmp_filters) + f"[{vovlname}]"]
    filters += [f"color={colorKey}:s={self.width}x{self.height}:d={self.deltat},setsar=1[{bkgnd}];[{bkgnd}][{vovlname}]overlay={ox}:{oy}[{vovlname}]"]
    self.overlay_filters = ";".join(filters)
    self.voutname = vovlname


def create_ffcmds(p, iline, index, bfadet=0.0, calcDur=True):
  dts2, frates = None, None
  index0 = 1
  fname = p[0]
  tcolor = False
  color = ""
  ifname = os.path.join(sourceFolder, fname)
  if fname == 'color':
    fname = ""
    ifname = ""
    index0 = 0
  frate = 1.0
  volume = 1.0
  fadet = 0.0
  fadeup = 0.0
  fadedown = 0.0
  ffcmds = []
  st0 = "00:00"
  st1 = "00:00"
  deltat = 0.0
  tvideo = True
  tsnap = False
  snapshot_name = ''
  itexts = []
  cropw, croph, cropx, cropy = 100.0, 100.0, 0.0, 0.0
  crop = False
  overlay_prev = False
  base = False
  ts_found,te_found = False,False
  trs, tre = None, None
  for i in range(index0, len(p), 2):
    if i+1 > len(p)-1:
      break
    key = p[i]
    value = p[i+1]
    if key == 'color':
      tcolor = True
      tvideo = False
      color = value
    if key == 'dt':
      tvideo = False
      deltat = float(value)
    if key == 'ts':
      st0 = value
      ts_found = True
    if key == 'te':
      st1 = value
      te_found = True
    if key == 'rs':
      trs = timedelta(seconds=float(value))
    if key == 're':
      tre = timedelta(seconds=float(value))
    if key == 'ss':
      st0 = value
      tsnap = True
      tvideo = False
      tcolor = False
      snapshot_name = os.path.join(snapshotsFolder, f"snapshot_{index}.jpg")
    if key == 'r':
      frate = float(value)
    if key == 'v':
      volume = float(value)
    if key == 'f':
      fadet = float(value)
    if key == 'u':
      fadeup = float(value)
    if key == 'd':
      fadedown = float(value)
    if key == 'text':
      itexts.append(value)
    if key == 'cropw':
      crop = True
      cropw = float(value)
    if key == 'croph':
      crop = True
      croph = float(value)
    if key == 'cropx':
      crop = True
      cropx = float(value)
    if key == 'cropy':
      crop = True
      cropy = float(value)
    if key == 'base':
      base = int(value) != 0
  if te_found and not ts_found:
    raise ValueError(f"{iline} start time not found but end time was for {fname}")
  if tcolor:
    crop = False
    tvideo = False
  if crop and (cropx < 0 or cropx + cropw > 100 or cropy < 0 or cropy + croph > 100):
    raise ValueError(f"{ifile} at {iline} incorrect crop values {cropx} {cropy} {cropw} {croph}")
  if not tvideo:
    frate = 1.0
    if not tcolor and not tsnap:
      ifname = os.path.join(imagesFolder, fname)
  t0 = read_datetime(st0)
  t1 = read_datetime(st1)
  dt = t1 - t0
  if tvideo:
    deltat = dt.total_seconds()/frate
  else:
    dt = timedelta(seconds=deltat)
    t1 = t0 + dt
  if fadeup > 0:
    bfadet = fadeup
  if fadedown > 0:
    fadet = fadedown
  if fadet < 0:
    raise ValueError(f"{iline} incorrect fade time {fadet} for file {fname}")
  bfdt = timedelta(seconds=bfadet*frate)
  efdt = timedelta(seconds=fadet*frate)
  if trs != None and bfadet > 0:
    if timedelta(seconds=bfadet) < trs:
      bfdt = timedelta(seconds=bfadet)
      trs -= bfdt
    else:
      trs = None
  if tre != None and fadet > 0:
    if timedelta(seconds=fadet) < tre:
      efdt = timedelta(seconds=fadet)
      tre -= efdt
    else:
      tre = None
  first = index == 0
  createSnapshot = tsnap
  if frate <= 1:
    trs = tre = None
  if bfadet > 0:
    ffcmd1 = FFCmd(iline, index, ifname, tvideo)
    index += 1
    ffcmd1.fadet = bfadet
    ffcmd1.frate = frate
    ffcmd1.volume = volume
    ffcmd1.tstart = datetime2string(t0)
    ffcmd1.tdelta = ':'.join(str(bfdt).split(':')[1:])
    ffcmd1.deltat = bfdt.total_seconds()/frate
    ffcmd1.fadeup = bfadet > 0
    ffcmd1.overlay = not first and ffcmd1.fadeup
    ffcmd1.overlay_black = first and ffcmd1.fadeup
    ffcmd1.tvideo = tvideo
    ffcmd1.cropw = cropw
    ffcmd1.croph = croph
    ffcmd1.cropx = cropx
    ffcmd1.cropy = cropy
    ffcmd1.crop = crop
    ffcmd1.tcolor = tcolor
    ffcmd1.color = color
    ffcmd1.base = base
    ffcmd1.tsnap = tsnap
    ffcmd1.createSnapshot = createSnapshot
    ffcmd1.snapshot_name = snapshot_name
    createSnapshot = False
    ffcmds.append(ffcmd1)
  dt2 = dt - bfdt - efdt
  if dt2.total_seconds() < 0:
    raise ValueError(f"fragment duration {dt2.total_seconds()} is incorrect for {fname} at {iline}")
  if dt2.total_seconds() > 0:
    dts2 = []
    frates = []
    if trs != None and dt2 > trs:
      dt2 -= trs
    else:
      trs = None
    if tre != None and dt2 > tre:
      dt2 -= tre
    else:
      tre = None
    if trs != None:
      dts2 += [trs]
      frates += [1]
    if dt2.total_seconds() > 0:
      dts2 += [dt2]
      frates += [frate]
    if tre != None:
      dts2 += [tre]
      frates += [1]
    tt0 = t0 + bfdt
    for dti, fratei in zip(dts2, frates):
      ffcmd2 = FFCmd(iline, index, ifname, tvideo)
      index += 1
      ffcmd2.frate = fratei
      ffcmd2.volume = volume
      ffcmd2.tstart = datetime2string(tt0)
      ffcmd2.itexts = itexts
      ffcmd2.tdelta =  ':'.join(str(dti).split(':')[1:])
      ffcmd2.deltat = dti.total_seconds()/fratei
      ffcmd2.tvideo = tvideo
      ffcmd2.cropw = cropw
      ffcmd2.croph = croph
      ffcmd2.cropx = cropx
      ffcmd2.cropy = cropy
      ffcmd2.crop = crop
      ffcmd2.tcolor = tcolor
      ffcmd2.color = color
      ffcmd2.tsnap = tsnap
      ffcmd2.base = base
      ffcmd2.createSnapshot = createSnapshot
      createSnapshot = False
      ffcmd2.snapshot_name = snapshot_name
      ffcmds.append(ffcmd2)
      tt0 += dti
  if fadet > 0:
    ffcmd3 = FFCmd(iline, index, ifname, tvideo)
    index += 1
    ffcmd3.fadet = fadedown
    ffcmd3.frate = frate
    ffcmd3.volume = volume
    ffcmd3.tstart = datetime2string(t1 - efdt)
    ffcmd3.tdelta = ':'.join(str(efdt).split(':')[1:])
    ffcmd3.deltat = efdt.total_seconds()/frate
    ffcmd3.tvideo = tvideo
    ffcmd3.create_out = False
    ffcmd3.cropw = cropw
    ffcmd3.croph = croph
    ffcmd3.cropx = cropx
    ffcmd3.cropy = cropy
    ffcmd3.crop = crop
    ffcmd3.tcolor = tcolor
    ffcmd3.color = color
    ffcmd3.tsnap = tsnap
    ffcmd3.base = base
    ffcmd3.createSnapshot = createSnapshot
    ffcmd3.snapshot_name = snapshot_name
    ffcmds.append(ffcmd3)
  if calcDur:
    for ffcmd in ffcmds:
      if not ffcmd.tvideo and ffcmd.create_out:
        ffcmd.calculateDuration()
  if bfadet > 0 or fadet > 0 or (dts2 != None and len(dts2) < 2):
    dts2, frates = None, None
  return index, ffcmds, fadet, dts2, frates

def create_ffsound(p, index):
  ffsnd = None
  tfade = 0.0
  volume = 0.0
  for i in range(1, len(p), 2):
    if p[i] == 'aend':
      return -1
    if i+1 >= len(p):
      break
    key = p[i]
    value = p[i+1]
    if key == 'ast':
      ffsnd = FFSound()
      ffsnd.tstart = ffsnd.tend = read_in_seconds(value)
    if key == 'sf':
      tfade = float(value)
    if key == 'v':
      volume = float(value)
  if ffsnd:
    ffsnd.tfade = tfade
    ffsnd.svolume = volume
    ffsnd.fname = os.path.join(soundsFolder, p[0])
    ffsnd.istart = index
    ffsnd.parseAudioInfo()
  return ffsnd
 
def create_ffoverlay(p, index):
  ffovl = None
  fname = p[0]
  tvideo = True
  tstart = None
  frate = 1.0
  cropw,croph,cropx,cropy, ovlx,ovly,ovlw,ovlh = 0.0,0.0,0.0,0.0, 0.0,0.0,0.0,0.0
  crop = False
  scale = False
  rsre = False
  i = 1
  while i <  len(p):
    if p[i] == 'ovlend':
      return -1
    if p[i] == "ovlim":
      tvideo = False
      ifname = os.path.join(imagesFolder, fname)
      ffovl = FFOverlay(ifname, tvideo)
      i += 1
      continue
    if p[i] == 'rsre':
      rsre = True
      i += 1
      continue
    if i+1 > len(p)-1:
      break
    key = p[i]
    value = p[i+1]
    i += 2
    if key == 'ovlts':
      tvideo = True
      ifname = os.path.join(sourceFolder, fname)
      ffovl = FFOverlay(ifname, tvideo)
      tstart = read_datetime(value)
    if key == 'r':
      frate = float(value)
    if key == 'cropw':
      crop = True
      cropw = float(value)
    if key == 'croph':
      crop = True
      croph = float(value)
    if key == 'cropx':
      crop = True
      cropx = float(value)
    if key == 'cropy':
      crop = True
      cropy = float(value)
    if key == 'ovlx':
      ovlx = float(value)
    if key == 'ovly':
      ovly = float(value)
    if key == 'ovlw':
      scale = True
      ovlw = float(value)
    if key == 'ovlh':
      scale = True
      ovlh = float(value)
  if crop and (cropx < 0 or cropx + cropw > 100 or cropy < 0 or cropy + croph > 100):
    raise ValueError(f"{ifname} at {index} incorrect crop values {cropx} {cropy} {cropw} {croph}")
  if ovlx < 0 or ovlx + ovlw > 100 or ovly < 0 or ovly + ovlh > 100:
    raise ValueError(f"{ifname} at {index} incorrect overlay values {ovlx} {ovly}")
  if not ffovl:
    return None
  ffovl.frate = frate
  ffovl.volume = 0.0
  if tstart:
    ffovl.tstart = datetime2string(tstart)
  ffovl.tvideo = tvideo
  ffovl.cropw = cropw
  ffovl.croph = croph
  ffovl.cropx = cropx
  ffovl.cropy = cropy
  ffovl.crop = crop
  ffovl.ovlx = ovlx
  ffovl.ovly = ovly
  ffovl.ovlw = ovlw
  ffovl.ovlh = ovlh
  ffovl.scale = scale
  ffovl.rsre = rsre
  ffovl.ioverlay_start = index
  return ffovl
 
def load_texts():
  with open(textsFileName, 'rt') as f:
    lines = f.readlines()
  texts = {}
  for line in lines:
    ltext = line.lstrip().rstrip()
    if len(ltext) == 0 or ltext[0] == '#':
      continue
    s = re.compile(r"([a-z_0-9]*)([\s]*[:]?[\s]*)([\'])(.*)([\'])(.*)", re.I).search(ltext)
    if not s:
      raise ValueError(f"error in texts file: {ltext}")
    txtId = s.groups()[0]
    if txtId == "":
      txtId = str(len(texts))
    ftxt = FFText(s.groups()[3].lstrip().rstrip())
    p = s.groups()[5].lstrip().rstrip().split()
    for i in range(0, len(p), 2):
      if i+1 > len(p)-1:
        break
      key = p[i]
      value = p[i+1]
      if key == 'ts':
        ftxt.tstart = float(value)
      if key == 'te':
        ftxt.tend = float(value)
      if key == 'size':
        ftxt.size0 = ftxt.size1 = int(value)
      if key == 'size0':
        ftxt.size0 = int(value)
      if key == 'size1':
        ftxt.size1 = int(value)
      if key == 'x':
        ftxt.x0 = ftxt.x1 = float(value)
      if key == 'y':
        ftxt.y0 = ftxt.y1 = float(value)
      if key == 'x0':
        ftxt.x0 = float(value)
      if key == 'y0':
        ftxt.y0 = float(value)
      if key == 'x1':
        ftxt.x1 = float(value)
      if key == 'y1':
        ftxt.y1 = float(value)
      if key == 'f':
        ftxt.fadet = float(value)
      if key == 'color':
        ftxt.color = value
      if key == 'av':
        ftxt.alignv0 = ftxt.alignv1 = value
      if key == 'ah':
        ftxt.alignh0 = ftxt.alignh1 = value
      if key == 'av0':
        ftxt.alignv0 = value
      if key == 'ah0':
        ftxt.alignh0 = value
      if key == 'av1':
        ftxt.alignv1 = value
      if key == 'ah1':
        ftxt.alignh1 = value
      if key == 'scolor':
        ftxt.scolor = value
      if key == 'shx':
        ftxt.shadowx = int(value)
      if key == 'shy':
        ftxt.shadowy = int(value)
      if key == 'st':
        ftxt.subtitle = int(value) != 0
      if key == 'os':
        ftxt.onscreen = int(value) != 0
    texts[txtId] = ftxt
  return texts

def read_define(defines, line):
  p = line.lstrip().rstrip().split()
  if len(p) < 3 or p[0] != "define":
    return defines
  var = p[1]
  val = p[2]
  defines[var] = val
  return defines

def apply_defines(defines, line):
  for var, val in defines.items():
    line = re.sub("{"+var+"}", val, line)
  return line

def generate_ffcmds_list(calcDur=True):
  texts = load_texts()
  index = 0
  fadet = 0.0
  icmd = 0
  isound = 0
  ioverlay = 0
  ffcmds_list = []
  ffsnds_list = []
  ffovls_list = []
  defines = {}
  dts2 = None
  frates = None
  with open(configFileName, 'rt') as f:
    parsed = []
    lines = f.readlines()
    for line in lines:
      l = line.lstrip().rstrip()
      p = []
      if len(l) == 0:
        parsed.append("")
        continue
      if l[0] == '#':
        defines = read_define(defines, l[1:])
        parsed.append("")
        continue
      l = apply_defines(defines, l)
      p = l.split()
      parsed.append(p)
    for i, p in enumerate(parsed):
      if len(p) == 0:
        continue
      s = create_ffsound(p, index)
      if s:
        if s == -1:
          ffsnd = ffsnds_list[-1]
          ffsnd.iend = index
        elif type(s) is FFSound:
          s.index = len(ffsnds_list)
          s.isound = isound
          isound += 1
          ffsnds_list.append(s)
        continue
      o = create_ffoverlay(p, index)
      if o:
        if o == -1:
          ffovl = ffovls_list[-1]
          ffovl.ioverlay_end = index
          if ffovl.tvideo and ffovl.rsre and ffovl.ioverlay_end - ffovl.ioverlay_start > 1:
            ovltstart = read_datetime(ffovl.tstart)
            ffovlsN = len(ffovls_list)
            istart, istop = ffovl.ioverlay_start, ffovl.ioverlay_end
            splitOvls = False
            for i in range(istart, istop):
              if ffcmds_list[i].tvideo and ffcmds_list[i].frate != ffovl.frate:
                splitOvls = True
                break
            if splitOvls:
              ovlnext = False
              for i in range(istart, istop):
                if not ffcmds_list[i].create_out:
                  continue
                if ovlnext:
                  ffovl1 = deepcopy(ffovl)
                  ffovls_list.append(ffovl1)
                ffovls_list[-1].ioverlay_start = i
                ffovls_list[-1].ioverlay_end = i + 1
                ffovls_list[-1].frate = ffcmds_list[i].frate
                ffovls_list[-1].tstart = datetime2string(ovltstart)
                ovltstart += timedelta(seconds=ffcmds_list[i].deltat_frate1())
                ovlnext = True
        elif type(o) is FFOverlay:
          o.index = len(ffovls_list)
          o.ioverlay = ioverlay
          ioverlay += 1
          ffovls_list.append(o)
        continue 
      r = create_ffcmds(p, i, index, fadet, calcDur)
      index, ffcmds, fadet, dts2, frates = r[0], r[1], r[2], r[3], r[4]
      for ffcmd in ffcmds:
        if not ffcmd.tcolor:
          ffcmd.icmd = icmd
          icmd += 1
      ffcmds_list += ffcmds
    ffcmds_list[-1].updateLast()
  width = videoWidth
  height = videoHeight
  vcodec = videoCodec
  asample_rate = audioSampleRate
  framerate = frameRate
  total_deltat = 0.0
  for ffcmd in ffcmds_list:
    if ffcmd.tvideo and ffcmd.base:
      width = ffcmd.width
      height = ffcmd.height
      asample_rate = ffcmd.asample_rate
      framerate = ffcmd.framerate
      break
  for ffcmd in ffcmds_list:
    ffcmd.texts = texts
    ffcmd.width = width
    ffcmd.height = height
    ffcmd.vcodec = vcodec
    ffcmd.asample_rate = asample_rate
    ffcmd.framerate = framerate
    if ffcmd.create_out:
      total_deltat += ffcmd.part_deltat()
  for ffovl in ffovls_list:
    fadet_i = ffcmds_list[ffovl.ioverlay_start].fadet
    if ffovl.rsre:
      continue
    if ffovl.ioverlay_start < len(ffcmds_list) and fadet_i > 0:
      ffovl.ioverlay_start += 1
      #print(f'ffovl.tstart(0)={ffovl.tstart}')
      tstart = read_datetime(ffovl.tstart) + timedelta(seconds=fadet_i)
      ffovl.tstart = datetime2string(tstart)
      #print(f'fadet={fadet_i}')
      #print(f'ffovl.tstart = {ffovl.tstart}')
    if ffovl.ioverlay_end > ffovl.ioverlay_start and ffovl.ioverlay_end-1 < len(ffcmds_list) and ffcmds_list[ffovl.ioverlay_end-1].fadet > 0:
      ffovl.ioverlay_end -= 1
  i = 0
  iprev = 0
  while i < len(ffovls_list):
    ffovl = ffovls_list[i]
    ffovl.width = width
    ffovl.height = height
    ffovl.vcodec = vcodec
    if ffovl.blank:
      raise IndexError(f"Overlays iteration error at {ffovl.index}. Should not be Blank")
    if ffovl.ioverlay_start > iprev:
      o = FFOverlay("", False)
      o.ioverlay_start = iprev
      o.ioverlay_end = ffovl.ioverlay_start
      iprev = ffovl.ioverlay_end
      o.blank = True
      o.width = width
      o.height = height
      ffovls_list.insert(i, o)
      i += 2
    else:
      iprev = ffovl.ioverlay_end
      i += 1
  if len(ffovls_list) > 0 and ffovls_list[-1].ioverlay_end < len(ffcmds_list):
    o = FFOverlay("", False)
    o.ioverlay_start = ffovl.ioverlay_end
    o.ioverlay_end = len(ffcmds_list)
    o.blank = True
    o.width = width
    o.height = height
    ffovls_list.append(o)
  i = 0
  iprev = 0
  while i < len(ffsnds_list):
    ffsnd = ffsnds_list[i]
    if ffsnd.silent:
      raise IndexError(f"Sounds iteration error at {ffsnd.index}. Should not be Silent")
    if ffsnd.istart > iprev:
      s = FFSound()
      s.istart = iprev
      s.iend = ffsnd.istart
      iprev = ffsnd.iend
      s.silent = True
      ffsnds_list.insert(i, s)
      i += 2
    else:
      iprev = ffsnd.iend
      i += 1
  if len(ffsnds_list) > 0 and ffsnds_list[-1].iend < len(ffcmds_list):
    s = FFSound()
    s.istart = ffsnd.iend
    s.iend = len(ffcmds_list)
    s.silent = True
    ffsnds_list.append(s)
  for i, ffsnd in enumerate(ffsnds_list):
    ffsnd.index = i
    ffsnd.calculate_deltat(ffcmds_list)
#    print(ffsnd)
  i = 0
  while i < len(ffsnds_list):
    ffsnd = ffsnds_list[i]
    ffsnds = ffsnd.split_by_fade()
    if ffsnds:
      del ffsnds_list[i]
      for s in ffsnds:
        ffsnds_list.insert(i, s)
        i += 1
    else:
      i += 1
  sound_deltat = 0.0
  for i, ffsnd in enumerate(ffsnds_list):
    ffsnd.index = i
    ffsnd.asample_rate = asample_rate
    sound_deltat += ffsnd.deltat
  ovls_deltat = 0.0
  for i, ffovl in enumerate(ffovls_list):
    ffovl.index = i
    ffovl.width = width
    ffovl.height = height
    ffovl.framerate = framerate
    ffovl.calculate_deltat(ffcmds_list)
    ovls_deltat += ffovl.deltat
  if len(ffsnds_list) > 0 and math.fabs(total_deltat - sound_deltat) > 0.001:
    raise RuntimeError(f"Total times of streams are different: total_deltat={total_deltat} sound_deltat={sound_deltat}")
  if len(ffovls_list) > 0 and math.fabs(total_deltat - ovls_deltat) > 0.001:
    raise RuntimeError(f"Total times of streams are different: total_deltat={total_deltat} overlays_deltat={ovls_deltat}")

  ovls_time = 0.0
  for ffovl in ffovls_list:
    if not ffovl.blank:
      cmds_time = 0.0
      for i in range(0, ffovl.ioverlay_start):
        if ffcmds_list[i].create_out:
          cmds_time += ffcmds_list[i].part_deltat()
      #print(f"overlay cmd index = {ffovl.ioverlay_start}, overlays time = {ovls_time}, cmd time = {cmds_time}")
    ovls_time += ffovl.deltat


  return ffcmds_list, ffsnds_list, ffovls_list

def split_fragments(ffcmds_list, ffovls_list):
  if fragment_size < 2:
    return [[ffcmds_list, ffovls_list]]
  fragments = []
  while len(ffcmds_list) > fragment_size:
    n = fragment_size
    if not ffcmds_list[n-1].create_out:
      n -= 1
      if not ffcmds_list[n-1].create_out:
        raise IndexError(f"two neighbour fragments in sequence don't generate output at {icurr}")
    ffcmds_curr = ffcmds_list[:n]
    del ffcmds_list[:n]
    cmds_duration = 0.0
    for ffcmd in ffcmds_curr:
      if ffcmd.create_out:
        cmds_duration += ffcmd.part_deltat()
    ovls_duration = 0.0
    ffovls_curr = []
    for i, ffovl in enumerate(ffovls_list):
      ovls_duration += ffovl.deltat
      if ovls_duration > cmds_duration:
        dt0 = ffovl.deltat - (ovls_duration-cmds_duration)
        if dt0 < -1e-5:
          print(f"ffovl.deltat={ffovl.deltat}, ovls_duration={ovls_duration}, cmds_duration={cmds_duration}")
          raise ValueError(f"duration of overlay fragment at {ffovl.index} is incorrect {dt0}")
        elif dt0 < 0:
          dt0 = 0
        ffovls = ffovl.split_by_deltat(dt0)
        del ffovls_list[i]
        ffovls_curr = ffovls_list[:i]
        if ffovls[0]:
          ffovls_curr.append(ffovls[0])
        del ffovls_list[:i]
        if ffovls[1]:
          ffovls_list.insert(0, ffovls[1])
        break
    fragments += [[ffcmds_curr, ffovls_curr]]
  if len(ffcmds_list) > 0:
    fragments += [[ffcmds_list,  ffovls_list]]
  return fragments


def cut_all_videos():
  ffcmds_list, _, _ = generate_ffcmds_list()
  for ffcmd in ffcmds_list:
    ffcmd.verify()
    ffcmd.cut_video_part()

def make_sound(ffsnds_list, osfile):
  if len(ffsnds_list) == 0:
    raise ValueError("no sound to merge")
  ffmpeg_cmds = [ffmpeg_name]
  ffmpeg_files = []
  ffmpeg_filters = []
  ffsnds_anames = []
  indexFile = 0
#  print("ffsnds")
  for i, ffsnd in enumerate(ffsnds_list):
    ffsnd.index = i
    ffsnd.update_index(indexFile)
    if not ffsnd.silent:
      ffmpeg_files += ffsnd.ffmpeg_file()
      indexFile += 1
  for ffsnd in ffsnds_list:
    ffsnd.ffmpeg_filter()
    ffmpeg_filters.append(ffsnd.sound_filter)
    ffsnds_anames.append(f"[{ffsnd.aoutname}]")
  asndname = ""
  if len(ffsnds_anames) > 0:
    n = len(ffsnds_anames)
    asndname = "asnd"
    ffsndconcat = ''.join(ffsnds_anames) + f"concat=n={n}:v=0:a=1[{asndname}]"
    ffmpeg_filters.append(ffsndconcat)
  ffmpeg_cmds += ffmpeg_files
  filters_str = ';'.join(ffmpeg_filters)
  ffmpeg_cmds += ['-filter_complex', filters_str]
  ffmpeg_cmds += ['-map', f"[{asndname}]", "-c:a", "aac",  osfile ]
  if not debug_no_ffmpeg_exec:
    subprocess.run(ffmpeg_cmds, cwd=projectFolder)
  ffcmd_str =  " ".join(ffmpeg_cmds)
#  print(ffcmd_str)


def merge_part(ffcmds_list, ffovls_list, framerate, ofile):
  ffmpeg_cmds = [ffmpeg_name]
  ffmpeg_files = []
  ffmpeg_filters = []
  ffcmds_vanames = []
  ffsnds_anames = []
  ffovls_vnames = []
  total_deltat = 0.0
  indexFile = 0
#  print(f"ffcmds part {ofile}")
  for i, ffcmd in enumerate(ffcmds_list):
    ffcmd.index = i
    ffcmd.update_index(indexFile)
    if ffcmd.create_out:
      total_deltat += ffcmd.part_deltat()
    ffcmd_file = ffcmd.ffmpeg_file()
    if ffcmd_file:
      indexFile += 1
      ffmpeg_files += ffcmd_file
#    print(ffcmd)
#  print("ffovls")
  overlay_deltat = 0.0
  for i, ffovl in enumerate(ffovls_list):
    ffovl.index = i
    ffovl.update_index(indexFile)
    if not ffovl.blank:
      ffmpeg_files += ffovl.ffmpeg_file()
      indexFile += 1
    overlay_deltat += ffovl.deltat
#    print(ffovl)
  if len(ffovls_list) > 0 and  math.fabs(total_deltat - overlay_deltat) > 0.001:
    raise RuntimeError(f"Times of streams are different: total_deltat={total_deltat} overlay_deltat={overlay_deltat}")
  for i, ffcmd in enumerate(ffcmds_list):
    if i > 0 and ffcmd.overlay and ffcmds_list[i-1].create_out:
      raise RuntimeError(f"Incorrect overlay at {i}. previous fragment could not be overlayed")
    ffcmd.ffmpeg_filter()
    ffmpeg_filters.append(ffcmd.video_filters)
    ffmpeg_filters.append(ffcmd.audio_filters)
    if ffcmd.create_out:
      ffcmds_vanames.append(f"[{ffcmd.voutname}]")
      ffcmds_vanames.append(f"[{ffcmd.aoutname}]")
  for ffovl in ffovls_list:
    ffovl.ffmpeg_filter()
    ffmpeg_filters.append(ffovl.overlay_filters)
    ffovls_vnames.append(f"[{ffovl.voutname}]")
  vovlname = ""
  if len(ffovls_vnames) > 0:
    n = len(ffovls_vnames)
    vovlname = "vovl"
    ffovlconcat = ''.join(ffovls_vnames) + f"concat=n={n}:v=1:a=0,colorkey={colorKey}[{vovlname}]"
    ffmpeg_filters.append(ffovlconcat)
  voutname,aoutname = "vout", "aout"
  n = len(ffcmds_vanames)//2
  fcmdconcat = ''.join(ffcmds_vanames) + f"concat=n={n}:v=1:a=1[{voutname}][{aoutname}]"
  ffmpeg_filters.append(fcmdconcat)
  if vovlname != "":
    ffvovlfilter = f"[{voutname}][{vovlname}]overlay[{voutname}]"
    ffmpeg_filters.append(ffvovlfilter)
  ffmpeg_cmds += ffmpeg_files
  filters_str = ';'.join(ffmpeg_filters)
  ffmpeg_cmds += ['-filter_complex', filters_str]
  ffmpeg_cmds += ['-map', f"[{voutname}]", '-map', f"[{aoutname}]", "-c:a", "aac", "-r", f"{framerate}", "-video_track_timescale", f"{videoTimebase}", ofile ]
  if not args.soundOnly and not debug_no_ffmpeg_exec:
    subprocess.run(ffmpeg_cmds, cwd=projectFolder)
  ffcmd_str =  " ".join(ffmpeg_cmds)
  #print(ffcmd_str)
#  print(f"{ofile} complex filter")
#  print(f"{filters_str}")
#  print(f"{ofile} total_deltat={total_deltat} overlay_deltat={overlay_deltat}")
  return total_deltat


#1
#00:00:0,000 --> 00:00:2,000
#This is the first sentence
#ffmpeg -i input.mp4 -i subtitle.en.srt -c copy -c:s mov_text -metadata:s:s:0 language=eng ouptut_english.mp4
def create_subtitles_file(ffcmds_list):
  tcurr = 0.0
  srtfileName = os.path.join(outputFolder, subtitlesName)
  print (srtfileName)
  subtitles = []
  index = 0
  for ffcmd in ffcmds_list:
    if not ffcmd.create_out:
      continue
    texts = []
    for i in ffcmd.itexts:
      fftxt = ffcmd.texts[i]
      if fftxt.subtitle:
        texts.append(fftxt.text)
    text = ' '.join(texts)
    if tcurr > 0.0:
      t0 = time2srttime(tcurr)
    else:
      t0 = time2srttime(tcurr + 1.0)
    tcurr += ffcmd.part_deltat()
    t1 = time2srttime(tcurr)
    if len(text) > 0:
      index += 1
      subtitles.append('\n'.join([f"{index}", f"{t0} --> {t1}", text]))
  text = '\n\n'.join(subtitles)
  if len(text) > 0:
    with open(srtfileName, 'wt') as f:
      f.write(text)
 

def merge_all_videos(ofile):
  cleanTemporaryFolder()
  ffcmds_list, ffsnds_list, ffovls_list = generate_ffcmds_list()
  framerate = frameRate
  asample_rate = audioSampleRate
  for ffcmd in ffcmds_list:
    ffcmd.verify()
#    print(ffcmd)
  if args.subtitles:
    create_subtitles_file(ffcmds_list)
  for ffovl in ffovls_list:
    ffovl.verify()
  for ffcmd in ffcmds_list:
    if ffcmd.tvideo and ffcmd.base:
      asample_rate = ffcmd.asample_rate
      framerate = ffcmd.framerate
      break 
  fragments = split_fragments(ffcmds_list[:], ffovls_list)
  filenames = []
  ffcmds_num = 0
  total_deltat = 0.0
  for i, frag in enumerate(fragments):
    ffile = os.path.join(temporaryFolder, "temp_" + str(i) + videoExt)
    filenames += [ffile]
    part_dt = merge_part(frag[0], frag[1], framerate, ffile)
    total_deltat += part_dt
    ffcmds_num += len(frag[0])
  listFile = os.path.join(temporaryFolder, "files.txt")
  with open(listFile, "wt") as f:
    for fnm in filenames:
      f.write(f"file '{fnm}'\n")
  ovfile = ofile
  if len(ffsnds_list) > 0:
    ovfile = os.path.join(temporaryFolder, "video_temp" + videoExt)
  ffmpeg_cmds = [ffmpeg_name, "-f", "concat", "-safe", "0", "-i", listFile, "-c:v", "copy", "-c:a", "aac", "-movflags", "faststart", ovfile]
  if not args.soundOnly and not debug_no_ffmpeg_exec:
    subprocess.run(ffmpeg_cmds, cwd=projectFolder)
#  print(" ".join(ffmpeg_cmds))
  if len(ffsnds_list) > 0:
    osfile = os.path.join(temporaryFolder, "sound_temp" + videoExt)
    make_sound(ffsnds_list, osfile)
    ffmpeg_cmds = [ffmpeg_name, "-i", ovfile, "-i", osfile, "-filter_complex", "[0:v]copy[vout];[0:a][1:a]amix=2:shortest[aout]", "-map", "[vout]", "-map", "[aout]", "-c:a", "aac", "-r", f"{framerate}", "-video_track_timescale", f"{videoTimebase}", "-movflags", "faststart", ofile]
    if not debug_no_ffmpeg_exec:
      subprocess.run(ffmpeg_cmds, cwd=projectFolder)
#    print(" ".join(ffmpeg_cmds))
  print("total fragments =", ffcmds_num, "framerate", framerate)
  print(f"Video length = {timedelta(seconds=total_deltat)}")
  total_deltat = 0.0
  sound_deltat = 0.0
  for ffcmd in ffcmds_list:
    if ffcmd.create_out:
      total_deltat += ffcmd.part_deltat()
#    if ffcmd.tvideo:
#      print("cmd volume=", ffcmd.volume)
  for ffsnd in ffsnds_list:
    sound_deltat += ffsnd.deltat
#    print("sound volume=", ffsnd.svolume)
  print(f"total video time = {total_deltat}, sound time = {sound_deltat}")

def youtube_encode(ifile, ofile):
  ffmpeg_cmds = [ffmpeg_name, "-i", ifile, "-vf", "format=yuv420p", "-force_key_frames", "'expr:gte(t,n_forced/2)'", "-c:v", "libx264", "-crf", "18", "-bf", "2", "-c:a", "aac", "-q:a", "1", "-ac", "2", "-ar", "48000", "-use_editlist", "0", "-movflags", "+faststart", ofile]
  subprocess.run(ffmpeg_cmds, cwd=projectFolder)
  #print(" ".join(ffmpeg_cmds))


def copySourceFiles(copyFolder):
  image_names = {}
  video_names = {}
  audio_names = {}
  ffcmds_list, ffsnds_list, ffovls_list = generate_ffcmds_list(False)
  for ffsnd in ffsnds_list:
    if len(ffsnd.fname) == 0 or ffsnd.silent:
      continue
    audio_names[os.path.basename(ffsnd.fname)] = ffsnd.fname
  for ffcmd in ffcmds_list:
    if len(ffcmd.ifname) == 0 or ffcmd.tcolor:
      continue
    if ffcmd.tvideo or ffcmd.tsnap:
      video_names[os.path.basename(ffcmd.ifname)] = ffcmd.ifname
    else:
      image_names[os.path.basename(ffcmd.ifname)] = ffcmd.ifname
  for ffovl in ffovls_list:
    if len(ffovl.ifname) == 0 or ffovl.blank:
      continue
    if ffovl.tvideo:
      video_names[os.path.basename(ffovl.ifname)] = ffovl.ifname
    else:
      image_names[os.path.basename(ffovl.ifname)] = ffovl.ifname
  for (root_path, dirs, files) in os.walk(copyFolder):
    for file in files:
      if file in files:
        if file in image_names:
          if not os.path.exists(os.path.join(imagesFolder, file)):
            shutil.copy2(os.path.join(root_path, file), os.path.join(imagesFolder, file))
            print("copied to", os.path.join(imagesFolder, file))
        elif file in video_names:
          if not os.path.exists(os.path.join(sourceFolder, file)):
            shutil.copy2(os.path.join(root_path, file), os.path.join(sourceFolder, file))
            print("copied to", os.path.join(sourceFolder, file))
        elif file in audio_names:
          if not os.path.exists(os.path.join(soundsFolder, file)):
            shutil.copy2(os.path.join(root_path, file), os.path.join(soundsFolder, file))
            print("copied to", os.path.join(soundsFolder, file))
 

def cleanWorkingFolder():
  for file in filter(lambda x: os.path.splitext(x)[1] == videoExt, os.listdir(workingFolder)):
    print('delete', os.path.join(workingFolder, file))
    os.remove(os.path.join(workingFolder, file))
  for file in filter(lambda x: os.path.splitext(x)[1] in snapshotsExt, os.listdir(snapshotsFolder)):
    print('delete', os.path.join(snapshotsFolder, file))
    os.remove(os.path.join(snapshotsFolder, file))


def printTimelines():
  ffcmds_list,_ ,_ = generate_ffcmds_list()
  deltat = 0.0
  timelines = {}
  nlines = 0
  for ffcmd in ffcmds_list:
    if not ffcmd.create_out:
      continue
    if not ffcmd.iline in timelines:
      timelines[ffcmd.iline] = [ffcmd.deltat, ffcmd.ifname, ffcmd.tstart]
    else:
      timelines[ffcmd.iline][0] += ffcmd.deltat
    nlines = max(ffcmd.iline, nlines)
  for i in range(0, nlines+1):
    if i in timelines:
      t = timelines[i]
    else:
      print(f"{i+1}: #")
      continue
    deltat += t[0]
    fname = os.path.basename(t[1])
    dt = datetime.strptime("00:00:00", "%H:%M:%S") + timedelta(seconds=deltat)
    sdt = dt.strftime("%M:%S")
    print(f"{i+1}: {sdt}: {fname} {t[2]}")

def printCommands():
  ffcmds_list,_ ,ffovls_list = generate_ffcmds_list()
#  print('cmdsN=',len(ffcmds_list), 'ovlsN=',len(ffovls_list))
  fragments = split_fragments(ffcmds_list, ffovls_list)
  ffcmds_list = reduce(lambda a, b: a + b, map(lambda x: x[0], fragments))
  ffovls_list = reduce(lambda a, b: a + b, map(lambda x: x[1], fragments))
  print(" -- commands")
  for i, ffcmd in enumerate(ffcmds_list):
      print(f"{i}: {ffcmd.to_string()}")
  print(" -- overlays")
  for i, ffovl in enumerate(ffovls_list):
    print(f"{i}: {ffovl.to_string()}")

def removeOldFile(fname):
  if os.path.exists(fname):
    os.remove(fname)

def webm2mp4(ifname, ofname):
  ffmpeg_cmds = [ffmpeg_name, "-fflags", "+genpts", "-i", ifname, "-r", f"{frameRate}", ofname]
  subprocess.run(ffmpeg_cmds)
  print(" ".join(ffmpeg_cmds))

if __name__ == "__main__":
#  try:
    ts = datetime.now()
    if args.webm:
      webm2mp4(args.inputFile, args.outputFile)
    if args.makeProject:
      make_project()
    if args.cleanTemp:
      cleanWorkingFolder()
    if args.removeOld:
      removeOldFile(os.path.join(outputFolder, outputFileName))
    if os.path.exists(args.copyFolder):
      copySourceFiles(args.copyFolder)
    if args.cutVideos:
      cut_all_videos()
    if args.mergeVideos:
      merge_all_videos( os.path.join(outputFolder, outputFileName) )
    if args.timeLines:
      printTimelines()
    if args.printCommands:
      printCommands()
    print(f"Calculation time: {datetime.now()-ts}")
#  except Exception as e:
#    print("error: ", e)

