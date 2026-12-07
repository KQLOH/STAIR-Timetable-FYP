'use strict';
const assert=require('assert/strict');
require('../frontend/js/upload.js');
const U=global.STAIRUpload,hash='a'.repeat(64);
const result={mime:'application/pdf',extraction:{source:{content_sha256:hash},evidence:[]},sourceGeometry:[{page:1,width:1700,height:2200,coordinate_space:'PIXELS'}],pdfPreview:{page:1,content_sha256:hash,geometry:{coordinate_origin:'TOP_LEFT',media_box:[0,0,612,792],crop_box:[0,0,612,792]}}};
const image={naturalWidth:1224,naturalHeight:1584,dataset:{page:'1',sourceSha256:hash}};
let checks=0;
const test=(name,fn)=>{fn();checks++;console.log('PASS '+name);};
const span=(space='PIXELS',page=1)=>({page,bbox:{x0:100,y0:800,x1:300,y1:1000,coordinate_space:space}});
test('200 DPI OCR maps onto the 144 DPI preview without y inversion',()=>{
 const b=U.sourcePreviewBox(span(),result,image);
 assert.equal(b.x0,72);assert.equal(b.y0,576);assert.equal(b.x1,216);assert.equal(b.y1,720);
});
test('native PDF points use the top-left pdfplumber frame',()=>{
 const b=U.sourcePreviewBox({page:1,bbox:{x0:50,y0:100,x1:150,y1:200,coordinate_space:'PDF_POINTS'}},result,image);
 assert.equal(b.x0,100);assert.equal(b.y0,200);assert.equal(b.y1,400);
});
test('crop and media offsets are preserved',()=>{
 const r={...result,sourceGeometry:[{page:1,width:1000,height:1200,coordinate_space:'PIXELS'}],pdfPreview:{...result.pdfPreview,geometry:{coordinate_origin:'TOP_LEFT',media_box:[-20,-10,580,790],crop_box:[30,90,530,690]}}};
 const im={...image,naturalWidth:1200,naturalHeight:1600};
 const b=U.sourcePreviewBox({page:1,bbox:{x0:0,y0:0,x1:1000,y1:1200,coordinate_space:'PIXELS'}},r,im);
 assert.deepEqual(b,{x0:100,y0:200,x1:1100,y1:1400});
});
test('wrong page, stale source and missing frame do not draw guessed boxes',()=>{
 assert.equal(U.sourcePreviewBox(span('PIXELS',2),result,image),null);
 assert.equal(U.sourcePreviewBox(span(),result,{...image,dataset:{page:'1',sourceSha256:'b'.repeat(64)}}),null);
 assert.equal(U.sourcePreviewBox(span(),{...result,sourceGeometry:[]},image),null);
});
test('selected class uses its cell, not another class or shared headers',()=>{
 const entries=[{evidence_id:'dated-cell:selected',page:1,raw_text:'TEST1001 (T)',bbox:span().bbox},{evidence_id:'dated-cell:other',page:1,raw_text:'TEST1001 (T)',bbox:{...span().bbox,y0:1200,y1:1400}},{evidence_id:'dated-header:day',page:1,raw_text:'Saturday',bbox:{...span().bbox,x0:0,x1:50}}];
 const event={revision:{content:{course_code:'TEST1001'},observations:[{field_name:'course_code',evidence_ids:['dated-cell:selected','dated-header:day']} ]}};
 const matches=U.eventRegions(event,{...result,extraction:{...result.extraction,evidence:entries}});
 assert.equal(matches.length,1);assert.equal(matches[0].region.region_id,'dated-cell:selected');
});
console.log(JSON.stringify({passed:checks,failed:0}));
