export type T={id:number,x:number,y:number,z:number,k:string,special?:string,unlockCount?:number}
export type Built={tiles:T[],solution:number[],type:string,large?:boolean,difficulty:number}
declare const E:{kinds:string[],profile(stage:number):object,score(p:object,x:number,y:number,w:number,h:number,z?:number):number,rng(s:number):()=>number,shuffle<A>(a:A[],r?:()=>number):A[],covers(u:T,t:T):boolean,blocked(t:T,b:T[]):boolean,order(b:T[],r?:()=>number):T[],
 build(stage:number,test?:boolean,all?:boolean,attack?:boolean):Built,repair(b:T[],tray:T[],reserve:T[],r?:()=>number):boolean,counts(a:T[]):Record<string,number>,
 immediateMatchPossible(b:T[],tray:T[],reserve:T[]):boolean,legal(t:T,b:T[],m?:Record<string,number>,n?:number):boolean,specialLocked(t:T,b:T[],m?:Record<string,number>,n?:number):boolean,simulate(b:Built):{ok:boolean}}
export default E
