// V4 - Operator precedence and associativity
int a = 20, b = 6, c = 2;
int r1 = a - b - c;          // left-assoc: (20 - 6) - 2 = 12
int r2 = a / b / c;          // left-assoc: (20 / 6) / 2 = 1
int r3 = a + b * c;          // * before +: 20 + 12 = 32
int r4 = (a + b) * c;        // parentheses first: 52
int r5 = -a + b % c;         // unary minus, % before +: -20 + 0 = -20
int total = r1 + r2 + r3 + r4 + r5;
