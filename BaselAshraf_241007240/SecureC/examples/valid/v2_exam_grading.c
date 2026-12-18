/* V2 - Exam grading: if / else-if / else chain, nested blocks,
   compound assignment, modulo and parentheses */
int score = 78, bonus = 0, grade = 0;
int attempts = 3;

if (score >= 90) {
    grade = 4;
} else if (score >= 75) {
    grade = 3;
    if (attempts % 2 == 1)
        bonus += 2;
} else
    grade = 2;

score = (score + bonus) * 100 / 100;
