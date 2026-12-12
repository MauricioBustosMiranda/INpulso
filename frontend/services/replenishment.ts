export function simulate(units:number, days:number, available:number, lead:number, cycle:number,
                         buffer:number, transit:number, reserved:number, cost:number) {
  const demand=units/days;
  const safety=demand*buffer;
  const target=units*(lead+cycle+buffer)/days;
  const position=available+transit-reserved;
  const quantity=Math.max(0,Math.ceil(target-position));
  return {demand,safety,target,quantity,investment:quantity*cost,
    coverage:units>0?available/demand:null, reorderPoint:demand*(lead+buffer)};
}
