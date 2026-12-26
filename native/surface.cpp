// The binary has no WASI imports, allocation or filesystem access. JS owns
// the arrays and checks their lengths before calling the kernels.
using u32=unsigned;
using u16=unsigned short;
using u8=unsigned char;
struct V {
    double x,y,z;
    V operator+(V b) const {return {x+b.x,y+b.y,z+b.z};}
    V operator-(V b) const {return {x-b.x,y-b.y,z-b.z};}
    V operator*(double w) const {return {x*w,y*w,z*w};}
    double dot(V b) const {return x*b.x+y*b.y+z*b.z;}
    V cross(V b) const {return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x};}
    double square() const {return dot(*this);}
    V normalized() const {
        double d=square();
        return d ? *this*(1/__builtin_sqrt(d)) : *this;
    }
    void store(float* a) const {a[0]=x;a[1]=y;a[2]=z;}
    void add(float* a) const {a[0]+=x;a[1]+=y;a[2]+=z;}
};
inline V v(const float* a){return {a[0],a[1],a[2]};}
inline V point(const float* a,u32 id){return v(a+id*3);}
extern "C" {
void normals(u32 n,u32 faces,const float* p,const u16* tri,float* out){
    for(u32 i=0;i<3*n;i++)out[i]=0;
    for(u32 k=0;k<3*faces;k+=3){
        u32 i=tri[k],j=tri[k+1],h=tri[k+2];
        V center=point(p,j);
        V normal=(point(p,h)-center).cross(point(p,i)-center);
        normal.add(out+3*i);normal.add(out+3*j);normal.add(out+3*h);
    }
    for(u32 i=0;i<3*n;i+=3)v(out+i).normalized().store(out+i);
}

void subdivide(u32 n,u32 ne,const float* input,float* out,const u32* index,const u16* ids,
    const u16* edges,const u16* opposite,const float* rule,const float* fraction){
    for(u32 i=0;i<n;i++){
        u32 lo=index[i],hi=index[i+1];
        double r=rule[i];
        V sum{};
        for(u32 k=lo;k<hi;k++)sum=sum+point(input,ids[k]);
        (point(input,i)*(1-r*(hi-lo))+sum*r).store(out+3*i);
    }
    for(u32 i=0;i<ne;i++){
        u32 j=i*2;
        double f=fraction[i];
        V a=point(input,edges[j])+point(input,edges[j+1]);
        V b=point(input,opposite[j])+point(input,opposite[j+1]);
        (a*(.5-f)+b*f).store(out+3*(n+i));
    }
}

void pack(u32 n,const float* skin,const float* norm,const u8* id,const float* comb,
    const double* frames,float* direction,float* atlas){
    for(u32 i=0;i<n;i++){
        const double* e=frames+16*id[i];
        V t=point(comb,i);
        V a={e[0]*t.x+e[4]*t.y+e[8]*t.z,
             e[1]*t.x+e[5]*t.y+e[9]*t.z,
             e[2]*t.x+e[6]*t.y+e[10]*t.z};
        V d=a.normalized();
        d.store(direction+3*i);
        point(skin,i).store(atlas+12*i);
        point(norm,i).store(atlas+12*i+4);
        d.store(atlas+12*i+8);
    }
}

void relax(u32 nf,u32 ne,const u16* tri,const u16* edges,const float* area,
   const float* lengths,const float* mass,const float* norm,float* skin,const double* c){
    const double min=c[0],max=c[1],gain=c[2],required=c[3],recovery=c[4];
    for(u32 pass=0;pass<c[5]||pass<c[6];pass++){
        if(pass<c[5])for(u32 k=0;k<ne;k++){
            u32 a=edges[2*k],b=edges[2*k+1];
            double rest=lengths[k],denom=(double)mass[a]+mass[b];
            V delta=point(skin,a)-point(skin,b);
            double q=delta.square();
            if((q>=rest*rest*min*min&&q<=rest*rest*max*max)||!q||!denom)continue;
            double target=rest*(q>rest*rest?max:min);
            double f=gain*(target/__builtin_sqrt(q)-1)/denom;
            (delta*(f*mass[a])).add(skin+3*a);
            (delta*(-f*mass[b])).add(skin+3*b);
        }
        if(pass<c[6])for(u32 k=0;k<nf;k++){
            u32 i=tri[3*k],j=tri[3*k+1],h=tri[3*k+2];
            V d=point(norm,i)+point(norm,j)+point(norm,h);
            V a=point(skin,j)-point(skin,i),b=point(skin,h)-point(skin,i);
            double signal=a.cross(b).dot(d);
            if(signal>3*required*area[k]||!d.square())continue;
            double size=__builtin_sqrt(d.square()),delta=required*area[k]-signal/size;
            if(delta<=0)continue;
            V n=d*(1/size);
            V g1=b.cross(n),g2=n.cross(a),g0=(g1+g2)*(-1);
            double denom=g0.square()*mass[i]+g1.square()*mass[j]+g2.square()*mass[h];
            if(!denom)continue;
            double f=recovery*delta/denom;
            (g0*(f*mass[i])).add(skin+3*i);
            (g1*(f*mass[j])).add(skin+3*j);
            (g2*(f*mass[h])).add(skin+3*h);
        }
    }
}
}

inline V rotate(const float* rotation,u32 i,V d){
    const float* q=rotation+4*i;
    V a=v(q);
    V t=a.cross(d)*2;
    return d+t*q[3]+a.cross(t);
}

