// balls on a sloped tray in front of a one-ball gate. mm, s. usage: dem seed beats W L0 nfeed p out
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#define MAXN 400
double R=10, KN=4e5, DT=1.0/8000, G=380, C=6, BEAT=50/30.0;
double W=110, HW=35, YF=-14, CH=13.8, RR=3.5, YP=-2.5;
int n=0, id[MAXN], nid=0; double x[MAXN],y[MAXN],u[MAXN],v[MAXN],ax[MAXN],ay[MAXN];
static double ss(double t){t=t<0?0:t>1?1:t;return t*t*(3-2*t);}
// pin radius at ball height over the beat: frame-based
double pinr(double fr){ // up during 0..5, down 15..21
  double up=ss(fr/5.0)-ss((fr-PINDN)/6.0); return 3.5*(1-up);}
static void seg(double px,double py,double ax_,double ay_,double bx,double by,double r,double*fx,double*fy,double vx,double vy){
  double dx=bx-ax_,dy=by-ay_,t=((px-ax_)*dx+(py-ay_)*dy)/(dx*dx+dy*dy); t=t<0?0:t>1?1:t; double qx=px-ax_-t*dx,qy=py-ay_-t*dy,d=sqrt(qx*qx+qy*qy),o=R+r-d; if(o>0&&d>1e-9){double nx=qx/d,ny=qy/d,vn=vx*nx+vy*ny,f=KN*o-500*vn; if(f>0){*fx+=f*nx;*fy+=f*ny;}}}
int b_last=0;double TX[2000],TY[2000];int HT=0;double KT=0;int lead=-1;double env=0;void step(double fr,double amp){ double pr=pinr(fr); int L=-1;for(int i=0;i<n;i++)if(id[i]==lead)L=i; if(L<0||y[L]>YP+1){double best=1e9;L=-1;for(int i=0;i<n;i++){if(y[i]>YP-8)continue;double d=hypot(x[i],y[i]+17);if(d<best){best=d;L=i;}}lead=id[L];}
  double want=ss((hypot(x[L],y[L]-(YP-13.5))-1.0)/3.0);env+=(want-env)*DT*12;if(amp<=0)env=0;
  for(int i=0;i<n;i++){double cx=C,g=G; if(y[i]>YF-4){cx=3;if(y[i]>YP)g=GX;else if(pr<2&&id[i]==lead)g=1500;} ax[i]=-cx*u[i];ay[i]=g-cx*v[i];
    if(amp>0&&env>0&&y[i]<YP-10&&y[i]>-75&&fabs(x[i])<50){double qx=-x[i],qy=YP-13.5-y[i],q=hypot(qx,qy)+3; if(id[i]==lead){ax[i]+=amp*env*qx/q;ay[i]+=amp*env*qy/q;} else {double w=exp(-(x[i]*x[i]+(y[i]+20)*(y[i]+20))/900);ay[i]-=amp*BK*env*w;ax[i]+=amp*BK*env*w*(x[i]>0?1:-1);}}
    if(HT&&KT>0&&TY[id[i]]<1e8&&(id[i]!=lead||b_last)){double q=KT*(TX[id[i]]-x[i]),w=KT*(TY[id[i]]-y[i]),m=hypot(q,w);if(m>AM){q*=AM/m;w*=AM/m;}ax[i]+=q;ay[i]+=w;} double fx=0,fy=0,X=x[i],Y=y[i];
    for(int s=-1;s<=1;s+=2){ // ring half: rounded segments; then plate
      double RI=RI_; double e0=s*(CH+RI),e1=s*(HW-RR);
      seg(X,Y,e0,YF+RI,e0,YF+RI,RI,&fx,&fy,u[i],v[i]);seg(X,Y,e0,YF+RR,e1,YF+RR,RR,&fx,&fy,u[i],v[i]); seg(X,Y,e1,YF+RR,e1,0,RR,&fx,&fy,u[i],v[i]); seg(X,Y,e0,YF+RI,e0,30,RI,&fx,&fy,u[i],v[i]);
      if(s*X>HW&&Y>-R){double f=KN*(Y+R)+500*v[i]; if(f>0)fy-=f;}
      double o=s*X+R-W; if(o>0){double f=KN*o+500*s*u[i]; if(f>0)fx-=s*f;}
    }
    if(Y>YF-3&&fabs(X)<CH) fx-=(1500*X+40*u[i])*fmin(1,(Y-YF+3)/6);
    if(pr>0.02&&Y<YP+12){double dx=X,dy=Y-YP,d=sqrt(dx*dx+dy*dy),o=R+pr-d; if(o>0){double vn=(u[i]*dx+v[i]*dy)/d,f=KN*o-500*vn; if(f>1e5)f=1e5; if(f>0){fx+=f*dx/d;fy+=f*dy/d;}}}
    ax[i]+=fx;ay[i]+=fy; }
  static int cnt=0,np=0,pi_[9000],pj_[9000],ln=0;if(cnt--<=0||ln!=n){cnt=24;ln=n;np=0;for(int i=0;i<n;i++)for(int j=i+1;j<n;j++){double a=x[i]-x[j],b=y[i]-y[j];if(a*a+b*b<24*24){pi_[np]=i;pj_[np++]=j;}}}
  for(int q=0;q<np;q++){int i=pi_[q],j=pj_[q];double dx=x[i]-x[j];if(dx>20||dx<-20)continue;double dy=y[i]-y[j];if(dy>20||dy<-20)continue;double d2=dx*dx+dy*dy;if(d2>=4*R*R)continue;double d=sqrt(d2),nx=dx/d,ny=dy/d,du=u[i]-u[j],dv=v[i]-v[j],vn=du*nx+dv*ny,f=KN*(2*R-d)-300*vn; if(f<0)f=0;
    double vt=-du*ny+dv*nx,ft=-MU*vt; // tangential drag: rolling balls rub on each other
    double fx=f*nx-ft*ny,fy=f*ny+ft*nx;ax[i]+=fx;ay[i]+=fy;ax[j]-=fx;ay[j]-=fy;}
  for(int i=0;i<n;i++){u[i]+=ax[i]*DT;v[i]+=ay[i]*DT;x[i]+=u[i]*DT;y[i]+=v[i]*DT;}
}

