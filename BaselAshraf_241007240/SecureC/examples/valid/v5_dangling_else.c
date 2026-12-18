// V5 - Dangling else: the else belongs to the nearest if
int speed = 70, limit = 60, fine = 0;
if (speed > limit)
    if (speed - limit > 20)
        fine = 300;
    else
        fine = 100;
speed = speed - fine / 10;
