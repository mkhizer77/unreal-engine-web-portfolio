#include "BerlinKit.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonValue.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace BerlinStyle
{
	UStaticMesh* Mesh(EBerlinShape Shape)
	{
		static const TCHAR* Paths[] = {
			TEXT("/Engine/BasicShapes/Cube.Cube"),
			TEXT("/Engine/BasicShapes/Cylinder.Cylinder"),
			TEXT("/Engine/BasicShapes/Sphere.Sphere"),
			TEXT("/Engine/BasicShapes/Cone.Cone"),
			TEXT("/Engine/BasicShapes/Plane.Plane"),
		};
		static TStrongObjectPtr<UStaticMesh> Cache[UE_ARRAY_COUNT(Paths)];
		const int32 I = FMath::Clamp(static_cast<int32>(Shape), 0, static_cast<int32>(UE_ARRAY_COUNT(Paths)) - 1);
		if (!Cache[I].IsValid())
		{
			Cache[I].Reset(LoadObject<UStaticMesh>(nullptr, Paths[I]));
		}
		return Cache[I].Get();
	}

	UMaterialInterface* Material()
	{
		static TStrongObjectPtr<UMaterialInterface> Cache;
		if (!Cache.IsValid())
		{
			Cache.Reset(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Berlin/M_Berlin.M_Berlin")));
		}
		return Cache.Get();
	}

	FLinearColor Hex(const FString& InHex)
	{
		FString H = InHex;
		H.RemoveFromStart(TEXT("#"));
		return FLinearColor(FColor::FromHex(H));
	}
}

// ---------------------------------------------------------------------------------------------------------------

void FBerlinPieceSet::Init(AActor* InOwner, USceneComponent* InParent, bool bInCastShadow)
{
	Owner = InOwner;
	Parent = InParent;
	bCastShadow = bInCastShadow;
	ByShape.SetNum(static_cast<int32>(EBerlinShape::Count));
}

UInstancedStaticMeshComponent* FBerlinPieceSet::Get(EBerlinShape Shape)
{
	const int32 I = static_cast<int32>(Shape);
	if (ByShape.Num() <= I)
	{
		ByShape.SetNum(static_cast<int32>(EBerlinShape::Count));
	}
	if (ByShape[I])
	{
		return ByShape[I];
	}
	AActor* O = Owner.Get();
	USceneComponent* P = Parent.Get();
	if (!O || !P)
	{
		return nullptr;
	}
	UInstancedStaticMeshComponent* ISM = NewObject<UInstancedStaticMeshComponent>(O, NAME_None, RF_Transient);
	ISM->SetStaticMesh(BerlinStyle::Mesh(Shape));
	if (UMaterialInterface* M = BerlinStyle::Material())
	{
		ISM->SetMaterial(0, M);
	}
	ISM->NumCustomDataFloats = BerlinStyle::NumCustomData;
	ISM->SetCastShadow(bCastShadow);
	ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ISM->SetCanEverAffectNavigation(false);
	ISM->SetupAttachment(P);
	ISM->RegisterComponent();
	ByShape[I] = ISM;
	return ISM;
}

FTransform FBerlinPieceSet::PieceTransform(EBerlinShape Shape, const FVector& Location, const FRotator& Rotation, const FVector& Size)
{
	FVector Scale = Size / 100.0;
	if (Shape == EBerlinShape::Plane)
	{
		Scale.Z = 1.0;
	}
	return FTransform(Rotation, Location, Scale);
}

int32 FBerlinPieceSet::Add(const FBerlinPiece& Piece)
{
	return Add(Piece.Shape, PieceTransform(Piece.Shape, Piece.Location, Piece.Rotation, Piece.Size), Piece.Color, Piece.Emissive, Piece.Roughness);
}

int32 FBerlinPieceSet::Add(EBerlinShape Shape, const FTransform& Local, const FLinearColor& Color, float Emissive, float Roughness)
{
	UInstancedStaticMeshComponent* ISM = Get(Shape);
	if (!ISM)
	{
		return INDEX_NONE;
	}
	const int32 Index = ISM->AddInstance(Local, /*bWorldSpace*/ false);
	const float Data[BerlinStyle::NumCustomData] = { Color.R, Color.G, Color.B, Roughness, Emissive };
	ISM->SetCustomData(Index, MakeArrayView(Data, BerlinStyle::NumCustomData), /*bMarkRenderStateDirty*/ false);
	return Index;
}

void FBerlinPieceSet::SetTransform(EBerlinShape Shape, int32 Index, const FTransform& Local)
{
	const int32 I = static_cast<int32>(Shape);
	if (ByShape.IsValidIndex(I) && ByShape[I])
	{
		ByShape[I]->UpdateInstanceTransform(Index, Local, /*bWorldSpace*/ false, /*bMarkRenderStateDirty*/ false, /*bTeleport*/ true);
	}
}

void FBerlinPieceSet::SetEmissive(EBerlinShape Shape, int32 Index, const FLinearColor& Color, float Emissive, float Roughness)
{
	const int32 I = static_cast<int32>(Shape);
	if (ByShape.IsValidIndex(I) && ByShape[I])
	{
		const float Data[BerlinStyle::NumCustomData] = { Color.R, Color.G, Color.B, Roughness, Emissive };
		ByShape[I]->SetCustomData(Index, MakeArrayView(Data, BerlinStyle::NumCustomData), /*bMarkRenderStateDirty*/ false);
	}
}

void FBerlinPieceSet::MarkDirty()
{
	for (UInstancedStaticMeshComponent* ISM : ByShape)
	{
		if (ISM)
		{
			ISM->MarkRenderStateDirty();
		}
	}
}

void FBerlinPieceSet::MarkInstancesDirty()
{
	for (UInstancedStaticMeshComponent* ISM : ByShape)
	{
		if (ISM)
		{
			ISM->MarkRenderInstancesDirty();
		}
	}
}

void FBerlinPieceSet::Clear()
{
	for (UInstancedStaticMeshComponent* ISM : ByShape)
	{
		if (ISM)
		{
			ISM->DestroyComponent();
		}
	}
	ByShape.Reset();
	ByShape.SetNum(static_cast<int32>(EBerlinShape::Count));
}

int32 FBerlinPieceSet::Num() const
{
	int32 N = 0;
	for (const UInstancedStaticMeshComponent* ISM : ByShape)
	{
		N += ISM ? ISM->GetInstanceCount() : 0;
	}
	return N;
}

// ---------------------------------------------------------------------------------------------------------------

ABerlinKit::ABerlinKit()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);
}

