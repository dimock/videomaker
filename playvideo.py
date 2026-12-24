#!/usr/bin/python

import os, string, os.path, sys, re, argparse, subprocess, shutil, math, vlc, time
from tkinter import *
from datetime import datetime, timedelta

projectsFolder = ""
outputFile = ""
inputName = ""

parser = argparse.ArgumentParser("Player based on VLC. writes video fragments timestamps to text file")
parser.add_argument('-i', help='Input video file', type=str, dest='inputFile', required=True)
parser.add_argument('-o', help='Output text file', default="fragments.txt", type=str, dest='outputFile')
parser.add_argument('-pn', help='Project name', default='proj1', type=str, dest='projectName')

args = parser.parse_args(sys.argv[1:])
width, height = 800, 600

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
      if key == "PLAYER_WIDTH":
        width = int(value)
      if key == "PLAYER_HEIGHT":
        height = int(value)

outputFile = os.path.join(projectsFolder, args.projectName, args.outputFile)
print(projectsFolder)
inputName = os.path.basename(args.inputFile)
print(inputName)

instance = vlc.Instance('--avcodec-skiploopfilter=4', '--avcodec-hw=none', '--file-caching=2500', '--avcodec-threads=2')

player =instance.media_player_new()
text_id = -1
canvas = None
wnd = None
speed = 1
start_rec = False
mainwnd = None
slider = None
sliderVar = None

def restore_player():
  state =  player.get_state()
  if state != vlc.State.Playing and state != vlc.State.Paused:
    player.set_media(media)
    player.play()
    print(state)

def write_fragment(event):
  global start_rec
  with open(outputFile, "at") as f:
    t = player.get_time()
    dt = datetime.fromtimestamp(t / 1000.0)
    txt = dt.strftime("%M:%S")
    x = "ts" if not start_rec else "te"
    if not start_rec:
      f.write(inputName)
    f.write(f" {x} {txt}")
    if start_rec:
      f.write(" v {MAIN_VOLUME} r 1 f 0.5\n")
    start_rec = not start_rec


def forward(event):
  global speed
  speed = 1
  player.set_rate(speed)
  l = media.get_duration()
  t = player.get_time()
  t += 30000
  if t >= l:
    t = l - 1
  p = float(t)/float(l)
  print(p)
#  is_pause = not player.is_playing()
#  if is_pause: 
#    player.set_pause(False)
#  if not player.is_playing():
#    player.set_media(media)
#    player.play()
  player.set_position(p)
  restore_player()
#  player.set_pause(is_pause)

def backward(event):
  global speed
  speed = 1
  player.set_rate(speed)
  l = media.get_duration()
  t = player.get_time()
  t -= 30000
  if t < 0:
    t = 0
  p = float(t)/float(l)
  print(p)
#  is_pause = not player.is_playing()
#  if is_pause:
#    player.set_pause(False)
#  if not player.is_playing():
#    player.set_media(media)
#    player.play()
  player.set_position(p)
  restore_player()
#  player.set_pause(is_pause)

def speed_inc(event):
  global speed
  speed += 1
  if speed > 4:
    speed = 4
  player.set_rate(speed)
  restore_player()

def speed_dec(event):
  global speed
  speed -= 1
  if speed < 1:
    speed = 1
  player.set_rate(speed)
  restore_player()


def update():
    # do things
  global speed
  t = player.get_time()
  dt = datetime.fromtimestamp(t / 1000.0)
  txt = dt.strftime("%M:%S") + f" ({speed})"
  color = "blue" if not start_rec else "red"
  canvas.itemconfig(text_id, text=txt, fill=color)
  l = media.get_duration()
  t = player.get_time()
  p = float(t)/float(l)
  n = min(max(0, int(p*100)), 100)
  sliderVar.set(n)
  restore_player()
  wnd.after(1000, update) 

def toggle_pause(event):
  pause = player.is_playing()
  player.set_pause(pause)
  print('toggle_pause')
  restore_player()
#  txt = "Pause" if pause else "Playing"
#  canvas.itemconfig(text_id, text=txt)

def onSlider(event):
  global speed
  speed = 1
  player.set_rate(speed)
  #print("onSlider")
  p = sliderVar.get()/100.0
  player.set_position(p)
  restore_player()

def playStart():
  global text_id, media, canvas, player, wnd, mainwnd, slider, sliderVar
  mainwnd = Tk()

  wnd = Frame(mainwnd)
  mainwnd.bind('<space>', toggle_pause)
  mainwnd.bind('<Right>', forward)
  mainwnd.bind('<Left>', backward)
  mainwnd.bind('<s>', write_fragment)
  mainwnd.bind('<bracketleft>', speed_dec)
  mainwnd.bind('<bracketright>', speed_inc)
  
  mainwnd.geometry(f"{width}x{height}")
  wnd.pack(fill=BOTH,expand=YES)
 
  sliderVar = DoubleVar()
  slider = Scale(mainwnd, from_=0, to=100,tickinterval=10, orient=HORIZONTAL, variable=sliderVar, command=onSlider)
  sliderVar.set(0)
  slider.pack(fill=X)

  canvas = Canvas(wnd, width=150, height=40, bg='#FFFFFF')
  canvas.pack(anchor=NE)
  text_id  = canvas.create_text(80, 20, text="TIME", font=("Arial", 24), fill="blue")
  
  player.set_xwindow(wnd.winfo_id())
  media = instance.media_new(args.inputFile)
  
  
  player.set_media(media)
  
  player.set_rate(speed)
  player.play()
  update()
  wnd.mainloop()


if __name__ == "__main__":
  playStart()

