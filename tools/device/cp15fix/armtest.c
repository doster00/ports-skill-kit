#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/auxv.h>
#include <sys/personality.h>
static void run(const char *n, int k){
  pid_t p=fork();
  if(!p){ int v=0, x=1; (void)x;
    if(k==0) __asm__ volatile("mcr p15,0,%0,c7,c10,5"::"r"(v):"memory");
    if(k==1) __asm__ volatile("dmb ish":::"memory");
    if(k==2) __asm__ volatile(".arch armv6\n swp %0,%1,[%2]":"=&r"(v):"r"(x),"r"(&v):"memory");
    if(k==3) __asm__ volatile("setend be\n setend le");
    _exit(0);}
  int st; waitpid(p,&st,0);
  printf("%-14s %s\n", n, WIFSIGNALED(st)? (WTERMSIG(st)==4?"SIGILL":"other signal"):"ok");
}
int main(int c,char**v){
  if(c>1) personality(PER_LINUX32);
  printf("AT_PLATFORM=%s HWCAP=%lx\n",(char*)getauxval(AT_PLATFORM),getauxval(AT_HWCAP));
  run("cp15 barrier",0); run("dmb",1); run("swp",2); run("setend",3); return 0;}
