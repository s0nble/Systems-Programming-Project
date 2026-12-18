// SEC003 - Potentially non-terminating loops
int i, n = 10, steps = 0;
for (i = 0; i < 10; i--) {       // counter moves away from the bound
    steps = steps + 1;
}
for (i = 0; n > 0; i++)          // n never changes inside the loop
    steps = steps + 1;
