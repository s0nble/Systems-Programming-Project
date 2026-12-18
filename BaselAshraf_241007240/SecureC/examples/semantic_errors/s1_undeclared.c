// S1 - Undeclared variables (one is out of scope after its loop)
int total = 0;
for (int i = 0; i < 5; i++) {
    total = total + i * bonus;
}
total = total + i;
score = total;
