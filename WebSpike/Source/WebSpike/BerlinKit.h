#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BerlinKit.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;

/** The primitive shapes every piece of the Berlin scene is made from (engine BasicShapes, 100 cm). */
UENUM(BlueprintType)
enum class EBerlinShape : uint8
{
	Cube,
	Cylinder,
	Sphere,
	Cone,
	Plane,
	Count UMETA(Hidden)
};

namespace BerlinStyle
{
	/** Engine basic shape mesh for a shape. */
	WEBSPIKE_API UStaticMesh* Mesh(EBerlinShape Shape);
	/** The single stylised material: per-instance custom data 0-2 colour, 3 roughness, 4 emissive. */
	WEBSPIKE_API UMaterialInterface* Material();
	/** sRGB hex ("#e8b4a8" or "e8b4a8") to linear colour. */
	WEBSPIKE_API FLinearColor Hex(const FString& InHex);

	constexpr int32 NumCustomData = 5;
}

/** One instanced piece: shape, transform in the owner's space, colour and surface. */
USTRUCT(BlueprintType)
struct WEBSPIKE_API FBerlinPiece
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	EBerlinShape Shape = EBerlinShape::Cube;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	FVector Location = FVector::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	FRotator Rotation = FRotator::ZeroRotator;

	/** Size in centimetres (the basic shapes are 100 cm, so this is scale * 100). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	FVector Size = FVector(100.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	FLinearColor Color = FLinearColor::White;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	float Roughness = 0.85f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	float Emissive = 0.f;
};

/** A set of instanced static mesh components, one per shape, under a parent component. */
USTRUCT()
struct WEBSPIKE_API FBerlinPieceSet
{
	GENERATED_BODY()

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> ByShape;

	TWeakObjectPtr<AActor> Owner;
	TWeakObjectPtr<USceneComponent> Parent;
	bool bCastShadow = true;

	void Init(AActor* InOwner, USceneComponent* InParent, bool bInCastShadow = true);
	int32 Add(const FBerlinPiece& Piece);
	int32 Add(EBerlinShape Shape, const FTransform& Local, const FLinearColor& Color, float Emissive = 0.f, float Roughness = 0.85f);
	void SetTransform(EBerlinShape Shape, int32 Index, const FTransform& Local);
	void SetEmissive(EBerlinShape Shape, int32 Index, const FLinearColor& Color, float Emissive, float Roughness = 0.85f);
	void MarkDirty();
	/** Cheap per-frame refresh after SetTransform/SetEmissive. */
	void MarkInstancesDirty();
	void Clear();
	int32 Num() const;

	static FTransform PieceTransform(EBerlinShape Shape, const FVector& Location, const FRotator& Rotation, const FVector& Size);

private:
	UInstancedStaticMeshComponent* Get(EBerlinShape Shape);
};

/**
 * A static group of primitive pieces. The level-building Python script fills Pieces (or loads them from a
 * JSON file) and the kit draws them with one instanced mesh per shape, so a whole street is a few draw calls.
 */
UCLASS()
class WEBSPIKE_API ABerlinKit : public AActor
{
	GENERATED_BODY()

public:
	ABerlinKit();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	TArray<FBerlinPiece> Pieces;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Berlin")
	bool bCastShadow = true;

	/** Replaces Pieces with the contents of a JSON file: [[shape, x,y,z, pitch,yaw,roll, sx,sy,sz, "hex", rough, emissive], ...]. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Berlin")
	bool LoadPiecesFromJson(const FString& FilePath);

	UFUNCTION(BlueprintCallable, Category = "Berlin")
	void Rebuild();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

	static bool ParsePiecesJson(const FString& Json, TArray<FBerlinPiece>& Out);

protected:
	UPROPERTY(Transient)
	FBerlinPieceSet Set;
};
