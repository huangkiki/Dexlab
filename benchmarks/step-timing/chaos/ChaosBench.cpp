// Native UE 5.8.4 editor automation. The physics scene is advanced separately from the world tick.
#include "Modules/ModuleManager.h"
#include "Components/BoxComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/PlatformTime.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Physics/Experimental/PhysScene_Chaos.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PBDRigidsSolver.h"
#include "PhysicsProxy/SingleParticlePhysicsProxy.h"

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, ChaosDrop, "ChaosDrop");
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FChaosBench, "DexLab.Mjbench", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace {
struct FItem {
    int32 Id;
    FString Type;
    double Mass, Friction;
    FVector Half, Pos, Vel, Omega, Inertia;
    FQuat Rot;
};
struct FInput {
    int32 Steps;
    double Dt;
    FVector Gravity;
    TArray<FItem> Items;
};
FVector ToUE(const FVector& V) { return FVector(V.X, -V.Y, V.Z) * 100.; }
FVector FromUE(const FVector& V) { return FVector(V.X, -V.Y, V.Z) / 100.; }
FVector ReadVector(const TArray<FString>& Fields, int32 N) {
    return FVector(FCString::Atod(*Fields[N]), FCString::Atod(*Fields[N+1]), FCString::Atod(*Fields[N+2]));
}
bool ReadInput(const FString& Path, FInput& Input) {
    TArray<FString> Rows, F;
    if (!FFileHelper::LoadFileToStringArray(Rows,*Path) || Rows.Num()<2) return false;
    Rows[0].ParseIntoArray(F,TEXT("\t"),true);
    if (F.Num()!=5) return false;
    Input.Steps=FCString::Atoi(*F[0]); Input.Dt=FCString::Atod(*F[1]); Input.Gravity=ToUE(ReadVector(F,2));
    for (int32 N=1;N<Rows.Num();++N) {
        Rows[N].ParseIntoArray(F,TEXT("\t"),true);
        if (F.Num()!=23) return false;
        FItem I; I.Id=FCString::Atoi(*F[0]); I.Type=F[1]; I.Mass=FCString::Atod(*F[2]); I.Friction=FCString::Atod(*F[3]);
        I.Half=ReadVector(F,4)*100.; I.Pos=ToUE(ReadVector(F,7));
        I.Rot=FQuat(-FCString::Atod(*F[10]),FCString::Atod(*F[11]),-FCString::Atod(*F[12]),FCString::Atod(*F[13]));
        I.Vel=ToUE(ReadVector(F,14)); const FVector W=ReadVector(F,17); I.Omega=FVector(-W.X,W.Y,-W.Z);
        I.Inertia=ReadVector(F,20);
        if (I.Id != Input.Items.Num()) return false;
        Input.Items.Add(I);
    }
    return true;
}
FString Numbers(const FVector& V) {
    return FString::Printf(TEXT("%.12g,%.12g,%.12g"),V.X,V.Y,V.Z);
}
UShapeComponent* AddPrimitive(UWorld* World,const FItem& Item) {
    AActor* Actor=World->SpawnActor<AActor>();
    UShapeComponent* Shape=nullptr;
    FVector Center=Item.Pos;
    if (Item.Type==TEXT("sphere")) {
        auto* Sphere=NewObject<USphereComponent>(Actor);
        Sphere->InitSphereRadius(Item.Half.X); Shape=Sphere;
    } else {
        auto* Box=NewObject<UBoxComponent>(Actor);
        FVector Half=Item.Half;
        if (Item.Type==TEXT("plane")) {
            // Large finite support with its top face coincident with the source half-space.
            Half=FVector(25000.,25000.,1000.);
            Center-=Item.Rot.RotateVector(FVector(0.,0.,Half.Z));
        }
        Box->InitBoxExtent(Half); Shape=Box;
    }
    Actor->SetRootComponent(Shape); Actor->AddInstanceComponent(Shape);
    Shape->SetMobility(Item.Mass>0.? EComponentMobility::Movable:EComponentMobility::Static);
    Shape->SetWorldTransform(FTransform(Item.Rot,Center));
    Shape->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    Shape->SetCollisionObjectType(Item.Mass>0.? ECC_PhysicsBody:ECC_WorldStatic);
    Shape->SetCollisionResponseToAllChannels(ECR_Block);
    UPhysicalMaterial* Mat=NewObject<UPhysicalMaterial>(Actor);
    Mat->Friction=Item.Friction; Mat->StaticFriction=Item.Friction; Mat->Restitution=0.f;
    Mat->bOverrideFrictionCombineMode=true; Mat->FrictionCombineMode=EFrictionCombineMode::Max;
    Mat->SleepLinearVelocityThreshold=0.f; Mat->SleepAngularVelocityThreshold=0.f;
    Shape->SetPhysMaterialOverride(Mat);
    FBodyInstance& Body=Shape->BodyInstance;
    Body.LinearDamping=0.f; Body.AngularDamping=0.f;
    if (Item.Mass>0.) {
        Body.SetMassOverride(Item.Mass); Body.SleepFamily=ESleepFamily::Custom;
        Body.CustomSleepThresholdMultiplier=0.f; Body.SetInertiaConditioningEnabled(false);
    }
    Shape->RegisterComponentWithWorld(World);
    if (Item.Mass>0.) {
        Shape->SetSimulatePhysics(true);
        Shape->SetPhysicsMaxAngularVelocityInRadians(10000.);
        Shape->SetPhysicsLinearVelocity(Item.Vel);
        Shape->SetPhysicsAngularVelocityInRadians(Item.Omega);
        Shape->WakeAllRigidBodies();
    }
    return Shape;
}

bool Replay(const FInput& Input,const FString& Name,const FString& Out,int32 Pass) {
    auto Init=UWorld::InitializationValues().CreatePhysicsScene(true).ShouldSimulatePhysics(true)
        .CreateNavigation(false).CreateAISystem(false).AllowAudioPlayback(false);
    UWorld* World=UWorld::CreateWorld(EWorldType::Game,false,NAME_None,nullptr,true,ERHIFeatureLevel::Num,&Init);
    GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
    TArray<UShapeComponent*> Shapes;
    for (const auto& I:Input.Items) Shapes.Add(AddPrimitive(World,I));
    World->InitializeActorsForPlay(FURL()); World->BeginPlay();
    auto* Scene=World->GetPhysicsScene();
    auto* Solver=Scene->GetSolver();
    FString InitRows=TEXT("id,px,py,pz,vx,vy,vz,wx,wy,wz,mass,ix,iy,iz,qx,qy,qz,qw\n");
    FString Frames=TEXT("step,id,px,py,pz\n");
    FString Counts=TEXT("step,solver_frame,active_points,active_pairs,event_points\n");
    FString Samples;
    auto Save=[&](const TCHAR* Suffix,const FString& S) {
        return FFileHelper::SaveStringToFile(S,*(Out/TEXT("Saved")/(Name+Suffix)));
    };
    int32 FirstDynamic=0;
    while (FirstDynamic<Input.Items.Num() && !Input.Items[FirstDynamic].Mass) ++FirstDynamic;
    auto ObservePositions=[&](int32 Step) {
        for (int32 I=FirstDynamic;I<Shapes.Num();++I) {
            auto& B=Shapes[I]->BodyInstance; const FTransform T=B.GetUnrealWorldTransform();
            const FVector X=FromUE(T.GetLocation());
            Frames+=FString::Printf(TEXT("%d,%d,%s\n"),Step,I,*Numbers(X));
            if (Step==0) {
                const FVector W=B.GetUnrealWorldAngularVelocityInRadians();
                const FQuat Q=T.GetRotation();
                InitRows+=FString::Printf(TEXT("%d,%s,%s,%s,%.12g,%s,%.12g,%.12g,%.12g,%.12g\n"),I,*Numbers(X),
                    *Numbers(FromUE(B.GetUnrealWorldVelocity())),*Numbers(FVector(-W.X,W.Y,-W.Z)),
                    double(B.GetBodyMass()),*Numbers(B.GetBodyInertiaTensor()/10000.),-Q.X,Q.Y,-Q.Z,Q.W);
            }
        }
    };
    if (!Pass) ObservePositions(0);
    double Seconds=0;
    const int32 InitialFrame=Solver->GetCurrentFrame();
    for (int32 Step=1;Step<=Input.Steps;++Step) {
        const double Start=FPlatformTime::Seconds();
        Scene->SetUpForFrame(&Input.Gravity,Input.Dt,0.f,Input.Dt,Input.Dt,1,false);
        Scene->StartFrame(); Scene->WaitPhysScenes(); Scene->EndFrame();
        Seconds+=FPlatformTime::Seconds()-Start;
        if (Pass) continue;
        if (Step==1 || Step%(Input.Steps/10)==0) ObservePositions(Step);
        TMap<const void*,int32> Ids;
        for (int32 I=0;I<Shapes.Num();++I) {
            const auto& Handle=Shapes[I]->BodyInstance.GetPhysicsActorHandle();
            if (Handle) Ids.Add(Handle->GetHandle_LowLevel(),I);
        }
        int32 Pts=0,Pairs=0,Event=0;
        for (const auto* Constraint:Solver->GetEvolution()->GetCollisionConstraints().GetConstraints()) {
            if (!Constraint || !Constraint->IsEnabled()) continue;
            int32 Active=0;
            for (int32 I=0;I<Constraint->NumManifoldPoints();++I)
                Active+=Constraint->IsManifoldPointActive(I);
            if (!Active) continue;
            Pts+=Active; ++Pairs;
            const int32* A=Ids.Find(Constraint->GetParticle0()); const int32* B=Ids.Find(Constraint->GetParticle1());
            if (!A || !B) continue;
            bool Hit=Name==TEXT("boxpile") ?
                ((*A==1 || *A==2) && *B>=FirstDynamic) || ((*B==1 || *B==2) && *A>=FirstDynamic):
                (*A==FirstDynamic && *B>FirstDynamic) || (*B==FirstDynamic && *A>FirstDynamic);
            if (Hit) Event+=Active;
        }
        Counts+=FString::Printf(TEXT("%d,%d,%d,%d,%d\n"),Step,Solver->GetCurrentFrame()-InitialFrame,Pts,Pairs,Event);
    }
    const int32 Advanced=Solver->GetCurrentFrame()-InitialFrame;
    bool Good=Advanced==Input.Steps;
    if (!Pass) Good=Save(TEXT("-init.csv"),InitRows) && Save(TEXT("-trace.csv"),Frames) && Save(TEXT("-contacts.csv"),Counts) && Good;
    else {
        const FVector Last=FromUE(Shapes[FirstDynamic]->BodyInstance.GetUnrealWorldTransform().GetLocation());
        Samples=FString::Printf(TEXT("%d,%d,%.12g,%s\n"),Pass,Advanced,Seconds*1e6/Input.Steps,*Numbers(Last));
        Good=FFileHelper::SaveStringToFile(Samples,*(Out/TEXT("Saved")/(Name+TEXT("-samples.csv"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append) && Good;
    }
    World->DestroyWorld(false); GEngine->DestroyWorldContext(World);
    return Good;
}
}
bool FChaosBench::RunTest(const FString&) {
    const FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
    for (const FString& Name : {FString(TEXT("boxpile")),FString(TEXT("stonehenge"))}) {
        FInput Input;
        if (!ReadInput(Root/(Name+TEXT(".tsv")),Input)) { AddError(TEXT("Could not load ")+Name); return false; }
        IFileManager::Get().Delete(*(Root/TEXT("Saved")/(Name+TEXT("-samples.csv"))),false,true);
        for (int32 Pass=0;Pass<6;++Pass) {
            if (!Replay(Input,Name,Root,Pass)) { AddError(TEXT("Native physics-frame or output verification failed: ")+Name); return false; }
        }
    }
    return true;
}