void ABerlinKit::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void ABerlinKit::BeginPlay()
{
	Super::BeginPlay();
	if (Set.Num() != Pieces.Num())
	{
		Rebuild();
	}
}

void ABerlinKit::Rebuild()
{
	Set.Clear();
	Set.Init(this, RootComponent, bCastShadow);
	for (const FBerlinPiece& P : Pieces)
	{
		Set.Add(P);
	}
	Set.MarkDirty();
}

bool ABerlinKit::ParsePiecesJson(const FString& Json, TArray<FBerlinPiece>& Out)
{
	TArray<TSharedPtr<FJsonValue>> Rows;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Json);
	if (!FJsonSerializer::Deserialize(Reader, Rows))
	{
		return false;
	}
	Out.Reset(Rows.Num());
	for (const TSharedPtr<FJsonValue>& RowValue : Rows)
	{
		const TArray<TSharedPtr<FJsonValue>>& R = RowValue->AsArray();
		if (R.Num() < 11)
		{
			continue;
		}
		FBerlinPiece P;
		P.Shape = static_cast<EBerlinShape>(FMath::Clamp(static_cast<int32>(R[0]->AsNumber()), 0, static_cast<int32>(EBerlinShape::Count) - 1));
		P.Location = FVector(R[1]->AsNumber(), R[2]->AsNumber(), R[3]->AsNumber());
		P.Rotation = FRotator(R[4]->AsNumber(), R[5]->AsNumber(), R[6]->AsNumber());
		P.Size = FVector(R[7]->AsNumber(), R[8]->AsNumber(), R[9]->AsNumber());
		P.Color = BerlinStyle::Hex(R[10]->AsString());
		P.Roughness = R.Num() > 11 ? static_cast<float>(R[11]->AsNumber()) : 0.85f;
		P.Emissive = R.Num() > 12 ? static_cast<float>(R[12]->AsNumber()) : 0.f;
		Out.Add(P);
	}
	return true;
}

bool ABerlinKit::LoadPiecesFromJson(const FString& FilePath)
{
	FString Json;
	if (!FFileHelper::LoadFileToString(Json, *FilePath))
	{
		return false;
	}
	TArray<FBerlinPiece> Loaded;
	if (!ParsePiecesJson(Json, Loaded))
	{
		return false;
	}
	Modify();
	Pieces = MoveTemp(Loaded);
	Rebuild();
	return true;
}
