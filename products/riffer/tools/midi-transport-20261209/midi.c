#include <jack/jack.h>
#include <jack/midiport.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdatomic.h>
#include <stdint.h>
static jack_port_t *in,*out;
static _Atomic int go=0,done=0;
static uint64_t frames=0,total;
static unsigned rate;
static int trigger;
struct record {uint64_t frame;unsigned size;unsigned char b[16];};
static struct record records[32768];
static unsigned used=0,dropped=0;
static int cb(jack_nframes_t n,void *arg){
    void *o=jack_port_get_buffer(out,n),*i=jack_port_get_buffer(in,n);
    jack_midi_clear_buffer(o);
    if(!go||done)return 0;
    if(trigger){
        uint64_t t[2]={rate,3*rate};unsigned char bytes[2][3]={{0x90,60,100},{0x80,60,0}};
        for(int k=0;k<2;k++)if(frames<=t[k] && t[k]<frames+n)jack_midi_event_write(o,t[k]-frames,bytes[k],3);
    }
    for(unsigned k=0;k<jack_midi_get_event_count(i);k++){
        jack_midi_event_t e;if(jack_midi_event_get(&e,i,k))continue;
        if(used>=32768||e.size>16){dropped++;continue;}
        struct record *r=&records[used++];r->frame=frames+e.time;r->size=e.size;
        for(unsigned j=0;j<e.size;j++)r->b[j]=e.buffer[j];
    }
    frames+=n;if(frames>=total)done=1;return 0;
}
int main(int argc,char**argv){
    if(argc!=4)return 2;trigger=atoi(argv[3]);jack_status_t s;
    jack_client_t *c=jack_client_open("RE_midi",JackNoStartServer,&s);if(!c)return 3;
    rate=jack_get_sample_rate(c);total=rate*12;
    in=jack_port_register(c,"receive",JACK_DEFAULT_MIDI_TYPE,JackPortIsInput,0);
    out=jack_port_register(c,"send",JACK_DEFAULT_MIDI_TYPE,JackPortIsOutput,0);
    if(!in||!out)return 4;jack_set_process_callback(c,cb,0);if(jack_activate(c))return 5;
    printf("READY %u\n",rate);fflush(stdout);
    for(int k=0;k<600&&!go;k++){if(!access(argv[1],F_OK))go=1;else usleep(100000);}
    for(int k=0;k<250&&!done;k++)usleep(100000);
    jack_deactivate(c);jack_client_close(c);
    FILE *f=fopen(argv[2],"w");if(!f)return 6;
    fprintf(f,"frame,status,data1,data2\n");for(unsigned k=0;k<used;k++){struct record*r=&records[k];if(r->size==3)fprintf(f,"%lu,%02x,%02x,%02x\n",(unsigned long)r->frame,r->b[0],r->b[1],r->b[2]);}
    fclose(f);printf("FRAMES %lu EVENTS %u DROPPED %u\n",(unsigned long)frames,used,dropped);
    return done&&dropped==0?0:7;
}
