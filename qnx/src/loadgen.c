/* loadgen.c - burn CPU on every core at LOW real-time priority, to show that the safety path
 * (sensord/monitord at prio 50/55) keeps its latency while a noisy neighbour hogs the machine.
 *
 *   loadgen [threads=4] [seconds=30] [prio=10]
 *
 * Demo idea: start it from the dashboard's "Stress the system" button and watch latency_us_p99
 * and jitter stay flat. Then run it with prio=60 to show what happens when priorities are wrong.
 */
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <sched.h>
#include <time.h>
#include <unistd.h>

static volatile int stop;

static void *burn(void *arg) {
    (void)arg;
    volatile unsigned long x = 1;
    while (!stop) x = x * 2862933555777941757UL + 3037000493UL;
    return NULL;
}

int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 4;
    int secs = argc > 2 ? atoi(argv[2]) : 30;
    int prio = argc > 3 ? atoi(argv[3]) : 10;
    if (n < 1) n = 1;
    if (n > 64) n = 64;

    pthread_attr_t at; pthread_attr_init(&at);
    pthread_attr_setinheritsched(&at, PTHREAD_EXPLICIT_SCHED);
    pthread_attr_setschedpolicy(&at, SCHED_RR);
    struct sched_param sp = { .sched_priority = prio };
    pthread_attr_setschedparam(&at, &sp);

    pthread_t t[64];
    int started = 0;
    for (int i = 0; i < n; i++)
        if (pthread_create(&t[started], &at, burn, NULL) == 0) started++;
    fprintf(stderr, "loadgen: %d threads at prio %d for %d s\n", started, prio, secs);

    sleep(secs);
    stop = 1;
    for (int i = 0; i < started; i++) pthread_join(t[i], NULL);
    return 0;
}
