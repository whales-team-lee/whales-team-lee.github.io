import {SCENES,PER_SCENE,ROUND,sceneName,isNight,DEFAULT_BG,type Scene} from './scenes'
/** 트리플매치 배경 순서: 마린커넥트와 겹치지 않게 난파선부터. 우리바다 8장은 같은 구간(151~350)에서 순서만 바꾸고, 판타지 바다는 마지막 */
export const ORDER=[15,16,17,18,19,20, 12,11,14,13,10,9,8,7, 21,22,23,2,3,4,5,6,1,24,25]
export const tmSceneOf=(n:number):Scene|undefined=>n>=1?SCENES[ORDER[Math.floor(((n-1)%ROUND)/PER_SCENE)]-1]:undefined
export const tmStageName=(n:number)=>sceneName(tmSceneOf(n),isNight(n))
export const tmStageBg=(n:number)=>{const s=tmSceneOf(n);return s?(isNight(n)?s.night:s.bg):DEFAULT_BG}
