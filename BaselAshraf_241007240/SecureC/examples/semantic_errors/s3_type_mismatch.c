// S3 - float value stored in an int variable (SecureC forbids narrowing)
int seats = 40;
float ratio = 0.75;
int booked = seats * ratio;
seats = 3.5;
ratio = seats;      // allowed: int -> float widening
