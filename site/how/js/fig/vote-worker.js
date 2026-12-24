// Chapter "country": counts the votes of spots beside the page, one after the other. In: {id, pin}. Out: {id, answer}, see vote-count.js.
import {flyby} from '../lib/flyby.js';
import {count} from './vote-count.js';

const loaded = flyby();
self.onmessage = async ({data: {id, pin}}) => self.postMessage({id, answer: count(await loaded, pin)});
