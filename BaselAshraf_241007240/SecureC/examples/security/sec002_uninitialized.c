// SEC002 - Uninitialized variable: definite and path-dependent cases
int x;
int result = x + 5;          // definite: x is never assigned
int flag = 3, y;
for (int k = 0; k < 3; k++)
    flag = flag + k;         // after the loop flag's value is not tracked
if (flag > 5)
    y = 1;
result = result + y * 2;     // potential: y is assigned on one branch only
