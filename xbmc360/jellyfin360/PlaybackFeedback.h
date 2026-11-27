// Jellyfin360 additions. GPL-2.0-or-later.
#pragma once
#include <string>
namespace JF360 {
inline std::string SelectorColor(const std::string& saved) {
 return saved.size()==8&&saved.find_first_not_of("0123456789abcdefABCDEF")==std::string::npos?saved:"ffffffff";
}
// Unsigned elapsed time also works when the 32-bit console clock wraps.
class SeekFeedback {
 unsigned int m_started;int m_direction;bool m_shown;
public:
 SeekFeedback():m_started(0),m_direction(0),m_shown(false){}
 void Show(int direction,unsigned int now){m_started=now;m_direction=direction<0?-1:1;m_shown=true;}
 void Clear(){m_shown=false;}
 bool Visible(unsigned int now)const{return m_shown&&(unsigned int)(now-m_started)<500;}
 bool RenderNeeded(unsigned int now)const{return m_shown&&(unsigned int)(now-m_started)<650;}
 int Direction()const{return m_direction;}
};
}
