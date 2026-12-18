// SEC001 - Division by zero: literal and via constant tracking.
// Compiles cleanly, but is unsafe.
int x = 10 / 0;
int denominator = 0;
int result = 100 / denominator;
int safe = 100 / (denominator + 4);
