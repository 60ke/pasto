// Pasto's ext-data-control clipboard bridge. Protocol copyright is in the XML.
#include <wayland-client.h>
#include "data-control.h"
#include <poll.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <sys/wait.h>
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <vector>
#include <cstring>
#include <cerrno>

constexpr size_t LIMIT=16*1024*1024;
const std::string MARKER="application/x-pasto-linux-origin";
struct Offer { ext_data_control_offer_v1* obj; std::vector<std::string> types; };
struct Transfer { int fd; std::string mime, data; bool failed=false; };
struct Source { ext_data_control_source_v1* obj; std::map<std::string,std::string> payloads; };
wl_display* display=nullptr; wl_seat* seat=nullptr;
ext_data_control_manager_v1* manager=nullptr;
ext_data_control_device_v1* device=nullptr;
Offer* selected=nullptr; Offer* primary=nullptr;
std::vector<Transfer> pending;
std::map<std::string,std::string> captured;
std::chrono::steady_clock::time_point deadline;
bool running=true;
std::string hex(const std::string& in) { static const char* h="0123456789abcdef"; std::string out;out.reserve(in.size()*2);for(unsigned char c:in){out+=h[c>>4];out+=h[c&15];}return out; }
void destroy(Offer*& o){if(o){ext_data_control_offer_v1_destroy(o->obj);delete o;o=nullptr;}}
void abort_capture(){for(auto& t:pending)close(t.fd);pending.clear();captured.clear();}
bool acceptable(const std::string& m){return m=="text/plain"||m=="text/plain;charset=utf-8"||m=="UTF8_STRING"||m=="text/html"||m=="text/uri-list"||m=="image/png"||m=="image/jpeg"||m=="application/rtf"||m=="text/rtf"||m=="x-special/gnome-copied-files";}
void mime(void* data,ext_data_control_offer_v1*,const char* m){static_cast<Offer*>(data)->types.emplace_back(m);}
ext_data_control_offer_v1_listener offer_listener={mime};
void offered(void*,ext_data_control_device_v1*,ext_data_control_offer_v1* obj){auto* o=new Offer{obj,{}};ext_data_control_offer_v1_add_listener(obj,&offer_listener,o);}
void selection(void*,ext_data_control_device_v1*,ext_data_control_offer_v1* obj){
 abort_capture();destroy(selected);
 if(!obj)return;
 selected=static_cast<Offer*>(ext_data_control_offer_v1_get_user_data(obj));
 for(auto& m:selected->types)if(m==MARKER||m=="x-kde-passwordManagerHint"||m=="application/x-keepassxc-secret"||m=="org.nspasteboard.ConcealedType")return;
 for(auto& m:selected->types){
  if(!acceptable(m)||pending.size()>=10)continue;
  int fds[2];if(pipe2(fds,O_CLOEXEC)<0)continue;
  fcntl(fds[0],F_SETFL,O_NONBLOCK);
  ext_data_control_offer_v1_receive(obj,m.c_str(),fds[1]);close(fds[1]);
  pending.push_back({fds[0],m,"",false});
 }
 deadline=std::chrono::steady_clock::now()+std::chrono::seconds(4);
}
void finished(void*,ext_data_control_device_v1*){running=false;}
void primary_selection(void*,ext_data_control_device_v1*,ext_data_control_offer_v1* obj){destroy(primary);if(obj)primary=static_cast<Offer*>(ext_data_control_offer_v1_get_user_data(obj));}
ext_data_control_device_v1_listener device_listener={offered,selection,finished,primary_selection};
void global(void*,wl_registry* r,uint32_t name,const char* interface,uint32_t){
 if(!strcmp(interface,"wl_seat")&&!seat)seat=(wl_seat*)wl_registry_bind(r,name,&wl_seat_interface,1);
 if(!strcmp(interface,"ext_data_control_manager_v1"))manager=(ext_data_control_manager_v1*)wl_registry_bind(r,name,&ext_data_control_manager_v1_interface,1);
}
void removed(void*,wl_registry*,uint32_t){}
wl_registry_listener registry_listener={global,removed};
void send_data(void* data,ext_data_control_source_v1*,const char* mime,int fd){
 auto* source=static_cast<Source*>(data);auto it=source->payloads.find(mime);
 if(it==source->payloads.end()){close(fd);return;}
 // Slow receivers must never block clipboard ownership or monitoring.
 pid_t pid=fork();if(pid==0){
  close(wl_display_get_fd(display));alarm(4);fcntl(fd,F_SETFL,O_NONBLOCK);
  const std::string& bytes=it->second;size_t at=0;
  while(at<bytes.size()){pollfd p{fd,POLLOUT,0};if(poll(&p,1,1000)<=0)break;auto n=write(fd,bytes.data()+at,bytes.size()-at);if(n>0)at+=n;else if(errno!=EAGAIN&&errno!=EINTR)break;}
  close(fd);_exit(0);
 }close(fd);
}
void cancelled(void* data,ext_data_control_source_v1* obj){ext_data_control_source_v1_destroy(obj);delete static_cast<Source*>(data);}
ext_data_control_source_v1_listener source_listener={send_data,cancelled};
void set_clipboard(const std::string& dir){
 std::ifstream manifest(dir+"/manifest");std::map<std::string,std::string> payloads;std::string line;size_t total=0;
 while(std::getline(manifest,line)){
  auto tab=line.find('\t');if(tab==std::string::npos)continue;
  std::string type=line.substr(0,tab),file=line.substr(tab+1);
  if(file.empty()||file.find_first_not_of("0123456789")!=std::string::npos||!acceptable(type))continue;
  std::ifstream in(dir+"/"+file,std::ios::binary);std::string bytes;char buf[8192];
  while(in.read(buf,sizeof buf)||in.gcount()){bytes.append(buf,in.gcount());if(bytes.size()>LIMIT)break;}
  if(bytes.size()>LIMIT)continue;
  total+=bytes.size();if(total>LIMIT*2)break;payloads[type]=std::move(bytes);
 }
 if(payloads.empty()){std::cout<<"ERROR\tNo supported clipboard formats\n"<<std::flush;return;}
 payloads[MARKER]="1";auto* source=new Source{ext_data_control_manager_v1_create_data_source(manager),std::move(payloads)};
 ext_data_control_source_v1_add_listener(source->obj,&source_listener,source);
 for(auto& p:source->payloads)ext_data_control_source_v1_offer(source->obj,p.first.c_str());
 ext_data_control_device_v1_set_selection(device,source->obj);wl_display_flush(display);
 std::cout<<"COPIED\n"<<std::flush;
}
int main(){
 signal(SIGPIPE,SIG_IGN);signal(SIGCHLD,SIG_IGN);
 display=wl_display_connect(nullptr);if(!display){std::cerr<<"Cannot connect to Wayland\n";return 2;}
 auto* registry=wl_display_get_registry(display);wl_registry_add_listener(registry,&registry_listener,nullptr);wl_display_roundtrip(display);
 if(!manager||!seat){std::cerr<<"ext-data-control-v1 is required (KDE Wayland)\n";return 3;}
 device=ext_data_control_manager_v1_get_data_device(manager,seat);ext_data_control_device_v1_add_listener(device,&device_listener,nullptr);
 std::cout<<"READY\n"<<std::flush;
 fcntl(STDIN_FILENO,F_SETFL,O_NONBLOCK);std::string input;
 while(running){
  while(wl_display_prepare_read(display)!=0)if(wl_display_dispatch_pending(display)<0)return 4;
  wl_display_flush(display);
  std::vector<pollfd> fds{{wl_display_get_fd(display),POLLIN,0},{STDIN_FILENO,POLLIN,0}};
  for(auto& t:pending)fds.push_back({t.fd,POLLIN,0});
  int rc=poll(fds.data(),fds.size(),100);
  if(rc<0&&errno!=EINTR){wl_display_cancel_read(display);break;}
  if(fds[0].revents&POLLIN){if(wl_display_read_events(display)<0)break;}else wl_display_cancel_read(display);
  if(fds[0].revents&(POLLERR|POLLHUP))break;
  // Drain existing reads before dispatch: a new selection invalidates their FDs.
  for(size_t i=0;i<pending.size();){
   auto& t=pending[i];bool done=false;char buf[65536];ssize_t n;
   while((n=read(t.fd,buf,sizeof buf))>0){if(t.data.size()+n>LIMIT){t.failed=true;done=true;break;}t.data.append(buf,n);}
   if(n==0||(n<0&&errno!=EAGAIN&&errno!=EINTR))done=true;
   if(std::chrono::steady_clock::now()>deadline){t.failed=true;done=true;}
   if(done){close(t.fd);if(!t.failed&&!t.data.empty())captured[t.mime]=std::move(t.data);pending.erase(pending.begin()+i);}else ++i;
  }
  if(pending.empty()&&!captured.empty()){
   std::cout<<"BEGIN\n";for(auto& p:captured)std::cout<<p.first<<'\t'<<hex(p.second)<<'\n';std::cout<<"END\n"<<std::flush;captured.clear();
  }
  if(wl_display_dispatch_pending(display)<0)break;
  if(fds[1].revents&POLLIN){char buf[4096];ssize_t n;while((n=read(0,buf,sizeof buf))>0)input.append(buf,n);size_t end;
   while((end=input.find('\n'))!=std::string::npos){auto cmd=input.substr(0,end);input.erase(0,end+1);if(cmd.rfind("SET\t",0)==0)set_clipboard(cmd.substr(4));}
   if(input.size()>4096)input.clear();
  }
  if(fds[1].revents&POLLHUP)break;
 }
 abort_capture();wl_display_disconnect(display);return 0;
}
