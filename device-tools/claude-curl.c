/* T09. One binary, two executable names. Never print a response body or an address. */
#include <stdio.h>
#include <string.h>
#include <curl/curl.h>
struct trace {char buf[7]; size_t n; char loc[3];};
static size_t drop_body(char *ptr,size_t size,size_t nmemb,void *ctx) {
    struct trace *p=ctx;
    size_t len=size*nmemb;
    for(size_t i=0;i<len;i++){
        const unsigned char ch=ptr[i];
        if(ch=='\n'||ch=='\r'){
            if(p->n==6 && !memcmp(p->buf,"loc=",4) &&
                p->buf[4]>='A' && p->buf[4]<='Z' && p->buf[5]>='A' && p->buf[5]<='Z'){
                p->loc[0]=p->buf[4];p->loc[1]=p->buf[5];
            }
            p->n=0;
        }else if(p->n<sizeof(p->buf))p->buf[p->n++]=ch;
    }
    return len;
}
int main(int n,char **a){
    const char *dest[]={"https://claude.ai/cdn-cgi/trace","https://www.cloudflare.com/cdn-cgi/trace",
      "https://github.com","https://www.baidu.com","https://1.1.1.1/cdn-cgi/trace","https://www.iana.org",NULL};
    int i=0;
    if(n!=2)return 2;
    while(dest[i]&&strcmp(dest[i],a[1]))i++;
    if(!dest[i])return 2;
    if(curl_global_init(CURL_GLOBAL_ALL)!=0)return 2;
    CURL *c=curl_easy_init();
    if(!c)return 2;
    struct trace t={{0},0,{0}};
    curl_easy_setopt(c,CURLOPT_URL,a[1]);
    curl_easy_setopt(c,CURLOPT_TIMEOUT,15L);
    curl_easy_setopt(c,CURLOPT_PROXY,"");
    curl_easy_setopt(c,CURLOPT_WRITEFUNCTION,drop_body);
    curl_easy_setopt(c,CURLOPT_WRITEDATA,&t);
    CURLcode r=curl_easy_perform(c);
    long s=0;
    curl_easy_getinfo(c,CURLINFO_RESPONSE_CODE,&s);
    printf("curl=%d http=%ld loc=%s\n",(int)r,s,t.loc[0]?t.loc:"--");
    curl_easy_cleanup(c);
    curl_global_cleanup();
    return (int)r;
}
