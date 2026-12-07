// Runs the page's own obScan (Plan 2) on a bars json file -> trades json. Research only.
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
const a=src.indexOf('function obScan(');let i=src.indexOf('{',a),dep=0;for(;i<src.length;i++){if(src[i]==='{')dep++;else if(src[i]==='}'){dep--;if(!dep)break}}
const obScan=new Function(src.slice(a,i+1)+';return obScan')();
const b=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const r=obScan(b,b[b.length-1].t+400*864e5);
fs.writeFileSync(process.argv[4],JSON.stringify(r.tr));console.log('ob trades',r.tr.length);
