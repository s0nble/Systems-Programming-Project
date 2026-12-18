// DEMO - compiles successfully but contains several static analysis findings
int employees = 0;
int budget = 50000;
int bonus;
float avgSalary;
int k;

avgSalary = budget / employees;         // SA001 employees is 0
for (k = 0; k < 100; k--) {             // SA003 wrong direction
    budget = budget - bonus;            // SA002 bonus never set
}
