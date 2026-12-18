// DEMO - compiles successfully but contains several security findings
int employees = 0;
int budget = 50000;
int bonus;
float avgSalary;
int k;

avgSalary = budget / employees;         // SEC001 employees is 0
for (k = 0; k < 100; k--) {             // SEC003 wrong direction
    budget = budget - bonus;            // SEC002 bonus never set
}
