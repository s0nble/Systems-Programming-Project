// DEMO (fixed) - same program after applying SecureC's suggested fixes
int employees = 8;
int budget = 50000;
int bonus = 50;
float avgSalary;
int k;

avgSalary = budget / employees;
for (k = 0; k < 100; k++) {
    budget = budget - bonus;
}
