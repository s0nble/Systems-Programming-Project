// O1 - Constant folding (and propagation of the folded temporaries)
int x = 3 + 4 * 2;
float area = 3.14 * 2 * 2;
int seconds = 60 * 60 * 24;
int risky = 2147483647 + 1;      // NOT folded: overflow is undefined behaviour
int broken = 10 / (5 - 5);       // NOT folded: division by zero
