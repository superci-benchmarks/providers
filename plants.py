"""The mistakes swap.py plants to see whether a new tool finds what the project's own finds. One line each, so that the line says which.
Lint: j goes into any file, t into TypeScript only, u into .ts alone (in .tsx it doesn't parse), x into a file with JSX. What the project's own ESLint config says nothing about is not counted."""
LINT=[('j',l) for l in '''
export function planted1() { debugger; }
var planted2 = 1; export { planted2 };
export const planted3 = (a) => a == 1;
export function planted4() { let x = 1; return x; }
function planted5() { return 1; }
export function planted6(a) { if (a) { } }
export const planted7 = { a: 1, a: 2 };
export function planted8() { console.log('planted'); }
export function planted9(x) { switch (x) { case 1: x++; case 2: x--; } return x; }
export function planted10(a) { return a; a = 2; }
export async function planted11() { Promise.resolve(1).then(() => 2); }
export function planted12() { while (true) { } }
export const planted13 = (a) => { throw 'planted'; };
export function planted14(a) { a = 2; return a; }
export const planted15 = '\\d';
export const planted16 = async () => 1;
export const planted17 = { planted15: planted15 };
export const planted18 = (a) => typeof a === 'strin';
export const planted19 = (a) => { for (let i = 0; i < 10; i--) a++; return a; };
export const planted20 = (a) => a === NaN;
export class Planted21 { constructor() { } }
export const planted22 = (a) => (a ? true : false);
export const planted23 = (o) => o.hasOwnProperty('a');
export function planted24(a) { if (a) { return 1; } else { return 2; } }
export const planted25 = (a) => 'x' + a + 'y';
export const planted26 = new Array(1, 2, 3);
export const planted27 = (a) => a === a;
export const planted28 = (a) => { try { a(); } catch (error) { } };
export const planted29 = (a) => [].concat(...a.map((x) => { x + 1; }));
export const planted30 = (a) => a && a.b && a.b.c;
export const planted31 = (a) => { const b = a, b2 = b; return plantedNowhere(b2); };
export const planted32 = (a) => !!!a;
export const planted33 = new Promise(async (resolve) => { resolve(1); });
export const planted34 = [1, , 3];
export const planted35 = (a) => { if (a = 1) return a; };
export const planted36 = (a) => { switch (a) { case 1: let b = 1; return b; } };
export function planted37() { return arguments.length; }
export const planted38 = (a) => { for (const k in a) { a[k] = 1; } };
export const planted39 = (a) => a ? (a.b ? 1 : 2) : 3;
export const planted40 = eval('1');
'''.strip().split('\n')]+[('t',l) for l in '''
export const planted41 = (a: any) => a;
export const planted42 = (a: string | undefined) => a!;
export type Planted43 = {};
export interface Planted44 { }
export const planted45 = (a: Array<string>) => a;
export type Planted47 = { a: Function };
export const planted48: number = 1;
export namespace Planted49 { export const a = 1; }
export const planted50 = require('node:fs');
export enum Planted51 { A = 1, B = 1 }
export const planted52 = (a: string) => a as string;
export const planted53 = async (a: () => void) => { await a(); };
export const planted54 = (a: string[]) => { a.forEach(async (x) => { await Promise.resolve(x); }); };
export const planted55 = (a: object) => `${a}`;
'''.strip().split('\n')]+[('u',"export const planted46 = <string>'x';")]+[('x',l) for l in '''
export function Planted61() { if (Math.random() > 0.5) { useState(1); } return null; }
export function Planted62({ a }) { useEffect(() => { console.warn(a); }, []); return null; }
export const Planted63 = () => <div>{[1, 2].map((a) => <p>{a}</p>)}</div>;
export const Planted64 = () => <img src="x" />;
export const Planted65 = () => <a href="x" target="_blank" onClick={() => { }}>x</a>;
export const Planted66 = () => <PlantedNowhere />;
export const Planted67 = () => <div class="x" />;
export const Planted68 = () => <p>it's</p>;
'''.strip().split('\n')]
TYPES='''
export const planted1: number = 'a';
export const planted2 = Math.abs('a');
export const planted3 = ({ a: 1 }).b;
export const planted4 = (a) => a;
export const planted5 = (a: string | null) => a.length;
export const planted6 = Math.abs(1, 2);
export const planted7: { a: number; b: number } = { a: 1 };
export const planted8 = plantedNowhere;
export { a as planted9 } from 'planted-nowhere';
const planted10 = 1;
export function planted11(a: boolean): number | undefined { if (a) return 1; }
export const planted12 = (a: string[]) => a[0].length;
export const planted13: { a: number } = { a: 1, b: 2 };
export class Planted14 implements Iterable<number> { }
export const planted15 = (a: 'x') => a === 'y';
export class Planted16 extends Planted14 { a() { return 1; } } export class Planted17 extends Planted16 { a() { return 2; } }
export const planted18: { a?: number } = { a: undefined };
export const planted19: string[] = [1, 2];
export const planted20 = (a: unknown) => a.b;
export const planted21 = async (): string => 'a';
export const planted22 = (a: { readonly b: number }) => { a.b = 1; };
export const planted23 = ((): number => { })();
export const planted24 = new (class { private a = 1; })().a;
export const planted25: Promise<string> = Promise.resolve(1);
export const planted26 = <T extends string>(a: T) => a; planted26(1);
'''.strip().split('\n')
FORMAT={'.ts':'export   const planted  =  {a:1,b :2}\n','.tsx':'export   const planted  =  {a:1,b :2}\n','.js':'export   const planted  =  {a:1,b :2}\n','.jsx':'export   const planted  =  {a:1,b :2}\n','.mjs':'export   const planted  =  {a:1,b :2}\n','.mts':'export   const planted  =  {a:1,b :2}\n',
 '.css':'\n.planted{color:red;background:blue}\n','.scss':'\n.planted{color:red;background:blue}\n','.md':'\n*  planted\n*  planted\n\n\n\nplanted\n===\n','.mdx':'\n*  planted\n*  planted\n\n\n\nplanted\n===\n','.yml':'\nplanted:   { a:   1 }\n\n\n\nplanted2:    1\n','.yaml':'\nplanted:   { a:   1 }\n\n\n\nplanted2:    1\n','.html':'\n<div   class="planted"  ><p>x</p   ></div>\n','.vue':'\n<style   scoped>\n.planted{color:red}\n</style>\n','.json':None}
