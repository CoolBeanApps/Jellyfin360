/* Exercise the console's actual mbedTLS configuration using host socket adapters. */
#include "mbedtls/ssl.h"
#include "mbedtls/entropy.h"
#include "mbedtls/ctr_drbg.h"
#include "mbedtls/x509_crt.h"
#include "mbedtls/error.h"
#include <sys/socket.h>
#include <sys/random.h>
#include <netdb.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

int mbedtls_hardware_poll(void* p,unsigned char* b,size_t n,size_t* written){
    ssize_t got; (void)p;got=getrandom(b,n,0);*written=got>0?(size_t)got:0;
    return got==(ssize_t)n?0:MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;
}
struct tm* mbedtls_platform_gmtime_r(const mbedtls_time_t* value,struct tm* out){return gmtime_r(value,out);}
static int send_bytes(void* p,const unsigned char* b,size_t n){return send(*(int*)p,b,n,0);}
static int recv_bytes(void* p,unsigned char* b,size_t n){return recv(*(int*)p,b,n,0);}
int main(int argc,char** argv){
    mbedtls_ssl_context ssl;mbedtls_ssl_config conf;mbedtls_entropy_context entropy;
    mbedtls_ctr_drbg_context rng;mbedtls_x509_crt roots;struct addrinfo hints,*addresses=NULL;
    char error[256];int fd=-1,result=-1;
    if(argc!=4)return 2;
    mbedtls_ssl_init(&ssl);mbedtls_ssl_config_init(&conf);mbedtls_entropy_init(&entropy);
    mbedtls_ctr_drbg_init(&rng);mbedtls_x509_crt_init(&roots);
#define CHECK(call) do{result=(call);if(result<0)goto done;}while(0)
    CHECK(mbedtls_x509_crt_parse_file(&roots,argv[1]));
    CHECK(mbedtls_ctr_drbg_seed(&rng,mbedtls_entropy_func,&entropy,NULL,0));
    CHECK(mbedtls_ssl_config_defaults(&conf,MBEDTLS_SSL_IS_CLIENT,MBEDTLS_SSL_TRANSPORT_STREAM,MBEDTLS_SSL_PRESET_DEFAULT));
    mbedtls_ssl_conf_min_version(&conf,3,3);mbedtls_ssl_conf_max_version(&conf,3,3);
    mbedtls_ssl_conf_authmode(&conf,MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_chain(&conf,&roots,NULL);mbedtls_ssl_conf_rng(&conf,mbedtls_ctr_drbg_random,&rng);
    CHECK(mbedtls_ssl_setup(&ssl,&conf));CHECK(mbedtls_ssl_set_hostname(&ssl,argv[3]));
    memset(&hints,0,sizeof(hints));hints.ai_socktype=SOCK_STREAM;
    if(getaddrinfo("127.0.0.1",argv[2],&hints,&addresses)!=0){result=-1;goto done;}
    fd=socket(addresses->ai_family,addresses->ai_socktype,addresses->ai_protocol);
    if(connect(fd,addresses->ai_addr,addresses->ai_addrlen)){result=-1;goto done;}
    mbedtls_ssl_set_bio(&ssl,&fd,send_bytes,recv_bytes,NULL);
    CHECK(mbedtls_ssl_handshake(&ssl));
    if(mbedtls_ssl_get_verify_result(&ssl)){result=-1;goto done;}
    printf("Verified %s %s\n",mbedtls_ssl_get_version(&ssl),mbedtls_ssl_get_ciphersuite(&ssl));
done:
    if(result){mbedtls_strerror(result,error,sizeof(error));fprintf(stderr,"TLS error -0x%04x: %s\n",-result,error);}
    if(fd>=0)close(fd);if(addresses)freeaddrinfo(addresses);
    mbedtls_ssl_free(&ssl);mbedtls_ssl_config_free(&conf);mbedtls_x509_crt_free(&roots);
    mbedtls_ctr_drbg_free(&rng);mbedtls_entropy_free(&entropy);
    return result?1:0;
}
