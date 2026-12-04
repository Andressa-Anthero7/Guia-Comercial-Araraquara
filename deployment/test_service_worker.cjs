const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

function worker() {
  const handlers = {};
  const messages = [];
  const navigations = [];
  const context = {URL, self:{location:{origin:'https://example.test'},addEventListener:(kind,handler)=>handlers[kind]=handler,
    skipWaiting:async()=>{}, clients:{claim:async()=>{}}, registration:{showNotification:async(title,options)=>messages.push({title,...options})}},
    clients:{matchAll:async()=>[],openWindow:async url=>navigations.push(url)}};
  vm.runInNewContext(fs.readFileSync('frontend/public/sw.js','utf8'),context);
  return {handlers,messages,navigations};
}

test('push displays payload and click opens the review on the same origin',async()=>{
  const {handlers,messages,navigations}=worker();
  let pending;
  handlers.push({data:{json:()=>({title:'Avaliação',body:'Nova',url:'/backoffice/gestao/reviews/3'})},waitUntil:p=>pending=p});
  await pending;
  assert.equal(messages[0].title,'Avaliação');
  handlers.notificationclick({notification:{data:messages[0].data,close:()=>{}},waitUntil:p=>pending=p});
  await pending;
  assert.equal(navigations[0],'https://example.test/backoffice/gestao/reviews/3');
});

test('plain text still displays and an external link stays on the backoffice',async()=>{
  const {handlers,messages,navigations}=worker();
  let pending;
  handlers.push({data:{json:()=>{throw Error('text');},text:()=> 'Mensagem'},waitUntil:p=>pending=p});
  await pending;
  assert.equal(messages[0].body,'Mensagem');
  handlers.notificationclick({notification:{data:{url:'https://other.test/'},close:()=>{}},waitUntil:p=>pending=p});
  await pending;
  assert.equal(navigations[0],'https://example.test/backoffice');
});
