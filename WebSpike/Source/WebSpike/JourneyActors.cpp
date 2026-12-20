#include "JourneyActors.h"

#include "Components/SplineComponent.h"
#include "Misc/FileHelper.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"

// ---------------------------------------------------------------------------------------------------------------
// AJourneyPath

AJourneyPath::AJourneyPath()
{
	PrimaryActorTick.bCanEverTick = false;
	Spline = CreateDefaultSubobject<USplineComponent>(TEXT("Spline"));
	RootComponent = Spline;
}

void AJourneyPath::SetPoints(const TArray<FVector>& WorldPoints)
{
	Modify();
	Spline->SetSplinePoints(WorldPoints, ESplineCoordinateSpace::World, /*bUpdateSpline*/ true);
}

float AJourneyPath::Length() const
{
	return Spline ? Spline->GetSplineLength() : 0.f;
}

float AJourneyPath::PointDistance(int32 Point) const
{
	if (!Spline || Spline->GetNumberOfSplinePoints() == 0)
	{
		return 0.f;
	}
	return Spline->GetDistanceAlongSplineAtSplinePoint(FMath::Clamp(Point, 0, Spline->GetNumberOfSplinePoints() - 1));
}

float AJourneyPath::StageStart(int32 Stage) const
{
	return Stages.IsValidIndex(Stage) ? PointDistance(Stages[Stage].StartPoint) : 0.f;
}

float AJourneyPath::StageEnd(int32 Stage) const
{
	return Stages.IsValidIndex(Stage + 1) ? StageStart(Stage + 1) : Length();
}

int32 AJourneyPath::StageAt(float Distance) const
{
	int32 Found = 0;
	for (int32 I = 0; I < Stages.Num(); ++I)
	{
		if (Distance >= StageStart(I))
		{
			Found = I;
		}
	}
	return Found;
}

// ---------------------------------------------------------------------------------------------------------------
// AJourneyTrain

AJourneyTrain::AJourneyTrain()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

bool AJourneyTrain::LoadCarFromJson(const FString& FilePath)
{
	FString Json;
	TArray<FBerlinPiece> Loaded;
	if (!FFileHelper::LoadFileToString(Json, *FilePath) || !ABerlinKit::ParsePiecesJson(Json, Loaded))
	{
		return false;
	}
	Modify();
	CarPieces = MoveTemp(Loaded);
	Rebuild();
	return true;
}

void AJourneyTrain::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void AJourneyTrain::BeginPlay()
{
	Super::BeginPlay();
	if (Cars.Num() != NumCars)
	{
		Rebuild();
	}
}

void AJourneyTrain::Rebuild()
{
	for (FBerlinPieceSet& S : Sets)
	{
		S.Clear();
	}
	for (USceneComponent* C : Cars)
	{
		if (C)
		{
			C->DestroyComponent();
		}
	}
	Sets.Reset();
	Cars.Reset();

	for (int32 I = 0; I < NumCars; ++I)
	{
		USceneComponent* Car = NewObject<USceneComponent>(this, NAME_None, RF_Transient);
		Car->SetMobility(EComponentMobility::Movable);
		Car->SetupAttachment(RootComponent);
		Car->RegisterComponent();
		Car->SetRelativeLocation(FVector(-I * (CarLength + CarGap), 0.0, 0.0));
		Cars.Add(Car);

		FBerlinPieceSet& S = Sets.AddDefaulted_GetRef();
		S.Init(this, Car, true);
		for (const FBerlinPiece& P : CarPieces)
		{
			FBerlinPiece Piece = P;
			// The first car carries the driver's cab at the front; later cars mirror nothing, they are identical.
			S.Add(Piece);
		}
		S.MarkDirty();
	}
}

