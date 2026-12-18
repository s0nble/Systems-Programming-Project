// V3 - Nested for loops, loop-scoped declarations, unary minus, block scopes
int checksum = 0;
for (int row = 1; row <= 9; row++) {
    for (int col = 1; col <= row; col += 1) {
        int cell = row * col;
        if (cell % 2 == 0)
            checksum = checksum + cell % 7;
        else
            checksum = checksum - -1;
    }
}
float average = checksum / 45.0;
average = average * 2;
