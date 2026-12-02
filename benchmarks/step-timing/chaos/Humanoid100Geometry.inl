// Native convex collision for the two shapes without a matching UE component.
#include "ProceduralMeshComponent.h"
#include "PhysicsEngine/BodySetup.h"
#include "Chaos/Convex.h"

namespace {
UProceduralMeshComponent* MakeRoundedHull(AActor* Owner, const FString& Kind, const FVector& Size) {
    constexpr int32 Azimuth = 32, Polar = 16;
    TArray<FVector> Points;
    if (Kind == TEXT("cylinder")) {
        for (const int32 Sign : {-1, 1}) {
            for (int32 I=0; I<Azimuth; ++I) {
                const double Angle = UE_TWO_PI * I / Azimuth;
                Points.Emplace(Size.X * FMath::Cos(Angle), Size.X * FMath::Sin(Angle), Sign * Size.Y);
            }
        }
    } else {
        Points.Emplace(0.,0.,Size.Z);
        for (int32 J=1; J<Polar; ++J) {
            const double Latitude = UE_PI * J / Polar;
            for (int32 I=0; I<Azimuth; ++I) {
                const double Angle = UE_TWO_PI * I / Azimuth;
                Points.Emplace(Size.X * FMath::Sin(Latitude) * FMath::Cos(Angle),
                               Size.Y * FMath::Sin(Latitude) * FMath::Sin(Angle),
                               Size.Z * FMath::Cos(Latitude));
            }
        }
        Points.Emplace(0.,0.,-Size.Z);
    }
    auto* Shape = NewObject<UProceduralMeshComponent>(Owner);
    Shape->bUseComplexAsSimpleCollision = false;
    Shape->bUseAsyncCooking = false;
    Shape->AddCollisionConvexMesh(MoveTemp(Points));
    return Shape;
}

bool ReadGeometry(UPrimitiveComponent* Shape, const FString& Kind, FVector& Dimensions, int32& Vertices) {
    Vertices=0;
    if (auto* Hull = Cast<UProceduralMeshComponent>(Shape)) {
        UBodySetup* Setup=Hull->GetBodySetup();
        if (!Setup || Setup->AggGeom.ConvexElems.Num()!=1) return false;
        const auto& Convex=Setup->AggGeom.ConvexElems[0].GetChaosConvexMesh();
        if (!Convex || Convex->NumVertices()<4) return false;
        FBox Bounds(ForceInit);
        for (const auto& Point:Convex->GetVertices()) Bounds+=FVector(Point);
        Dimensions=Bounds.GetExtent()/100.;
        Vertices=Convex->NumVertices();
    } else if (const auto* Box=Cast<UBoxComponent>(Shape)) {
        Dimensions=Box->GetScaledBoxExtent()/100.;
    } else if (const auto* Sphere=Cast<USphereComponent>(Shape)) {
        Dimensions=FVector(Sphere->GetScaledSphereRadius()/100.,0.,0.);
    } else if (const auto* Capsule=Cast<UCapsuleComponent>(Shape)) {
        Dimensions=FVector(Capsule->GetScaledCapsuleRadius()/100.,
                           (Capsule->GetScaledCapsuleHalfHeight()-Capsule->GetScaledCapsuleRadius())/100.,0.);
    } else return false;
    return true;
}
}
