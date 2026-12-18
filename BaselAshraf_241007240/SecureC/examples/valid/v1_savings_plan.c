// V1 - Savings plan: declarations, initialization, arithmetic, for loop
int months = 12;
float balance = 1500.0, rate = 0.015;
float deposit = 250.0;
int m;

for (m = 1; m <= months; m++) {
    balance = balance + balance * rate + deposit;
}