void AJourneyTrain::SetCarWorldTransform(int32 Car, const FTransform& World)
{
	if (Cars.IsValidIndex(Car) && Cars[Car])
	{
		Cars[Car]->SetWorldTransform(World, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

// ---------------------------------------------------------------------------------------------------------------
// ABerlinCrowd

namespace
{
	const TCHAR* ShirtColors[] = {
		TEXT("#c96f53"), TEXT("#4f6d8f"), TEXT("#d9b26f"), TEXT("#6f8f6a"), TEXT("#8d5a7a"), TEXT("#e6ddd0"),
		TEXT("#2e3440"), TEXT("#b0483f"), TEXT("#7c8fa6"), TEXT("#d98f4e"),
	};
	const TCHAR* PantsColors[] = { TEXT("#2f3542"), TEXT("#4a4e69"), TEXT("#6b5b4e"), TEXT("#3d5a80"), TEXT("#22223b") };
	const TCHAR* SkinColors[] = { TEXT("#f1c9a5"), TEXT("#d9a77e"), TEXT("#b07a52"), TEXT("#8a5a3c"), TEXT("#e8b892") };
}

ABerlinCrowd::ABerlinCrowd()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 1.f / 30.f;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

void ABerlinCrowd::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Spawn();
}

void ABerlinCrowd::BeginPlay()
{
	Super::BeginPlay();
	if (People.Num() != Count || Set.Num() == 0)
	{
		Spawn();
	}
}

void ABerlinCrowd::Spawn()
{
	Set.Clear();
	Set.Init(this, RootComponent, true);
	People.Reset();
	Rand.Initialize(Seed);

	for (int32 I = 0; I < Count; ++I)
	{
		FPerson P;
		P.Pos = FVector2D(Rand.FRandRange(-Extent.X, Extent.X), Rand.FRandRange(-Extent.Y, Extent.Y));
		const float Yaw = bUsePreferredYaw ? PreferredYaw + (Rand.FRand() < 0.5f ? 0.f : 180.f) + Rand.FRandRange(-12.f, 12.f)
		                                   : Rand.FRandRange(0.f, 360.f);
		P.Dir = FVector2D(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
		P.Speed = Rand.FRandRange(90.f, 150.f);
		P.Phase = Rand.FRandRange(0.f, 6.f);
		P.Height = Rand.FRandRange(0.9f, 1.08f) * Scale;
		P.bStanding = Rand.FRand() < 0.25f;
		P.Idle = 0.f;
		People.Add(P);

		const FLinearColor Shirt = BerlinStyle::Hex(ShirtColors[Rand.RandHelper(UE_ARRAY_COUNT(ShirtColors))]);
		const FLinearColor Pants = BerlinStyle::Hex(PantsColors[Rand.RandHelper(UE_ARRAY_COUNT(PantsColors))]);
		const FLinearColor Skin = BerlinStyle::Hex(SkinColors[Rand.RandHelper(UE_ARRAY_COUNT(SkinColors))]);

		// Four cubes (legs, arms), one cylinder (torso), one sphere (head): indices i*4+k, i, i.
		Set.Add(EBerlinShape::Cube, FTransform::Identity, Pants);
		Set.Add(EBerlinShape::Cube, FTransform::Identity, Pants);
		Set.Add(EBerlinShape::Cube, FTransform::Identity, Shirt);
		Set.Add(EBerlinShape::Cube, FTransform::Identity, Shirt);
		Set.Add(EBerlinShape::Cylinder, FTransform::Identity, Shirt);
		Set.Add(EBerlinShape::Sphere, FTransform::Identity, Skin, 0.f, 0.7f);
	}
	for (int32 I = 0; I < People.Num(); ++I)
	{
		Pose(I, true);
	}
	Set.MarkDirty();
}

void ABerlinCrowd::Pose(int32 Index, bool bInitial)
{
	const FPerson& P = People[Index];
	const float H = P.Height;
	const FRotator Facing(0.f, FMath::RadiansToDegrees(FMath::Atan2(P.Dir.Y, P.Dir.X)), 0.f);
	const FQuat Q = Facing.Quaternion();
	const FVector Base(P.Pos.X, P.Pos.Y, 0.0);
	const float Swing = P.bStanding ? 0.f : FMath::Sin(P.Phase) * 28.f;
	const float Bob = P.bStanding ? 0.f : FMath::Abs(FMath::Cos(P.Phase)) * 3.f * H;

	auto Local = [&](const FVector& Offset) { return Base + Q.RotateVector(Offset * H) + FVector(0, 0, Bob); };
	auto Limb = [&](const FVector& Hip, float Angle, const FVector& Size)
	{
		// Pivot at the hip/shoulder: rotate around Y, then move the box half its length down.
		const FQuat LimbQ = Q * FRotator(Angle, 0.f, 0.f).Quaternion();
		const FVector Center = Local(Hip) + LimbQ.RotateVector(FVector(0, 0, -Size.Z * 0.5f * H));
		return FTransform(LimbQ, Center, Size * H / 100.f);
	};

	Set.SetTransform(EBerlinShape::Cube, Index * 4 + 0, Limb(FVector(0, -9, 88), Swing, FVector(13, 13, 86)));
	Set.SetTransform(EBerlinShape::Cube, Index * 4 + 1, Limb(FVector(0, 9, 88), -Swing, FVector(13, 13, 86)));
	Set.SetTransform(EBerlinShape::Cube, Index * 4 + 2, Limb(FVector(0, -24, 146), -Swing * 0.8f, FVector(10, 10, 62)));
	Set.SetTransform(EBerlinShape::Cube, Index * 4 + 3, Limb(FVector(0, 24, 146), Swing * 0.8f, FVector(10, 10, 62)));
	Set.SetTransform(EBerlinShape::Cylinder, Index, FTransform(Q, Local(FVector(0, 0, 118)), FVector(0.4f, 0.32f, 0.62f) * H));
	Set.SetTransform(EBerlinShape::Sphere, Index, FTransform(Q, Local(FVector(0, 0, 166)), FVector(0.26f) * H));
}

void ABerlinCrowd::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (People.Num() == 0 || Set.Num() == 0)
	{
		return;
	}
	for (int32 I = 0; I < People.Num(); ++I)
	{
		FPerson& P = People[I];
		if (P.bStanding)
		{
			continue;
		}
		P.Pos += P.Dir * P.Speed * DeltaSeconds;
		P.Phase += DeltaSeconds * P.Speed / 22.f;
		if (FMath::Abs(P.Pos.X) > Extent.X)
		{
			P.Pos.X = FMath::Clamp(P.Pos.X, -Extent.X, Extent.X);
			P.Dir.X = -P.Dir.X;
		}
		if (FMath::Abs(P.Pos.Y) > Extent.Y)
		{
			P.Pos.Y = FMath::Clamp(P.Pos.Y, -Extent.Y, Extent.Y);
			P.Dir.Y = -P.Dir.Y;
		}
		Pose(I, false);
	}
	Set.MarkInstancesDirty();
}

// ---------------------------------------------------------------------------------------------------------------
// ASnowfall

ASnowfall::ASnowfall()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
}

void ASnowfall::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	FollowCamera();
}

