// CLEAN - false-positive prevention: SecureC must report nothing here
int limit = 10, total = 0, z = 0;
int w;
if (limit > 5)                   // condition is known true at analysis time,
    w = 1;                       // so w is definitely initialised
else
    total = total / z;           // dead branch: never runs, not reported
total = total + w;
for (int i = 10; i > 0; i--)     // counts DOWN toward the bound: terminates
    total = total + i;
for (int j = 0; j < 0; j--)      // condition false at entry: body never runs
    total = total + 1;
