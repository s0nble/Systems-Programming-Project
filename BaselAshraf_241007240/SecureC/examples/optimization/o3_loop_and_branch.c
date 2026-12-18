// O3 - TAC for for-loops and if/else with labels and jumps, then optimisation
int total = 0;
for (int i = 0; i < 4 * 2; i++) {
    if (i % 2 == 0)
        total = total + i;
    else
        total = total - (2 + 3);
}
