#include <jack/jack.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdatomic.h>
#include <string.h>
static jack_port_t *out[2],*in[2];
static _Atomic int go=0,done=0;
static unsigned long phase=0,count=0,maxn;
static float *record;
static unsigned rate;
static int chirp;
static int process(jack_nframes_t n,void *arg){
    float *o[2],*r[2];
    for(int i=0;i<2;i++){o[i]=jack_port_get_buffer(out[i],n);r[i]=jack_port_get_buffer(in[i],n);}
    for(unsigned k=0;k<n;k++){
        double t=(double)(phase++% (rate*8))/rate;
        double cyc=chirp?220*t+32*t*t:440*t;
        float x=.15f*sinf(2*3.141592653589793*cyc);
        o[0][k]=o[1][k]=x;
        if(go && count<maxn){record[3*count]=x;record[3*count+1]=r[0][k];record[3*count+2]=r[1][k];count++;}
    }
    if(count==maxn) done=1;
    return 0;
}
int main(int argc,char **argv){
    if(argc!=4)return 2;
    chirp=atoi(argv[3]);
    jack_status_t s;
    jack_client_t *c=jack_client_open("RE_signal",JackNoStartServer,&s);
    if(!c){fprintf(stderr,"open failed %u\n",s);return 3;}
    rate=jack_get_sample_rate(c);maxn=rate*4;
    record=calloc(maxn*3,sizeof(float));if(!record)return 4;
    out[0]=jack_port_register(c,"send_L",JACK_DEFAULT_AUDIO_TYPE,JackPortIsOutput,0);
    out[1]=jack_port_register(c,"send_R",JACK_DEFAULT_AUDIO_TYPE,JackPortIsOutput,0);
    in[0]=jack_port_register(c,"return_L",JACK_DEFAULT_AUDIO_TYPE,JackPortIsInput,0);
    in[1]=jack_port_register(c,"return_R",JACK_DEFAULT_AUDIO_TYPE,JackPortIsInput,0);
    if(!out[0]||!out[1]||!in[0]||!in[1])return 5;
    jack_set_process_callback(c,process,0);if(jack_activate(c))return 6;
    printf("READY %u\n",rate);fflush(stdout);
    for(int i=0;i<600&&!go;i++){if(access(argv[1],F_OK)==0)go=1;else usleep(100000);}
    for(int i=0;i<200&&!done;i++)usleep(100000);
    jack_deactivate(c);jack_client_close(c);
    FILE *f=fopen(argv[2],"wb");if(!f)return 7;
    fwrite(record,sizeof(float),3*count,f);fclose(f);free(record);
    printf("FRAMES %lu\n",count);return count==maxn?0:8;
}
