// S4 - Invalid modulo operands and a non-relational condition
float temp = 36.6;
int day = 9, slot = 0;
slot = temp % 4;
day %= 2.0;
if (day)
    slot = 1;
for (day = 0; day + 1; day++)
    slot = slot + 1;
