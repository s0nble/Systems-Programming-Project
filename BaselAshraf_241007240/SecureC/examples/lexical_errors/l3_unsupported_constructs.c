// L3 - Unsupported lexical constructs and an unterminated comment
#include <stdio.h>
int ok = 1;
if (ok > 0 && ok < 5) ok = 2;
ok = "ten";
/* this comment is never closed
ok = ok + 1;
