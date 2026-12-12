import test from 'node:test';
import assert from 'node:assert/strict';
import {simulate} from '../services/replenishment.ts';

test('Ejemplo de referencia, tránsito y compromisos',()=>{
  const scenario=simulate(180,30,20,3,7,2,0,0,1500);
  assert.equal(scenario.quantity,52);
  assert.equal(scenario.investment,78000);
  assert.equal(scenario.safety,12);
  assert.equal(scenario.reorderPoint,30);
  assert.equal(simulate(180,30,20,3,7,2,20,5,1500).quantity,37);
});
test('Stock suficiente, demanda cero y redondeo en unidades',()=>{
  assert.equal(simulate(180,30,80,3,7,2,0,0,1500).quantity,0);
  assert.equal(simulate(0,30,10,3,7,2,0,0,1500).coverage,null);
  assert.equal(simulate(1,3,0,0,1,0,0,0,100).quantity,1);
});