// Project compressed edges toward the rest-space direction carried by
// both adjacent local frames. An active list limits iteration to creases.
extern "C" u32 straighten(u32 ne,const u16* edges,const float* length,const float* rest,
        const float* rotation,const float* mass,float* points,const double* c,u32* active,double* axis){
    u32 total=0;
    for(u32 k=0;k<ne;k++){
        u32 a=edges[2*k],b=edges[2*k+1];
        if(!mass[a]&&!mass[b])continue;
        V delta=point(points,a)-point(points,b);
        double span=length[k],r=delta.square();
        V e=point(rest,a)-point(rest,b);
        V direction=rotate(rotation,a,e)+rotate(rotation,b,e);
        const double projection=delta.dot(direction);
        if(projection>0&&projection*projection>=span*span*c[0]*c[0]*direction.square()&&r<=span*span*c[1]*c[1])continue;
        V target=direction.normalized()*span;
        active[total]=k;
        axis[3*total]=target.x;axis[3*total+1]=target.y;axis[3*total+2]=target.z;
        total++;
    }
    for(u32 step=0;step<c[2];step++){
        u32 changes=0;
        for(u32 j=0;j<total;j++){
            u32 k=active[j],a=edges[2*k],b=edges[2*k+1];
            const V ref={axis[3*j],axis[3*j+1],axis[3*j+2]};
            V diff=point(points,a)-point(points,b);
            double r=length[k];r*=r;
            if(diff.dot(ref)>=c[3]*r&&diff.square()<=r*c[4]*c[4])continue;
            double gain=c[5]/((double)mass[a]+mass[b]);
            V move=(ref-diff)*gain;
            (move*mass[a]).add(points+3*a);
            (move*(-mass[b])).add(points+3*b);
            changes++;
        }
        if(!changes)break;
    }
    return total;
}

// A stackless BVH is built in bind space and refitted in posed space.
// Each internal record stores the first node after its complete subtree.
inline double lo(double a,double b){return a<b?a:b;}
inline double hi(double a,double b){return a>b?a:b;}
inline void boundsOf(float* bounds,V a){
    bounds[0]=lo(a.x,bounds[0]);bounds[1]=lo(a.y,bounds[1]);bounds[2]=lo(a.z,bounds[2]);
    bounds[3]=hi(a.x,bounds[3]);bounds[4]=hi(a.y,bounds[4]);bounds[5]=hi(a.z,bounds[5]);
}
inline bool box(const float* b,V p,V inv,double radius){
    double ax=(b[0]-p.x)*inv.x,bx=(b[3]-p.x)*inv.x;
    double ay=(b[1]-p.y)*inv.y,by=(b[4]-p.y)*inv.y;
    double az=(b[2]-p.z)*inv.z,bz=(b[5]-p.z)*inv.z;
    const double near=hi(hi(lo(ax,bx),lo(ay,by)),hi(0,lo(az,bz)));
    const double far=lo(lo(hi(ax,bx),hi(ay,by)),lo(radius,hi(az,bz)));
    return near<=far;
}
inline double rayHit(V origin,V ray,V a,V b,V c,double epsilon,double limit){
    V edge1=b-a,edge2=c-a;
    V p=ray.cross(edge2);
    double determinant=edge1.dot(p);
    if(__builtin_fabs(determinant)<epsilon)return limit;
    V t=origin-a;
    double u=t.dot(p)/determinant;
    if(u<0||u>1)return limit;
    V q=t.cross(edge1);
    double w=ray.dot(q)/determinant;
    if(w<0||w+u>1)return limit;
    double hit=edge2.dot(q)/determinant;
    return (hit>epsilon&&hit<limit)?hit:limit;
}
extern "C" u32 shadow(u32 nodes,const u32* ranges,const u16* triangles,const float* points,
  const float* normals,const u16* chosen,u32 count,const float* sample,u32 rays,const double* options,
  float* bounds,float* response){
    const double epsilon=options[0],bias=options[1],radius=options[2];
    const double extent=options[3],pole=options[4];
    for(u32 end=nodes;end;){
        u32 i=--end,start=ranges[3*i+1],n=ranges[3*i+2];
        float* output=bounds+i*6;
        if(n){
            for(u32 k=0;k<3;k++){output[k]=extent;output[k+3]=-extent;}
            for(u32 j=start;j<start+n;j++)boundsOf(output,point(points,triangles[j]));
        }else{
            u32 left=i+1,right=ranges[left*3];
            for(u32 k=0;k<3;k++){
                output[k]=lo(bounds[6*left+k],bounds[6*right+k]);
                output[k+3]=hi(bounds[6*left+3+k],bounds[6*right+3+k]);
            }
        }
    }
    u32 hits=0;
    for(u32 i=0;i<count;i++){
        const u32 id=chosen[i];
        const V n=point(normals,id).normalized(),origin=point(points,id)+n*bias;
        const V up=__builtin_fabs(n.y)<pole?V{0,1,0}:V{1,0,0};
        const V right=up.cross(n).normalized(),along=n.cross(right);
        double dark=0;
        for(u32 k=0;k<rays;k++){
            const V local=point(sample,k);
            const V ray=right*local.x+along*local.y+n*local.z;
            const V inv={ray.x?1/ray.x:extent,ray.y?1/ray.y:extent,ray.z?1/ray.z:extent};
            double distance=radius;
            for(u32 j=0;j<nodes;){
                if(!box(bounds+j*6,origin,inv,distance)){j=ranges[3*j];continue;}
                const u32 start=ranges[3*j+1],total=ranges[3*j+2];
                for(u32 m=start;m<start+total;m+=3){
                    u32 a=triangles[m],b=triangles[m+1],c=triangles[m+2];
                    if(id==a||id==b||id==c)continue;
                    distance=rayHit(origin,ray,point(points,a),point(points,b),point(points,c),epsilon,distance);
                }
                j++;
            }
            if(distance<radius){
                double f=1-distance/radius;
                dark+=f*f;hits++;
            }
        }
        response[i]=dark/rays;
    }
    return hits;
}

#include "transport.hpp"