void ASnowfall::FollowCamera()
{
	const UWorld* World = GetWorld();
	const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager || BoxSize.X <= 0.0 || BoxSize.Y <= 0.0 || BoxSize.Z <= 0.0)
	{
		return;
	}
	// The instances all sit together just in front of the lens, where nothing can cull them; the material draws
	// each flake where its own path through the world has taken it.
	const FVector Cam = PC->PlayerCameraManager->GetCameraLocation();
	SetActorLocation(Cam + PC->PlayerCameraManager->GetCameraRotation().Vector() * 60.0);
}

void ASnowfall::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Build();
}

void ASnowfall::BeginPlay()
{
	Super::BeginPlay();
	if (!Flakes || Flakes->GetInstanceCount() != Count)
	{
		Build();
	}
	FollowCamera();
}

void ASnowfall::Build()
{
	if (Flakes)
	{
		Flakes->DestroyComponent();
		Flakes = nullptr;
	}
	if (!FlakeMesh)
	{
		return;
	}
	Flakes = NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
	Flakes->SetStaticMesh(FlakeMesh);
	if (FlakeMaterial)
	{
		Flakes->SetMaterial(0, FlakeMaterial);
	}
	Flakes->SetMobility(EComponentMobility::Movable);
	Flakes->SetCastShadow(false);
	Flakes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Flakes->SetCanEverAffectNavigation(false);
	// The material moves the flakes anywhere around the camera, so the bounds must never cull them.
	Flakes->SetBoundsScale(4.f);
	Flakes->bNeverDistanceCull = true;
	Flakes->SetupAttachment(RootComponent);
	Flakes->RegisterComponent();

	FRandomStream R(Seed);
	TArray<FTransform> Transforms;
	Transforms.Reserve(Count);
	for (int32 I = 0; I < Count; ++I)
	{
		const FVector P(R.FRandRange(-2.f, 2.f), R.FRandRange(-2.f, 2.f), R.FRandRange(-2.f, 2.f));       // the material places it
		const float S = R.FRandRange(FlakeScale.X, FlakeScale.Y);
		Transforms.Add(FTransform(FRotator(R.FRandRange(0.f, 360.f), R.FRandRange(0.f, 360.f), 0.f), P, FVector(S)));
	}
	Flakes->AddInstances(Transforms, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ false);
}

