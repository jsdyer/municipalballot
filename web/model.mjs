export function normalise(value) {
  return String(value ?? '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('en-CA');
}
export function searchTokens(value) {
  return normalise(value).trim().split(/\s+/).filter(Boolean);
}
export function recordText(record) {
  return normalise([record.t, record.s, record.a, record.k, ...(record.d || []).flat()].join(' '));
}
export function matches(record, query) {
  const text = record._search || recordText(record);
  return searchTokens(query).every(token => /^\d{4}$/.test(token) ? electionYear(record)===token : text.includes(token));
}

export function electionYear(record) {
  return String(record.year ?? record.t?.match(/, (\d{4})(?: ·|$)/)?.[1] ?? '');
}
export function filterRecords(records, query, year, place) {
  return records.filter(r => (!place || r.a === place) && (!year || electionYear(r) === year) && matches(r,query));
}
export function orderRaces(a,b) {
  const priority = r => ({mayor:0,councillor:1,'school trustee':2}[r.office?.toLowerCase()] ?? 3);
  return Number(electionYear(b))-Number(electionYear(a)) || priority(a)-priority(b);
}
