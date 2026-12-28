export const choices = {
  tone: ["Writing tone", "direct", "conversational", "formal"],
  post_length: ["Post length", "short", "medium", "long"],
  detail: ["Technical detail", "overview", "balanced", "technical"],
  first_person: ["First-person usage", "avoid", "occasional", "frequent"],
  sentence: ["Sentence structure", "short", "varied", "longer"],
  paragraph: ["Paragraph structure", "short", "varied", "longer"],
  narrative: ["Narrative style", "story", "explanation"],
  opening: ["Opening style", "statement", "question", "anecdote"],
  ending: ["Ending style", "statement", "question", "reflective"],
  emoji: ["Emoji usage", "avoid", "sparing"],
  hashtags: ["Hashtag usage", "avoid", "sparing"],
};
const lines = value => (value || "").split("\n").map(s => s.trim()).filter(Boolean);
export const lengthOf = text => Array.from(text).length;
const invalid = () => { throw new Error("The server returned an invalid Brand DNA response."); };
const object = value => value && typeof value === "object" && !Array.isArray(value);
const strings = value => Array.isArray(value) && value.every(s => typeof s === "string");
const evidence = e => object(e) && ["closing_question","first_person"].includes(e.metric) &&
  Number.isInteger(e.support) && Number.isInteger(e.eligible) && e.support >= 2 && e.eligible <= 5 &&
  e.support <= e.eligible && Array.isArray(e.samples) && e.samples.length === e.support &&
  e.samples.every(n => Number.isInteger(n) && n > 0 && n <= 5);
const suggestion = s => object(s) && evidence(s.evidence) &&
  (s.field === "ending" && s.value === "question" && s.evidence.metric === "closing_question" ||
   s.field === "first_person" && s.value === "occasional" && s.evidence.metric === "first_person");

function profile(data) {
  if (!object(data) || !/^[a-f0-9-]{36}$/i.test(data.id) || data.schema_version !== 1 ||
      !Number.isSafeInteger(data.version) || data.version < 1 || typeof data.enabled !== "boolean" ||
      typeof data.name !== "string" || !object(data.explicit) || !Array.isArray(data.approved) ||
      !data.approved.every(suggestion) || !Array.isArray(data.edited_evidence) ||
      !data.edited_evidence.every(evidence)) invalid();
  for (const [key,value] of Object.entries(data.explicit)) {
    if (["preferred","avoided"].includes(key) ? !strings(value) : !choices[key]?.slice(1).includes(value)) invalid();
  }
  if (data.background != null && (!object(data.background) ||
      Object.entries(data.background).some(([key,v]) => ["goals","pillars"].includes(key) ?
        !strings(v) : typeof v !== "string"))) invalid();
  return data;
}

async function request(method, body, signal, suffix = "") {
  const response = await fetch("/api/brand-dna" + suffix, {
    method, signal, cache:"no-store", headers: body ? {"Content-Type":"application/json"} : {},
    body: body && JSON.stringify(body),
  });
  if (response.status === 204 && method === "DELETE") return;
  if (!response.ok) {
    const message = response.status === 409 ? "This profile changed in another session. Your edits are still here."
      : response.status === 422 ? "Check the field limits and remove duplicate or conflicting expressions."
      : "Brand DNA is unavailable. Check the local service and try again.";
    throw Object.assign(new Error(message), {status:response.status});
  }
  const data = await response.json();
  if (suffix) return data;
  if (method === "GET" && data === null) return null;
  if (method === "DELETE") invalid();
  return profile(data);
}

export const readProfile = signal => request("GET", undefined, signal);
export const resetProfile = (record, signal) => request("DELETE", {
  id: record.id, expected_version: record.version,
}, signal);

export function formFrom(record) {
  const form = {name:record?.name ?? "", enabled:record?.enabled ?? false,
    approved:record?.approved ?? [], edited_evidence:record?.edited_evidence ?? []};
  for (const [key,value] of Object.entries({...record?.explicit, ...record?.background})) {
    form[key] = Array.isArray(value) ? value.join("\n") : value;
  }
  return form;
}

export function saveBody(form, record) {
  const name = form.name.trim();
  if (!name || lengthOf(name) > 80) throw new Error("Enter a profile name of up to 80 characters.");
  const explicit = {}, background = {};
  for (const field of Object.keys(choices)) if (form[field]) explicit[field] = form[field];
  for (const field of ["role","industry","audience"]) {
    if (form[field]?.trim()) background[field] = form[field].trim();
  }
  for (const field of ["preferred","avoided","goals","pillars"]) {
    const values = lines(form[field]);
    const max = ["preferred","avoided"].includes(field) ? 40 : 120;
    if (values.length > 5 || values.some(s => lengthOf(s) > max))
      throw new Error("Use up to five lines, each at most " + max + " characters, for " + field + ".");
    if (values.length) (max === 40 ? explicit : background)[field] = values;
  }
  return {name, enabled:form.enabled, id:record?.id, expected_version:record?.version ?? 0,
    settings:{explicit, approved:form.approved, edited_evidence:form.edited_evidence,
      background:Object.keys(background).length ? background : undefined}};
}

export async function saveProfile(body, signal) {
  const saved = await request("PUT", body, signal);
  if ((body.id && body.id !== saved.id) || saved.version !== body.expected_version + 1 ||
      JSON.stringify(saveBody(formFrom(saved), null)) !==
      JSON.stringify({...body, id:undefined, expected_version:0})) invalid();
  return saved;
}

export async function analyzeSamples(samples, signal) {
  if (samples.length > 5 || samples.some(s => lengthOf(s) > 5000) ||
      samples.reduce((n,s) => n + lengthOf(s), 0) > 15000) throw new Error("Shorten your samples before analysis.");
  const data = await request("POST", {permission:true, samples}, signal, "/analyze");
  if (!["ready","insufficient_evidence"].includes(data?.status) || !Array.isArray(data.samples) ||
      data.samples.length !== samples.length || !Number.isInteger(data.eligible_count) ||
      !Array.isArray(data.suggestions) || !data.suggestions.every(suggestion) ||
      !object(data.aggregate?.patterns) || !object(data.aggregate?.numeric) ||
      !object(data.explanations) || !strings(data.limitations)) invalid();
  for (const row of data.samples) {
    if (!Number.isInteger(row?.sample) || !["eligible","too_short","duplicate","empty","no_words"].includes(row.status)) invalid();
    if (["eligible","too_short"].includes(row.status) &&
        !["word_count","sentence_count","paragraphs","first_person","questions","hashtags","average_sentence_length"].every(k => Number.isFinite(row.metrics?.[k]))) invalid();
  }
  if (data.eligible_count && !Number.isFinite(data.aggregate.numeric.word_count?.median)) invalid();
  if (data.eligible_count >= 2 && ["first_person","closing_question"].some(key=>
    !Number.isInteger(data.aggregate.patterns[key]?.support))) invalid();
  if (data.suggestions.some(s=>typeof data.explanations[s.field]!=="string")) invalid();
  return data;
}
