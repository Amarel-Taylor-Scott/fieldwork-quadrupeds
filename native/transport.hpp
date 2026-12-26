// Fixed-width floating point arithmetic follows the readable JS path.
// Store the same intermediate Float32 values on both paths. This makes
// long replay comparisons sensitive to any actual integration change.
namespace deformation {
struct Quaternion {
    double x,y,z,w;
    V apply(V p) const {
        V d=V{x,y,z}.cross(p)*2;
        return {p.x+w*d.x+y*d.z-z*d.y,
                p.y+w*d.y+z*d.x-x*d.z,
                p.z+w*d.z+x*d.y-y*d.x};
    }
};
struct Step { double xx,xv,vx,vv,xa,va; };
struct Coefficients {
    double lock,relief,skin,gain,pressure,radial,tangent;
    double volume,bend,inverse,change,shear,warm;
    Step fat,skinMotion;
};
inline V read(const double* t){return {t[0],t[1],t[2]};}
inline double bounded(double x,double r){return lo(hi(x,-r),r);}
}

// Packed arrays are owned by one instance per rig. No global state or
// additional allocations. Movers are uploaded at each simulation step.
extern "C" void deformTime(u32 n,u32 count,u32 cold,
    const float* positions,const float* normals0,const u8* indices,const float* weights,
    const float* pins,const float* thickness,const float* rails,const float* joints,
    const float* along,const float* blend,const float* laplacian,const u32* index,const u16* neighbors,
    const u16* flexible,const u16* patches,const deformation::Coefficients* coef,
    const double* rigid,const float* activation,const float* tension,const double* arcs,
    const double* targets,const float* warm,
    float* driver,float* normals,float* goal,float* bands,float* thick,float* mass,
    float* inner,float* fat,float* surface,float* inertia,float* glide,float* before,
    float* history,float* speed,float* velocity,float* drift,float* elastic,
    float* correction,float* compliance,double* peaks){
    using namespace deformation;
    const Coefficients& c=*coef;
    double maxSlide=0,maxDisplacement=0;
    for(u32 i=0;i<n;i++){
        const u32 j=i*3,first=i*count;
        const double* key=rigid+indices[first]*8;
        double x=0,y=0,z=0,w=0,l=0,m=0,o=0,r=0,contract=0,load=0;
        for(u32 t=first;t<first+count;t++){
            const double q=weights[t];
            if(!q)break;
            u32 id=indices[t];
            const double* v=rigid+id*8;
            const double a=v[0]*key[0]+v[1]*key[1]+v[2]*key[2]+v[3]*key[3]<0?-q:q;
            x+=a*v[0];y+=a*v[1];z+=a*v[2];w+=a*v[3];
            l+=a*v[4];m+=a*v[5];o+=a*v[6];r+=a*v[7];
            contract+=q*activation[id];load+=q*tension[id];
        }
        double inv=1/(x*x+y*y+z*z+w*w),s=__builtin_sqrt(inv);
        Quaternion q{x*s,y*s,z*s,w*s};
        driver[i*4]=q.x;driver[i*4+1]=q.y;driver[i*4+2]=q.z;driver[i*4+3]=q.w;
        V translation=V{l*w-r*x+o*y-m*z,m*w-r*y+l*z-o*x,o*w-r*z+m*x-l*y}*(2*inv);
        const double lock=lo(1,hi(0,pins[i]+(1.-pins[i])*c.lock*load));
        const double soft=(1-lock)*(1.-rails[i]);
        bands[i]=lock;compliance[i]=soft;mass[i]=hi(soft,joints[i]*c.relief);
        V normal=q.apply(v(normals0+j));
        V center=q.apply(v(positions+j))+translation;
        if(flexible[i]){
            const double* arc=arcs+6*(flexible[i]-1);
            double u=along[i];
            center=center+read(arc)*u+read(arc+3)*(4*u*(1-u));
        }
        if(patches[i]){
            const double* target=targets+6*(patches[i]-1);
            center=center+(read(target)-center)*blend[i];
            normal=(normal+(read(target+3)-normal)*blend[i]).normalized();
        }
        center.store(goal+j);normal.store(normals+j);
        q.apply(v(laplacian+j)).store(correction+j);
        const double depth=c.skin+thickness[i]-c.gain*contract*(1.-rails[i]);
        const double width=thickness[i]*(1-contract*c.pressure);
        thick[i]=width;
        const double maxFat=c.radial*width*soft,maxSlip=c.tangent*soft;
        for(u32 a=j;a<j+3;a++){
            if(cold){velocity[a]=0;inertia[a]=0;glide[a]=0;drift[a]=0;speed[a]=0;}
            const double value=goal[a],movement=cold?0:(value-history[a])*c.inverse;
            const double accel=(movement-speed[a])*c.change*soft;
            speed[a]=movement;history[a]=value;
            const Step &f=c.fat,&g=c.skinMotion;
            const double u=inertia[a],v=velocity[a];
            velocity[a]=f.vx*u+f.vv*v-f.va*accel;
            inertia[a]=bounded(f.xx*u+f.xv*v-f.xa*accel,maxFat);
            inner[a]=value-normals[a]*depth;
            fat[a]=inner[a]+normals[a]*width+inertia[a];
            const double z=glide[a],p=drift[a];
            drift[a]=g.vx*z+g.vv*p-g.va*accel;
            elastic[a]=bounded(g.xx*z+g.xv*p-g.xa*accel,maxSlip);
            maxDisplacement=hi(maxDisplacement,__builtin_fabs(inertia[a]));
        }
    }
    for(u32 i=0;i<n;i++){
        u32 j=3*i;
        V sum{};
        for(u32 k=index[i];k<index[i+1];k++)sum=sum+point(elastic,neighbors[k]);
        const double d=c.shear*compliance[i],gain=d/(index[i+1]-index[i]);
        V u=sum*gain+point(elastic,i)*(1-d),normal=v(normals+j);
        (u-normal*normal.dot(u)).store(glide+j);
        for(u32 a=j;a<j+3;a++){
            before[a]=fat[a]+normals[a]*c.skin+glide[a];
            surface[a]=before[a]+c.warm*warm[a];
            maxSlide=hi(maxSlide,__builtin_fabs(glide[a]));
        }
    }
    for(u32 i=0;i<n;i++)if(joints[i]){
        V sum{};
        for(u32 k=index[i];k<index[i+1];k++)sum=sum+point(before,neighbors[k]);
        V normal=point(normals,i);
        V shift=sum*(1./(index[i+1]-index[i]))-point(before,i)-point(correction,i);
        shift=shift+normal*(-shift.dot(normal)*c.volume);
        (shift*(c.bend*joints[i])).add(surface+i*3);
    }
    peaks[0]=maxSlide;peaks[1]=maxDisplacement;
}
