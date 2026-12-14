/* Runs spec/vectors.json (via the generated header) against the C engine. No framework needed. */
#include <stdio.h>
#include <string.h>
#include "dw_engine.h"
#include "vectors_gen.h"

int main(void) {
    int fails = 0, total = 0;
    for (int i = 0; i < N_VEC_CLASSIFY; i++) {
        const vec_classify_t *t = &VEC_CLASSIFY[i];
        dw_sample_t s; memcpy(s.v, t->v, sizeof s.v);
        int raw[W_COUNT]; dw_classify(&s, raw);
        total++;
        if (memcmp(raw, t->expect, sizeof raw) != 0) {
            fails++; printf("FAIL classify: %s\n  got:", t->name);
            for (int c = 1; c < W_COUNT; c++) if (raw[c]) printf(" %s=%d", DW_CODE_NAMES[c], raw[c]);
            printf("\n");
        }
    }
    for (int i = 0; i < N_VEC_SEQ; i++) {
        const vec_seq_t *t = &VEC_SEQ[i];
        dw_engine_t e; dw_engine_init(&e);
        int changes = 0; dw_change_t out[W_COUNT];
        for (int k = 0; k < t->nsteps; k++) {
            dw_sample_t s; memcpy(s.v, t->step[k].v, sizeof s.v);
            for (int r = 0; r < t->step[k].repeat; r++) changes += dw_engine_step(&e, &s, out);
        }
        total++;
        if (changes != t->expect_changes || memcmp(e.latched, t->expect_latched, sizeof e.latched) != 0) {
            fails++; printf("FAIL sequence: %s (changes %d, expected %d)\n", t->name, changes, t->expect_changes);
        }
    }
    printf("%d/%d vectors passed\n", total - fails, total);
    return fails ? 1 : 0;
}
