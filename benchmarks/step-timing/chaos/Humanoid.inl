// This test uses the original one-human body's compound primitives and 21 noise-driven motors.
#include "Components/CapsuleComponent.h"
#include "PhysicsEngine/PhysicsConstraintComponent.h"
#include "Math/RotationMatrix.h"
#include "Physics/PhysicsInterfaceTypes.h"
#include "Chaos/ChaosEngineInterface.h"
#ifdef DEXLAB_HUMANOID100
#include "Humanoid100Geometry.inl"
#endif
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FChaosHumanoid, "DexLab.Humanoid", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace {
struct FHinge {
    int32 Motor=0; FVector Pivot,Axis; double Low,High,Stiff,Damp,Gear;
};
struct FHumGeom { FString Type; FVector Pos,Size; FQuat Q; double Mu; int32 Dim; };
struct FHumBody {
    FString Name; int32 Parent=0; double Mass=0;
    FVector Pos,Com,Inertia; FQuat Q,InertiaFrame;
    TArray<FHumGeom> Shapes; TArray<FHinge> Hinges;
    UPrimitiveComponent* Root=nullptr; TArray<UPrimitiveComponent*> Parts; FTransform Reset;
};
FQuat SourceQ(const TArray<FString>& F,int32 N) {
    return FQuat(-FCString::Atod(*F[N]),FCString::Atod(*F[N+1]),-FCString::Atod(*F[N+2]),FCString::Atod(*F[N+3]));
}
bool ReadHumanoid(const FString& Dir,const FString& Name,TArray<FHumBody>& Bodies,TArray<uint8>& Controls,int32& Steps,double& Dt) {
    TArray<FString> Rows, F; Bodies.AddDefaulted();
    if (!FFileHelper::LoadFileToStringArray(Rows,*(Dir/(Name+TEXT(".tsv")))) ||
        !FFileHelper::LoadFileToArray(Controls,*(Dir/(Name+TEXT(".bin"))))) return false;
    for (const FString& Row:Rows) {
        Row.ParseIntoArray(F,TEXT("\t"),true);
        if (F[0]==TEXT("header")) { Steps=FCString::Atoi(*F[1]); Dt=FCString::Atod(*F[2]); continue; }
        const int32 Id=FCString::Atoi(*F[1]);
        if (F[0]==TEXT("body")) {
            if (Id != Bodies.Num()) return false;
            FHumBody& B=Bodies.AddDefaulted_GetRef(); B.Parent=FCString::Atoi(*F[2]); B.Name=F[3]; B.Pos=ToUE(ReadVector(F,4));
            B.Q=SourceQ(F,7); B.Mass=FCString::Atod(*F[11]); B.Com=ToUE(ReadVector(F,12)); B.Inertia=ReadVector(F,15); B.InertiaFrame=SourceQ(F,18);
        } else if (F[0]==TEXT("geom")) {
            auto& G=Bodies[Id].Shapes.AddDefaulted_GetRef(); G.Type=F[2]; G.Pos=ToUE(ReadVector(F,3)); G.Q=SourceQ(F,6);
            G.Size=ReadVector(F,10)*100.; G.Mu=FCString::Atod(*F[13]); G.Dim=FCString::Atoi(*F[14]);
        } else if (F[0]==TEXT("hinge")) {
            auto& H=Bodies[Id].Hinges.AddDefaulted_GetRef(); H.Motor=FCString::Atoi(*F[2]); H.Pivot=ToUE(ReadVector(F,3));
            const FVector A=ReadVector(F,6); H.Axis=FVector(-A.X,A.Y,-A.Z).GetSafeNormal();
            H.Low=FCString::Atod(*F[9]); H.High=FCString::Atod(*F[10]); H.Stiff=FCString::Atod(*F[11]); H.Damp=FCString::Atod(*F[12]); H.Gear=FCString::Atod(*F[13]);
        } else return false;
    }
    const bool MatchingTask=Name==TEXT("humanoid100") ? (Bodies.Num()==117 && Steps==1500) : (Bodies.Num()==17 && Steps==20000);
    return MatchingTask && Controls.Num()==Steps*21*int32(sizeof(double));
}
bool MakeHumanoid(UWorld* W, TArray<FHumBody>& Bodies, TArray<UPhysicsConstraintComponent*>& Joints) {
    for (int32 I=0;I<Bodies.Num();++I) {
        FHumBody& B=Bodies[I];
        if (!B.Shapes.Num()) return false;
        AActor* A=W->SpawnActor<AActor>();
        for (const auto& G:B.Shapes) {
            UPrimitiveComponent* Shape=nullptr;
            FVector Center=G.Pos;
            if (G.Type==TEXT("plane")) { auto* C=NewObject<UBoxComponent>(A); C->InitBoxExtent(FVector(25000.,25000.,100.)); Center.Z-=100.; Shape=C; }
            else if(G.Type==TEXT("capsule")) { auto* C=NewObject<UCapsuleComponent>(A); C->InitCapsuleSize(G.Size.X,G.Size.X+G.Size.Y); Shape=C; }
            else if(G.Type==TEXT("sphere")) { auto* C=NewObject<USphereComponent>(A); C->InitSphereRadius(G.Size.X); Shape=C; }
            else if (G.Type==TEXT("box")) { auto* C=NewObject<UBoxComponent>(A); C->InitBoxExtent(G.Size); Shape=C; }
#ifdef DEXLAB_HUMANOID100
            else if (G.Type==TEXT("ellipsoid") || G.Type==TEXT("cylinder")) Shape=MakeRoundedHull(A,G.Type,G.Size);
#endif
            else return false;
            B.Parts.Add(Shape);
            A->AddInstanceComponent(Shape);
            if (!B.Root) A->SetRootComponent(Shape);
            Shape->SetMobility(I? EComponentMobility::Movable:EComponentMobility::Static);
            Shape->SetWorldTransform(FTransform(G.Q,Center)); Shape->SetCollisionObjectType(I?ECC_PhysicsBody:ECC_WorldStatic);
            Shape->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics); Shape->SetCollisionResponseToAllChannels(ECR_Block);
            auto* Mat=NewObject<UPhysicalMaterial>(A);
            // Source body/body pairs have condim=1. The floor has condim=3 and sliding mu=1.
            const float Mu=G.Dim==1?0.f:G.Mu;
            Mat->Friction=Mu; Mat->StaticFriction=Mu; Mat->Restitution=0.f;
            Mat->bOverrideFrictionCombineMode=true; Mat->FrictionCombineMode=EFrictionCombineMode::Max;
            Mat->SleepLinearVelocityThreshold=0.f; Mat->SleepAngularVelocityThreshold=0.f; Shape->SetPhysMaterialOverride(Mat);
            Shape->BodyInstance.LinearDamping=0; Shape->BodyInstance.AngularDamping=0;
            Shape->BodyInstance.SetInertiaConditioningEnabled(false);
            Shape->RegisterComponentWithWorld(W);
            if (!B.Root) {
                B.Root=Shape; B.Reset=FTransform(G.Q,Center);
                if (I) {
                    Shape->SetSimulatePhysics(true); Shape->SetPhysicsMaxAngularVelocityInRadians(1000.);
                    Shape->BodyInstance.SleepFamily=ESleepFamily::Custom; Shape->BodyInstance.CustomSleepThresholdMultiplier=0.f;
                }
            } else {
                Shape->AttachToComponent(B.Root,FAttachmentTransformRules(EAttachmentRule::KeepWorld,true));
            }
        }
        if (I) {
            B.Root->SetMassOverrideInKg(NAME_None,B.Mass,true);
            const FVector Offset=B.Root->GetComponentTransform().InverseTransformVectorNoScale(B.Com-B.Root->GetCenterOfMass());
            B.Root->SetCenterOfMass(Offset);
        }
    }
    for (int32 I=2;I<Bodies.Num();++I) {
        auto& B=Bodies[I]; if (B.Parent==0) continue; auto& P=Bodies[B.Parent];
        auto* J=NewObject<UPhysicsConstraintComponent>(B.Root->GetOwner());
        B.Root->GetOwner()->AddInstanceComponent(J);
        FQuat Frame=B.Q; FVector Pivot=B.Pos;
        if (B.Hinges.Num()) {
            const FVector X=B.Hinges[0].Axis;
            Frame=B.Hinges.Num()>1 ? FRotationMatrix::MakeFromXZ(X,B.Hinges[1].Axis).ToQuat():FRotationMatrix::MakeFromX(X).ToQuat();
            Pivot=B.Hinges[0].Pivot;
        }
        J->SetWorldTransform(FTransform(Frame,Pivot)); J->SetDisableCollision(true);
        J->SetLinearXLimit(ELinearConstraintMotion::LCM_Locked,0.f); J->SetLinearYLimit(ELinearConstraintMotion::LCM_Locked,0.f); J->SetLinearZLimit(ELinearConstraintMotion::LCM_Locked,0.f);
        auto Limit=[&](int32 K){return B.Hinges.IsValidIndex(K)? FMath::RadiansToDegrees(FMath::Max(-B.Hinges[K].Low,B.Hinges[K].High)):0.;};
        auto Mode=[&](int32 K){return B.Hinges.IsValidIndex(K)?EAngularConstraintMotion::ACM_Limited:EAngularConstraintMotion::ACM_Locked;};
        J->SetAngularTwistLimit(Mode(0),Limit(0)); J->SetAngularSwing1Limit(Mode(1),Limit(1)); J->SetAngularSwing2Limit(Mode(2),Limit(2));
        J->RegisterComponentWithWorld(W);
        J->SetConstrainedComponents(P.Root,NAME_None,B.Root,NAME_None); Joints.Add(J);
    }
    return true;
}
FTransform BodyPose(const FHumBody& B) {
    const FTransform Proxy=B.Root->BodyInstance.GetUnrealWorldTransform();
    return FTransform(Proxy.GetRotation()*B.Reset.GetRotation().Inverse()*B.Q,Proxy.TransformPosition(B.Reset.InverseTransformPosition(B.Pos)));
}
void ApplyOriginalMotors(TArray<FHumBody>& Bodies,const double* U,double* Angles) {
    for (int32 I=2;I<Bodies.Num();++I) {
        FHumBody& B=Bodies[I]; if (!B.Hinges.Num()) continue;
        FHumBody& P=Bodies[B.Parent];
        const FQuat ParentDelta=P.Root->BodyInstance.GetUnrealWorldTransform().GetRotation()*P.Reset.GetRotation().Inverse();
        const FQuat ChildDelta=B.Root->BodyInstance.GetUnrealWorldTransform().GetRotation()*B.Reset.GetRotation().Inverse();
        FQuat Rel=ParentDelta.Inverse()*ChildDelta; if (Rel.W<0.) Rel=Rel*-1.;
        FVector RotationAxis; double Angle; Rel.ToAxisAndAngle(RotationAxis,Angle);
        const FVector Wrel=B.Root->GetPhysicsAngularVelocityInRadians()-P.Root->GetPhysicsAngularVelocityInRadians();
        FVector Torque=FVector::ZeroVector;
        for (const auto& H:B.Hinges) {
            const FVector Axis=ParentDelta.RotateVector(H.Axis);
            const double Q=Angle*FVector::DotProduct(RotationAxis,H.Axis);
            if (Angles) Angles[H.Motor]=Q;
            const double Qd=FVector::DotProduct(Wrel,Axis);
            Torque+=Axis*((U[H.Motor]*H.Gear-H.Stiff*Q-H.Damp*Qd)*10000.);
        }
        B.Root->AddTorqueInRadians(Torque); P.Root->AddTorqueInRadians(-Torque);
    }
}
}
bool FChaosHumanoid::RunTest(const FString&) {
    const FString Dir=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
    const bool Many=FParse::Param(FCommandLine::Get(),TEXT("MjbenchHumanoid100"));
    const FString Name=Many?TEXT("humanoid100"):TEXT("humanoid");
    auto Saved=[&](const TCHAR* Suffix){return Dir/TEXT("Saved")/(Name+Suffix);};
    FString FreeTrace=TEXT("step,id,x,y,z\n"), Pairs=TEXT("step,free_static,free_free,free_human\n");
    FString Geometry=TEXT("id,kind,x,y,z,qx,qy,qz,qw,sx,sy,sz,cooked_vertices\n");
    FString Rows=TEXT("pass,step,simulation_frame,torso_x,torso_y,torso_z,active_points,native_joints,right_tendon_estimate,left_tendon_estimate\n"), Samples, ResetValues=TEXT("id,mass,com_x,com_y,com_z,ix,iy,iz,px,py,pz\n");
    for (int32 Pass=0;Pass<6;++Pass) {
        TArray<FHumBody> Bodies; TArray<uint8> Bin; int32 Steps=0; double Dt=0.;
        if (!ReadHumanoid(Dir,Name,Bodies,Bin,Steps,Dt)){ AddError(TEXT("Invalid frozen humanoid inputs")); return false; }
        auto Init=UWorld::InitializationValues().CreatePhysicsScene(true).ShouldSimulatePhysics(true).CreateNavigation(false).CreateAISystem(false).AllowAudioPlayback(false);
        UWorld* W=UWorld::CreateWorld(EWorldType::Game,false,NAME_None,nullptr,true,ERHIFeatureLevel::Num,&Init); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(W);
        TArray<UPhysicsConstraintComponent*> Joints;
        if(!MakeHumanoid(W,Bodies,Joints)){ AddError(TEXT("Body construction failed")); return false; }
        W->InitializeActorsForPlay(FURL()); W->BeginPlay(); auto* S=W->GetPhysicsScene(); auto* Solver=S->GetSolver();
        // Welding computes compound mass properties. Apply the original SI tensor to the assembled rigid body.
        for (int32 I=1; I<Bodies.Num(); ++I) {
            FHumBody& B=Bodies[I];
            const FTransform Actual=B.Root->BodyInstance.GetUnrealWorldTransform();
            const FTransform Local(Actual.GetRotation().Inverse()*B.InertiaFrame,Actual.InverseTransformPosition(B.Com));
            FPhysicsCommand::ExecuteWrite(B.Root->BodyInstance.GetPhysicsActorHandle(),[&](const FPhysicsActorHandle& Handle) {
                FPhysicsInterface::SetMassSpaceInertiaTensor_AssumesLocked(Handle,B.Inertia*10000.);
                FPhysicsInterface::SetMass_AssumesLocked(Handle,float(B.Mass));
                FPhysicsInterface::SetComLocalPose_AssumesLocked(Handle,Local);
            });
        }
        if(Pass==0) for(int32 I=1;I<Bodies.Num();++I) {
            auto& B=Bodies[I];
            ResetValues+=FString::Printf(TEXT("%d,%.12g,%s,%s,%s\n"),I,double(B.Root->BodyInstance.GetBodyMass()),*Numbers(FromUE(B.Root->GetCenterOfMass())),*Numbers(B.Root->BodyInstance.GetBodyInertiaTensor()/10000.),*Numbers(FromUE(BodyPose(B).GetLocation())));
        }
        if(Pass==0) FFileHelper::SaveStringToFile(ResetValues,*Saved(TEXT("-init.csv")));
#ifdef DEXLAB_HUMANOID100
        if (Many && Pass==0) {
            for (int32 I=0;I<Bodies.Num();++I) {
                const auto& B=Bodies[I];
                for (int32 J=0;J<B.Parts.Num();++J) {
                    auto* Part=B.Parts[J];
                    FVector D; int32 Vertices;
                    if (!ReadGeometry(Part,B.Shapes[J].Type,D,Vertices)) { AddError(TEXT("Missing cooked collision geometry")); return false; }
                    const FQuat Q=Part->GetComponentQuat();
                    Geometry+=FString::Printf(TEXT("%d,%s,%s,%.12g,%.12g,%.12g,%.12g,%s,%d\n"),I,*B.Shapes[J].Type,
                         *Numbers(FromUE(Part->GetComponentLocation())),-Q.X,Q.Y,-Q.Z,Q.W,*Numbers(D),Vertices);
                }
            }
            FFileHelper::SaveStringToFile(Geometry,*Saved(TEXT("-geometry.csv")));
        }
#endif
        TMap<const void*,int32> ClassByParticle;
        double Wall=0.; const FVector Gravity(0,0,-981); const int32 BeginFrame=Solver->GetCurrentFrame();
        for(int32 Step=1;Step<=Steps;++Step) {
            double Angles[21]{};
            const double Start=FPlatformTime::Seconds(); ApplyOriginalMotors(Bodies,reinterpret_cast<const double*>(Bin.GetData())+(Step-1)*21,Pass?nullptr:Angles);
            S->SetUpForFrame(&Gravity,Dt,0.f,Dt,Dt,1,false); S->StartFrame(); S->WaitPhysScenes(); S->EndFrame(); Wall+=FPlatformTime::Seconds()-Start;
            if(Pass==0){
                const FVector Torso=FromUE(BodyPose(Bodies[1]).GetLocation());
                int32 Pts=0, FreeStatic=0, FreeFree=0, FreeHuman=0;
                if (Many && Step==1) for (int32 I=0;I<Bodies.Num();++I) {
                    for (auto* Part:Bodies[I].Parts) {
                        const auto& Handle=Part->BodyInstance.GetActorReferenceWithWelding();
                        if (Handle) ClassByParticle.Add(Handle->GetHandle_LowLevel(),I==0?0:(I<17?1:2));
                    }
                }
                for(const auto* C:Solver->GetEvolution()->GetCollisionConstraints().GetConstraints()) {
                    if (!C || !C->IsEnabled()) continue;
                    int32 Active=0; for(int32 Q=0;Q<C->NumManifoldPoints();++Q) Active+=C->IsManifoldPointActive(Q);
                    Pts+=Active;
                    if (Many && Active) {
                        const int32* A=ClassByParticle.Find(C->GetParticle0()); const int32* B=ClassByParticle.Find(C->GetParticle1());
                        if (!A || !B) { AddError(TEXT("Contact particle missing from source body map")); return false; }
                        if (*A==2 || *B==2) {
                            const int32 Peer=FMath::Min(*A,*B);
                            if (Peer==0) FreeStatic+=Active;
                            else if (Peer==1) FreeHuman+=Active;
                            else FreeFree+=Active;
                        }
                    }
                }
                if (Many) {
                    Pairs+=FString::Printf(TEXT("%d,%d,%d,%d\n"),Step,FreeStatic,FreeFree,FreeHuman);
                    if (Step==1 || Step%150==0) for(int32 I=17;I<Bodies.Num();++I)
                        FreeTrace+=FString::Printf(TEXT("%d,%d,%s\n"),Step,I,*Numbers(FromUE(BodyPose(Bodies[I]).GetLocation())));
                }
                Rows+=FString::Printf(TEXT("0,%d,%d,%s,%d,%d,%.12g,%.12g\n"),Step,Solver->GetCurrentFrame()-BeginFrame,*Numbers(Torso),Pts,Solver->GetEvolution()->GetJointCombinedConstraints().NumConstraints(),.5*(Angles[5]-Angles[6]),.5*(Angles[11]-Angles[12]));
                if(Torso.ContainsNaN() || Torso.Size()>100. || Torso.Z < -0.5) {
                    FFileHelper::SaveStringToFile(Rows,*Saved(TEXT("-trace.csv"))); AddError(TEXT("Humanoid left its physical replay window")); return false;
                }
            }
        }
        if(Solver->GetCurrentFrame()-BeginFrame!=Steps){ AddError(TEXT("Humanoid native-frame mismatch")); return false; }
        if(!Pass) {
            FFileHelper::SaveStringToFile(Rows,*Saved(TEXT("-trace.csv")));
            if(Many) {
                FFileHelper::SaveStringToFile(FreeTrace,*Saved(TEXT("-free.csv")));
                FFileHelper::SaveStringToFile(Pairs,*Saved(TEXT("-pairs.csv")));
            }
        }
        else {
            Samples+=FString::Printf(TEXT("%d,%d,%.12g,%s\n"),Pass,Steps,Wall*1e6/Steps,*Numbers(FromUE(BodyPose(Bodies[1]).GetLocation())));
            FFileHelper::SaveStringToFile(Samples,*Saved(TEXT("-samples.csv")));
        }
        W->DestroyWorld(false); GEngine->DestroyWorldContext(W);
    }
    return true;
}
