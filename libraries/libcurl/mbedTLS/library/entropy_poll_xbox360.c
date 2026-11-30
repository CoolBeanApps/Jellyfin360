/* Xbox 360 TLS entropy and reentrant UTC conversion. */
#if defined(MBEDTLS_CONFIG_FILE)
#include MBEDTLS_CONFIG_FILE
#else
#include "mbedtls/config.h"
#endif
#include <xtl.h>
#include <winsockx.h>
#include <time.h>
#include "mbedtls/entropy.h"
#include "mbedtls/platform_time.h"
#if defined(MBEDTLS_ENTROPY_HARDWARE_ALT)
int mbedtls_hardware_poll(void *data, unsigned char *output, size_t len, size_t *olen)
{
    (void)data;
    *olen = 0;
    if (len > 0xffffffffUL || XNetRandom(output, (UINT)len) != 0)
        return MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;
    *olen = len;
    return 0;
}
#endif
#if defined(MBEDTLS_HAVE_TIME_DATE) && defined(MBEDTLS_PLATFORM_GMTIME_R_ALT)
struct tm *mbedtls_platform_gmtime_r(const mbedtls_time_t *tt, struct tm *result)
{
    __time64_t utc = (__time64_t)*tt;
    return _gmtime64_s(result, &utc) == 0 ? result : NULL;
}
#endif
