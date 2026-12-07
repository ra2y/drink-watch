const assert = require('node:assert');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('dashboard/zone_editor/index.html', 'utf8').split('<script>')[1].split('</script>')[0];
const nodes = {};
const ctx = {clearRect(){},drawImage(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},stroke(){},arc(){},fill(){}};
for (const id of ['video','canvas','till','drink','clear','save','message']) nodes[id] = {className:'',textContent:'',readyState:0};
nodes.canvas.getContext=()=>ctx;
let listener, messages=[];
class Peer {
 constructor(){this.iceGatheringState='complete';this.localDescription={sdp:'offer'};}
 addTransceiver(){} async createOffer(){return {type:'offer',sdp:'offer'}} async setLocalDescription(){} async setRemoteDescription(value){this.answer=value} close(){}
}
const window={addEventListener(type,handler){if(type==='message')listener=handler},parent:{postMessage(value){messages.push(value)}}};
const document={getElementById:id=>nodes[id],body:{scrollHeight:100}};
vm.runInNewContext(source,{window,document,RTCPeerConnection:Peer,requestAnimationFrame(){},Math,Date});
listener({data:{type:'streamlit:render',args:{width:100,height:100,zones:{till_zone:[[0,0],[1,0],[1,1],[0,1]],bartender_zone:[[0,0],[1,0],[1,1],[0,1]]}}}});
nodes.save.onclick();
assert(messages.some(message=>message.value && message.value.type==='zones'));
const editedZones={till_zone:[[2,2],[8,2],[8,8],[2,8]],bartender_zone:[[1,1],[9,1],[9,9],[1,9]]};
listener({data:{type:'streamlit:render',args:{width:100,height:100,zones:editedZones}}});
nodes.save.onclick();
const latestSave=messages.filter(message=>message.value && message.value.type==='zones').at(-1);
assert.deepStrictEqual(JSON.parse(JSON.stringify(latestSave.value.zones)),editedZones,
  'saving after refreshed zone props should persist the latest edited zones');
nodes.drink.onclick();
nodes.clear.onclick();
nodes.save.onclick();
assert.strictEqual(nodes.message.textContent,'Each zone needs four corners.');
setImmediate(()=>assert(messages.some(message=>message.value && message.value.type==='offer')));
