// What every symbol in the formulas means, in plain words. In the text: <var data-s="v">v</var>, in MathML:
// <mi data-s="v">v</mi>. The colours by kind are in style.css.
export const SYMBOLS = {
  t: ['Time you hear it', 'When a sound reaches the microphone, in seconds.'],
  tau: ['Time it was sent', 'When that sound left the plane. Always earlier than when you hear it.'],
  f: ['The note you hear', 'The pitch at the microphone, in hertz: waves a second.'],
  f0: ['The plane’s own note', 'The pitch you would hear flying along with it. For a propeller: blades passing a point each second.'],
  fhi: ['The note before', 'The pitch heard while the plane is still far away and coming.'],
  flo: ['The note after', 'The pitch heard when the plane is far away again and leaving.'],
  c: ['Speed of sound', '343 metres a second in air at 20\u00a0°C.'],
  v: ['The plane’s speed', 'In metres a second. 100\u00a0m/s is 360\u00a0km/h.'],
  d: ['Closest distance', 'How far away the plane is when it is nearest to the microphone.'],
  R: ['Distance to the plane', 'From the microphone to where the plane was when the sound left it.'],
  rate: ['How fast the distance grows', 'In metres a second. Minus while the plane is coming, zero when it is closest, plus when it is leaving.'],
  x: ['A place', 'Any spot on the map where the microphone might have been.'],
  xhat: ['The answer', 'The place that fits best.'],
  S: ['The picture of the sound', 'How bright the picture is at one moment and one pitch: how far the sound stands out there from what is usual.'],
  k: ['Which line', 'Counts the falling lines in the recording: line 1, line 2, and so on.'],
  q: ['The share', 'Which part of a heard line lies on the curve that a plane would draw at this place: 0 is none of it, 1 is all.'],
  right: ['The right plane', 'How often the plane that really drew a line has such a share.'],
  luck: ['Luck', 'How often some other plane of the day, passing at some other moment, has such a share.'],
  points: ['Points', 'How much likelier one thing is than another, as a logarithm. With 2.3 points more it is ten times as likely.'],
  j: ['Which silent plane', 'Counts the planes that passed while the recording ran and that nobody heard.'],
  o: ['The odds of being heard', 'The chance that a plane passing like this is heard, divided by the chance that it isn’t.'],
  s: ['The sound itself', 'The air pressure at the microphone, thousands of numbers a second.'],
  w: ['The window', 'How much each number counts: little at the two ends of the short piece, fully in the middle.'],
  P: ['Where the plane is', 'Its position at one moment, from the flight data.'],
  u: ['The plane’s direction', 'An arrow of length one that points where the plane is heading.'],
  gap: ['The gap', 'The time between the two planes, as heard: 15 minutes and 19 seconds in our example.'],
  theta: ['The crossing angle', 'The angle at which the two lines cross on the map.'],
  sigma: ['The usual error', 'How far off a measurement typically is.'],
  p: ['The chance', 'How likely something is by luck alone, from 0 to 1.'],
  n: ['How many', 'The number of tries, places or planes.'],
  B: ['Best total so far', 'The most brightness any allowed line can have collected up to this point.'],
  T0: ['Time between two waves at the plane', 'One over the plane’s own note.'],
  E: ['Lucky ones to expect', 'How many wrong places would pass by luck alone, on average.'],
  dt: ['Error in the moment', 'How many seconds a measured moment is off.'],
  shift: ['How far a line is off', 'How many metres an error moves a line on the map.'],
  east: ['Metres east', 'How far east of the origin of the map.'],
  north: ['Metres north', 'How far north of the origin of the map.'],
  row: ['What one measurement says', 'How a measurement changes when the place moves a metre east or north.'],
  info: ['All measurements together', 'How firmly they hold the place, in every direction.'],
  hit: ['The true rate', 'How often the program would be right in the long run, from 0 (never) to 1 (always).'],
  hits: ['How many right', 'The number of recordings it placed rightly.'],
  hum: ['Evidence for the hum', 'How much louder the recording is at one moment and pitch than right beside it, added up over twelve multiples.'],
  off: ['How far off 60 hertz', 'The pitch minus 60 hertz. Never more than a few hundredths.'],
  mult: ['Which multiple', '1 is 60 hertz, 2 is 120, and so on up to 16, which is 960.'],
  loud: ['Power at this pitch', 'How much sound there is at this pitch and moment.'],
  around: ['Power around it', 'How much sound there is right beside this pitch, which is the noise.'],
  start: ['The start that is tried', 'When the recording began, if this guess is right.'],
  log: ['The line of the grid', 'How far its pitch was off 60 hertz at every moment of the day.'],
  usual: ['The usual evidence', 'The average at this pitch over the whole recording.'],
  wobble: ['How much it varies', 'How much the evidence at this pitch goes up and down.'],
  T: ['Time between two waves', 'One over the pitch, in seconds.'],
};

/** A symbol as it looks in a formula, by itself: el is one of the elements with data-s. */
export const glyph = el => {
  const math = document.createElementNS('http://www.w3.org/1998/Math/MathML', 'math');
  math.append(el.cloneNode(true));
  math.firstChild.classList.remove('lit');
  return math;
};