AInstancedProps::AInstancedProps()
{
	PrimaryActorTick.bCanEverTick = false;
	Component = CreateDefaultSubobject<UHierarchicalInstancedStaticMeshComponent>(TEXT("Instances"));
	Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Component->SetMobility(EComponentMobility::Static);
	RootComponent = Component;
}

void AInstancedProps::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void AInstancedProps::Rebuild()
{
	Component->ClearInstances();
	Component->SetStaticMesh(Mesh);
	for (int32 I = 0; I < Materials.Num(); ++I)
	{
		if (Materials[I])
		{
			Component->SetMaterial(I, Materials[I]);
		}
	}
	Component->SetCastShadow(bCastShadow);
	if (CullDistance > 0.f)
	{
		Component->SetCullDistances(FMath::RoundToInt(CullDistance * 0.8f), FMath::RoundToInt(CullDistance));
	}
	Component->AddInstances(Instances, /*bShouldReturnIndices*/ false, /*bWorldSpace*/ false);
}

// ---------------------------------------------------------------------------------------------------------------
// AFerrisWheel

AFerrisWheel::AFerrisWheel()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	Wheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Wheel"));
	CabinsA = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CabinsA"));
	CabinsB = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CabinsB"));
	for (UStaticMeshComponent* C : {Wheel.Get(), static_cast<UStaticMeshComponent*>(CabinsA.Get()), static_cast<UStaticMeshComponent*>(CabinsB.Get())})
	{
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
	}
}

void AFerrisWheel::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void AFerrisWheel::BeginPlay()
{
	Super::BeginPlay();
	Rebuild();
}

void AFerrisWheel::Rebuild()
{
	Wheel->SetStaticMesh(WheelMesh);
	for (int32 I = 0; I < WheelMaterials.Num(); ++I)
	{
		if (WheelMaterials[I])
		{
			Wheel->SetMaterial(I, WheelMaterials[I]);
		}
	}
	UInstancedStaticMeshComponent* Sets[2] = {CabinsA, CabinsB};
	const TArray<TObjectPtr<UMaterialInterface>>* Mats[2] = {&CabinMaterialsA, &CabinMaterialsB};
	for (int32 S = 0; S < 2; ++S)
	{
		Sets[S]->ClearInstances();
		Sets[S]->SetStaticMesh(CabinMesh);
		for (int32 I = 0; I < Mats[S]->Num(); ++I)
		{
			if ((*Mats[S])[I])
			{
				Sets[S]->SetMaterial(I, (*Mats[S])[I]);
			}
		}
	}
	for (int32 I = 0; I < NumCabins; ++I)
	{
		Sets[I % 2]->AddInstance(FTransform::Identity, /*bWorldSpace*/ false);
	}
	Pose();
}

void AFerrisWheel::Pose()
{
	const FQuat Turn(FVector::XAxisVector, FMath::DegreesToRadians(Angle));
	Wheel->SetRelativeRotation(Turn);
	UInstancedStaticMeshComponent* Sets[2] = {CabinsA, CabinsB};
	for (int32 I = 0; I < NumCabins; ++I)
	{
		const float A = 2.f * PI * I / FMath::Max(NumCabins, 1);
		const FVector P = Turn.RotateVector(FVector(0.0, FMath::Cos(A) * Radius, FMath::Sin(A) * Radius));
		const int32 Index = I / 2;
		if (Index < Sets[I % 2]->GetInstanceCount())
		{
			Sets[I % 2]->UpdateInstanceTransform(Index, FTransform(P), /*bWorldSpace*/ false, /*bMarkRenderStateDirty*/ I >= NumCabins - 2,
				/*bTeleport*/ true);
		}
	}
}

void AFerrisWheel::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Wheel->WasRecentlyRendered(0.25f))                 // turn only while someone can see it
	{
		Angle = FMath::Fmod(Angle + DegreesPerSecond * DeltaSeconds, 360.f);
		Pose();
	}
}
