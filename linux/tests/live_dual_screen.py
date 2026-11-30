"""Opt-in live regression for this host: two side-by-side 1920px displays.
Requires evdev/uinput; moves the pointer and opens/closes Pasto. Do not run
while interacting with the desktop. Does not type or click.
"""
import subprocess,json,ast,time,evdev
base=['gdbus','call','--session','--dest','io.github.sixtyke.Pasto','--object-path','/io/github/sixtyke/Pasto','--method']
def call(m,*a):return ast.literal_eval(subprocess.check_output(base+['io.github.sixtyke.Pasto.'+m,*a],text=True))
def state():return json.loads(call('State')[0])
def hide():
 if state()['visible']:call('Toggle');time.sleep(.15)
u=evdev.UInput({evdev.ecodes.EV_REL:[evdev.ecodes.REL_X,evdev.ecodes.REL_Y],evdev.ecodes.EV_KEY:[evdev.ecodes.BTN_LEFT]},name='Pasto screen verification')
time.sleep(.4)
try:
 for side,delta in [('left',-6000),('right',6000),('left',-6000),('right',6000)]:
  hide();u.write(evdev.ecodes.EV_REL,evdev.ecodes.REL_Y,-6000);u.syn();time.sleep(.1);u.write(evdev.ecodes.EV_REL,evdev.ecodes.REL_Y,400);u.syn();u.write(evdev.ecodes.EV_REL,evdev.ecodes.REL_X,delta);u.syn();time.sleep(.25)
  call('Show');time.sleep(.7);s=state();g=s['geometry'];print(side,g)
  assert s['visible'],s
  assert (g[0]<1920 if side=='left' else g[0]>=1920),(side,g)
 print('PASS: four alternating real-pointer screen invocations')
finally:hide();u.close()
