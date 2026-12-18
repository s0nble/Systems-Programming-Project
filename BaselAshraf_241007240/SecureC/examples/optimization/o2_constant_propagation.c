// O2 - Constant propagation (with folding and dead-temporary removal)
int rate = 4;
int hours = (2 + 6) * rate;      // 2 + 6 is folded, then the 8 is propagated
float pay = hours * (10 + 2.5);  // folded constant flows into the float multiply
int total = (3 * 4) + (5 * 6);   // two folded temporaries propagated, then folded
