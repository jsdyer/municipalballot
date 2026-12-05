import test from 'node:test';
import assert from 'node:assert/strict';
import { matches, normalise } from '../web/model.mjs';
test('matches all terms regardless of case and accent', () => {
  const row = { t: 'Montréal Public Art', s: 'Patrick Coutu', a: 'Montréal', k: 'Source', d: [] };
  assert.equal(matches(row, 'montreal coutu'), true);
  assert.equal(matches(row, 'montreal toronto'), false);
  assert.equal(matches(row, ''), true);
});
test('treats markup as plain searchable text', () => {
  assert.equal(matches({ t: '<img>', d: [] }, '<img>'), true);
  assert.equal(normalise('Québec'), 'quebec');
});
import { electionYear, filterRecords, orderRaces } from '../web/model.mjs';
test('year selection uses the election year, even with a ward or a vote total resembling a year',()=>{
  const races=[{t:'Langley Councillor, 2022 · Ward 5',k:'2026 votes'}, {year:2026,a:'Langley City',office:'Mayor'}];
  assert.equal(electionYear(races[0]),'2022');
  assert.deepEqual(filterRecords(races,'','2026','Langley City'),[races[1]]);
  assert.equal([...races].sort(orderRaces)[0].year,2026);
});
