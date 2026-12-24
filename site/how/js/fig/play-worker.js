// Chapter "play": does the work beside the page, so that the picture keeps moving. In: a task. Out: its steps, as they are done.
import {makeSky, record, finish, soft} from './play-world.js';
import {solve} from './play-solve.js';

self.onmessage = ({data: {world, pin, start, hiss, seed, range}}) => {
  const sky = makeSky(world), sound = finish(record(sky, pin, start, {hiss, seed}));
  for (const step of solve(sound, sky, range)) if (step) self.postMessage(step);
  self.postMessage({step: 'sound', sound: soft(sound)}, [sound.buffer]);
};
