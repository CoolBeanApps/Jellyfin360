#include "Application.h"
#include "jellyfin360/UpdateNative.h"

CApplication g_application;

void __cdecl main()
{
 JF360::UpdateBootRecovery();
 g_application.Create();
 while(1)g_application.Run();
}
