// S2 - Duplicate declaration in the same scope (error) vs shadowing (warning)
int level = 1;
float level = 2.0;
int hp = 100, hp = 90;
{
    int level = 5;
    hp = hp - level;
}
