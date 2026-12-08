import {buildEpisode} from '/runtime/episode.js';

const response = await fetch(new URL('./direction/board.json', import.meta.url));
if (!response.ok) throw new Error('Missing prepared direction/board.json');
const episode = await response.json();
export const duration = episode.durationSeconds;
export const worldVersion = 6;
export const build = S => buildEpisode(S, episode, new URL('./art/', import.meta.url));