// dem settle seed W n0 warm YB out.f64          -> writes n,(x,y)
// dem loop in.f64 targets.f64|- W YB beats feedx... out.bin -> floats: per frame n,(id,x,y)
int main(int c,char**a){ int sub=(int)round(1/(30*DT)); setvbuf(stdout,0,_IOLBF,0);
 if(a[1][0]=='s'){ srand(atoi(a[2])); W=atof(a[3]); int n0=atoi(a[4]),warm=atoi(a[5]); double YB=atof(a[6]);
  int per=9; for(int i=0;i<n0;i++){int r=i/per;x[n]=fmin(W-10.5,fmax(-W+10.5,-W+11+((i%per)+.5*(r%2))*(2*W-22)/(per-1)+((rand()%1000)-500)*.007));y[n]=-40-r*27-(rand()%1000)*.006;u[n]=v[n]=0;id[n]=nid++;n++;}
  for(int b=0;b<=warm;b++){ int ex=0; for(int f=0;f<50;f++){ for(int s=0;s<sub;s++)step(f+(double)s/sub,AMP); for(int i=0;i<n;i++)if(y[i]>60){ex++;n--;for(int k=i;k<n;k++){x[k]=x[k+1];y[k]=y[k+1];u[k]=u[k+1];v[k]=v[k+1];id[k]=id[k+1];}i--;} }
   for(int e=0;e<ex;e++){x[n]=-W+12+(rand()%1000)*.001*(2*W-24);y[n]=-YB-e*25;u[n]=0;v[n]=60;id[n]=nid++;n++;} printf("%d",ex); }
  for(int f=0;f<300;f++)for(int s=0;s<sub;s++)step(49,0); double m=0;for(int i=0;i<n;i++)m=fmax(m,hypot(u[i],v[i])); printf(" n=%d vmax %.3f\n",n,m);
  FILE*o=fopen(a[7],"wb");double q=n;fwrite(&q,8,1,o);for(int i=0;i<n;i++){fwrite(x+i,8,1,o);fwrite(y+i,8,1,o);}fclose(o); return 0; }
 FILE*g=fopen(a[2],"rb");double q;if(fread(&q,8,1,g)!=1)return 1;n=(int)q;for(int i=0;i<n;i++){if(fread(x+i,8,1,g)+fread(y+i,8,1,g)!=2)return 1;id[i]=nid++;}fclose(g);
 W=atof(a[4]);double YB=atof(a[5]);int B=atoi(a[6]); if(a[3][0]!='-'){HT=1;g=fopen(a[3],"rb");for(int i=0;i<n+B;i++)if(fread(TX+i,8,1,g)+fread(TY+i,8,1,g)!=2)return 1;fclose(g);}
 FILE*o=fopen(a[7+B],"wb");
 for(int b=0;b<B;b++){int ex=0; x[n]=atof(a[7+b]);y[n]=-YB;u[n]=0;v[n]=60;id[n]=nid++;n++;
  for(int f=0;f<50;f++){ float h=n;fwrite(&h,4,1,o);for(int i=0;i<n;i++){float r[3]={id[i],x[i],y[i]};fwrite(r,4,3,o);}
   for(int s=0;s<sub;s++){double t=(b+(f+(double)s/sub)/50)/B;b_last=b==B-1&&f>25;KT=KTM*pow(ss(t),2);step(f+(double)s/sub,AMP);}
   for(int i=0;i<n;i++)if(y[i]>60){ex++;n--;for(int k=i;k<n;k++){x[k]=x[k+1];y[k]=y[k+1];u[k]=u[k+1];v[k]=v[k+1];id[k]=id[k+1];}i--;} } printf("%d",ex);}
 float h=n;fwrite(&h,4,1,o);for(int i=0;i<n;i++){float r[3]={id[i],x[i],y[i]};fwrite(r,4,3,o);}fclose(o);double m=0;for(int i=0;i<n;i++)m=fmax(m,hypot(u[i],v[i]));printf(" vmax %.2f\n",m);return 0;}
