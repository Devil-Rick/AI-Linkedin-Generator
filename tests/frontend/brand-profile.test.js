import test from "node:test";
import assert from "node:assert/strict";
import { analyzeSamples, formFrom, saveBody, saveProfile } from "../../frontend/src/lib/brand.js";

const id = "00000000-0000-4000-8000-000000000010";
const saved = {id, schema_version:1, version:3, name:"Release notes", enabled:true,
  explicit:{detail:"technical",preferred:["One detail","For example"]},
  background:{goals:["Explain trade-offs"],pillars:[],industry:"Software"}, approved:[], edited_evidence:[]};

test("profile save validates the exact acknowledged version and fields",async t=>{
  const body = saveBody(formFrom(saved), saved);
  assert.equal(body.expected_version,3);
  assert.deepEqual(body.settings.explicit,saved.explicit);
  let response={...saved,version:4};
  t.mock.method(globalThis,"fetch",async ()=>Response.json(response));
  assert.equal((await saveProfile(body)).version,4);
  for(const wrong of [saved,{...saved,version:4,enabled:false},{...saved,version:4,id:id.replace(/10$/,"11")}]){
    response=wrong;
    await assert.rejects(saveProfile(body),/invalid Brand DNA/);
  }
});
test("oversized writing samples never reach the server",async t=>{
  const fetch=t.mock.method(globalThis,"fetch",()=>{throw Error("unexpected");});
  for(const samples of [Array(6).fill("x"),["a".repeat(5001)],Array(4).fill("a".repeat(4000))]){
    await assert.rejects(analyzeSamples(samples),/Shorten/);
  }
  assert.equal(fetch.mock.callCount(),0);
});
