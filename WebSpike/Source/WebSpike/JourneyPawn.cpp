#include "JourneyPawn.h"

#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PointLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SpotLight.h"
#include "Components/LightComponent.h"
#include "Misc/App.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateNoResource.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "JourneyAvatar.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "HAL/PlatformProcess.h"
#include "Engine/Texture2D.h"
#if PLATFORM_WASM
#include <emscripten/emscripten.h>
#include <emscripten/threading.h>
#endif
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElements.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "UnrealClient.h"
#include "Misc/Paths.h"
#include "Kismet/KismetSystemLibrary.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#include "TextureCompiler.h"
#include "AssetCompilingManager.h"
#endif

namespace
{
	// The overlay's colours: the evening's own. Hot pink running to orange is the accent (the same pair the titles
	// standing in the world are painted in), teal is for second-rank facts, and everything sits on violet-black.
	const FLinearColor White = FLinearColor(FColor(0xFF, 0xFF, 0xFF));
	const FLinearColor Pink = FLinearColor(FColor(0xFF, 0x2E, 0x88));
	const FLinearColor Orange = FLinearColor(FColor(0xFF, 0x9A, 0x3D));
	const FLinearColor Violet = FLinearColor(FColor(0x6A, 0x2B, 0xE0));
	const FLinearColor Aqua = FLinearColor(FColor(0x4A, 0xEA, 0xDC));
	const FLinearColor Ink = FLinearColor(FColor(0x0C, 0x0A, 0x14));
	const FLinearColor Soft = FLinearColor(0.f, 0.f, 0.f, 0.55f);

	const int32 MaxRows = 6;
	const int32 MaxLinks = 4;

	FLinearColor WithAlpha(const FLinearColor& C, float A)
	{
		return FLinearColor(C.R, C.G, C.B, A);
	}

	/** Roboto in one of Slate's weights; Spacing is letter spacing in thousandths of an em. */
	FSlateFontInfo Face(const TCHAR* Weight, float Size, int32 Spacing = 0)
	{
		FSlateFontInfo F = FCoreStyle::GetDefaultFontStyle(Weight, Size);
		F.LetterSpacing = Spacing;
		return F;
	}

	/** Type that has to hold on any background: a thin dark line round every letter. */
	FSlateFontInfo Display(const TCHAR* Weight, float Size, int32 Outline, int32 Spacing = 0)
	{
		FSlateFontInfo F = Face(Weight, Size, Spacing);
		F.OutlineSettings = FFontOutlineSettings(Outline, Ink);
		return F;
	}

	// Slabs are square-cornered and unframed, as on a pause menu; only the phone and what is on it are rounded.
	const FSlateBrush* PanelBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor(0.010f, 0.007f, 0.022f, 0.90f), 0.f);
		return &Brush;
	}

	const FSlateBrush* ChipBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor(0.010f, 0.007f, 0.022f, 0.80f), 2.f);
		return &Brush;
	}

	const FSlateBrush* KeyBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor(FColor(0xF6, 0xF4, 0xFA)), 3.f);
		return &Brush;
	}

	const FSlateBrush* GhostBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor(1.f, 1.f, 1.f, 0.06f), 2.f, FLinearColor(1.f, 1.f, 1.f, 0.85f), 1.5f);
		return &Brush;
	}

	const FSlateBrush* TagBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor(0.f, 0.f, 0.f, 0.f), 2.f, Aqua, 1.5f);
		return &Brush;
	}

	const FSlateBrush* SwatchBrush()
	{
		static const FSlateRoundedBoxBrush Brush(FLinearColor::White, 0.f);
		return &Brush;
	}



	const FSlateBrush* SolidBrush()
	{
		static const FSlateColorBrush Brush(FLinearColor::White);
		return &Brush;
	}

	/** A mouse in outline whose wheel rolls downward over and over: scroll. */
	class SScrollMouse : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SScrollMouse) {}
		SLATE_END_ARGS()

		void Construct(const FArguments&) {}

		virtual FVector2D ComputeDesiredSize(float) const override
		{
			return FVector2D(18.0, 28.0);
		}

		virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Culling, FSlateWindowElementList& Out,
			int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override
		{
			// The outline's colour is the brush's own, so the widget's opacity goes into the brush.
			const float Alpha = Style.GetColorAndOpacityTint().A;
			const FSlateRoundedBoxBrush Body(FLinearColor(1.f, 1.f, 1.f, 0.f), 9.f, FLinearColor(1.f, 1.f, 1.f, Alpha), 2.f);
			const FSlateRoundedBoxBrush Wheel(FLinearColor::White, 1.5f);
			FSlateDrawElement::MakeBox(Out, Layer, Geometry.ToPaintGeometry(FVector2f(18.f, 28.f), FSlateLayoutTransform(FVector2f(0.f, 0.f))), &Body,
				ESlateDrawEffect::None, FLinearColor(1.f, 1.f, 1.f, Alpha));
			// The wheel: starts under the top, rolls down and fades, then again.
			const float U = FMath::Frac(float(FSlateApplication::Get().GetCurrentTime() / 1.5));
			const float Roll = U < 0.7f ? U / 0.7f : 1.f;
			const float Eased = 1.f - (1.f - Roll) * (1.f - Roll);
			FSlateDrawElement::MakeBox(Out, Layer + 1, Geometry.ToPaintGeometry(FVector2f(3.f, 6.f), FSlateLayoutTransform(FVector2f(7.5f, 5.f + 9.f * Eased))),
				&Wheel, ESlateDrawEffect::None, FLinearColor(1.f, 1.f, 1.f, (1.f - Eased * Eased) * Alpha));
			return Layer + 1;
		}
	};

	/** A run of colour from one to another: left to right, or top to bottom. The overlay's accent, pink to orange. */
	class SSunset : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SSunset) : _From(Pink), _To(Orange), _Down(false), _Radius(0.f) {}
			SLATE_ARGUMENT(FLinearColor, From)
			SLATE_ARGUMENT(FLinearColor, To)
			SLATE_ARGUMENT(bool, Down)
			SLATE_ARGUMENT(float, Radius)
		SLATE_END_ARGS()

		void Construct(const FArguments& Args)
		{
			From = Args._From;
			To = Args._To;
			bDown = Args._Down;
			Radius = Args._Radius;
		}

		virtual FVector2D ComputeDesiredSize(float) const override
		{
			return FVector2D(1.0, 1.0);
		}

		virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Culling, FSlateWindowElementList& Out,
			int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override
		{
			const float Alpha = Style.GetColorAndOpacityTint().A;
			const FVector2D Size(Geometry.GetLocalSize());
			TArray<FSlateGradientStop> Stops;
			Stops.Add(FSlateGradientStop(FVector2D::ZeroVector, WithAlpha(From, From.A * Alpha)));
			Stops.Add(FSlateGradientStop(Size, WithAlpha(To, To.A * Alpha)));
			FSlateDrawElement::MakeGradient(Out, Layer, Geometry.ToPaintGeometry(), Stops, bDown ? Orient_Horizontal : Orient_Vertical,
				ESlateDrawEffect::None, FVector4f(Radius * Geometry.Scale));
			return Layer;
		}

	private:
		FLinearColor From, To;
		bool bDown = false;
		float Radius = 0.f;
	};

	bool IsClean();

	float SmoothStep01(float X)
	{
		X = FMath::Clamp(X, 0.f, 1.f);
		return X * X * (3.f - 2.f * X);
	}

	/**
	 * The 2D layer, dressed like an open-world game's HUD, with nothing in the corners.
	 *
	 *  - Top centre, over the opening view only: the name and the roles, as a plain title card.
	 *  - Bottom centre, at a stop: its counter, its name in yellow outlined capitals, one line, and the prompt
	 *    "Tap or press E for details". Where the stop's title stands in the world, it is not repeated here.
	 *  - In the stop's place, when asked for: a pause-menu panel. Its tabs are the journey's chapters, the current one lit;
	 *    under them the stop's details (who, text, a list with labels, a tag and the project's colours).
	 *  - Bottom right, at the last stop: the ways to get in touch, a slab each, under a slanted heading.
	 *  - Top centre, for a moment on entering a chapter: a short line of its own and its headline on a slanted band.
	 *  - Top left, once the journey is under way: "Menu" and the music switch. The menu is a bar of the chapters;
	 *    choosing one takes the camera to its first stop (so do the panel's tabs), and while the bar is open the
	 *    menu button reads "Home" and goes back to the opening view.
	 *
	 * The overlay takes no part in Slate's hit testing (the view keeps all mouse, wheel and touch input, as the
	 * journey needs); the pawn passes clicks to Click(), which finds the prompt or button under them.
	 */
	class SJourneyOverlay : public SCompoundWidget
	{
	public:
		SLATE_BEGIN_ARGS(SJourneyOverlay) {}
		SLATE_END_ARGS()

		void Construct(const FArguments&, AJourneyPawn* InPawn)
		{
			Pawn = InPawn;
			const AJourneyPath* Path = InPawn->GetPath();

			TSharedRef<SHorizontalBox> TabRow = SNew(SHorizontalBox);
			const int32 NumChapters = Path ? Path->Chapters.Num() : 0;
			for (int32 I = 0; I < NumChapters; ++I)
			{
				TSharedPtr<SBorder> Tab;
				TSharedPtr<STextBlock> Name;
				TabRow->AddSlot().FillWidth(1.f).Padding(I == 0 ? 0.f : 2.f, 0.f, 0.f, 0.f)
				[
					SAssignNew(Tab, SBorder).BorderImage(SolidBrush()).Padding(FMargin(4, 9, 4, 9)).HAlign(HAlign_Center)
					[
						SAssignNew(Name, STextBlock).Text(FText::FromString(Path->Chapters[I].Name.ToUpper())).Font(Face(TEXT("BoldCondensed"), 13, 90))
					]
				];
				Tabs.Add(Tab);
				TabNames.Add(Name);
			}

			// The menu's bar: the chapters again, one under the other; a pink mark stands by the one the camera is in.
			TSharedRef<SVerticalBox> BarBox = SNew(SVerticalBox);
			for (int32 I = 0; I < NumChapters; ++I)
			{
				TSharedPtr<SBorder> Item;
				TSharedPtr<STextBlock> Name;
				TSharedPtr<SImage> Mark;
				BarBox->AddSlot().AutoHeight().Padding(0, I == 0 ? 0 : 2, 0, 0)
				[
					SAssignNew(Item, SBorder).BorderImage(SolidBrush()).Padding(0.f)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SBox).WidthOverride(5.f)
							[
								SAssignNew(Mark, SImage).Image(SolidBrush())
							]
						]
						+ SHorizontalBox::Slot().FillWidth(1.f).Padding(14, 10, 16, 10)
						[
							SAssignNew(Name, STextBlock).Text(FText::FromString(Path->Chapters[I].Name.ToUpper())).Font(Face(TEXT("BoldCondensed"), 16, 90))
						]
					]
				];
				BarItems.Add(Item);
				BarNames.Add(Name);
				BarMarks.Add(Mark);
			}

			TSharedRef<SHorizontalBox> Palette = SNew(SHorizontalBox);
			for (TSharedPtr<SBorder>& Swatch : Swatches)
			{
				Palette->AddSlot().AutoWidth().Padding(0, 0, 3, 0)
				[
					SNew(SBox).WidthOverride(26.f).HeightOverride(10.f)
					[
						SAssignNew(Swatch, SBorder).BorderImage(SwatchBrush()).Padding(0.f)
					]
				];
			}
			PaletteRow = Palette;

			TSharedRef<SVerticalBox> RowBox = SNew(SVerticalBox);
			for (int32 I = 0; I < MaxRows; ++I)
			{
				RowBox->AddSlot().AutoHeight().Padding(0, I == 0 ? 0 : 10, 0, 0)
				[
					SAssignNew(Rows[I], SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth()
					[
						SNew(SBox).WidthOverride(104.f)
						[
							SAssignNew(RowLabels[I], STextBlock).Font(Face(TEXT("BoldCondensed"), 14, 40)).ColorAndOpacity(Orange)
						]
					]
					+ SHorizontalBox::Slot().FillWidth(1.f)
					[
						SAssignNew(RowTexts[I], STextBlock).Font(Face(TEXT("Regular"), 12)).ColorAndOpacity(WithAlpha(White, 0.94f))
						.LineHeightPercentage(1.25f).WrapTextAt(404.f)
					]
				];
			}

			// The ways to get in touch: one slab each, with a bar of the accent, what it is in capitals, where it leads
			// in small type under that, and the arrow of a link on a pink key.
			TSharedRef<SVerticalBox> Contacts = SNew(SVerticalBox);
			for (int32 I = 0; I < MaxLinks; ++I)
			{
				Contacts->AddSlot().AutoHeight().Padding(0, I == 0 ? 0 : 3, 0, 0)
				[
					SAssignNew(Links[I], SBorder).BorderImage(PanelBrush()).Padding(0.f)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SBox).WidthOverride(5.f)
							[
								SNew(SSunset).Down(true)
							]
						]
						+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(16, 9, 10, 10)
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight()
							[
								SAssignNew(LinkTexts[I], STextBlock).Font(Face(TEXT("BoldCondensed"), 17, 140)).ColorAndOpacity(White)
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)
							[
								SAssignNew(LinkNotes[I], STextBlock).Font(Face(TEXT("Regular"), 11, 20)).ColorAndOpacity(WithAlpha(White, 0.66f))
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
						[
							SNew(SBox).WidthOverride(28.f).HeightOverride(28.f)
							[
								SNew(SBorder).BorderImage(SolidBrush()).BorderBackgroundColor(Pink).Padding(0.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
								[
									SNew(STextBlock).Text(FText::FromString(TEXT("↗"))).Font(Face(TEXT("Black"), 13)).ColorAndOpacity(Ink)
								]
							]
						]
					]
				];
			}

			// What he is, and what he works in: the header's first role, and the rest.
			FString RoleLead, RoleRest;
			const FString Roles = InPawn->GetHeaderRole().ToString();
			if (!Roles.Split(TEXT(" | "), &RoleLead, &RoleRest))
			{
				RoleLead = Roles;
			}
			TArray<FString> Skills;
			RoleRest.ParseIntoArray(Skills, TEXT(" | "));
			TSharedRef<SHorizontalBox> SkillRow = SNew(SHorizontalBox);
			for (int32 I = 0; I < Skills.Num(); ++I)
			{
				if (I > 0)
				{
					SkillRow->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(13, 0, 13, 0)
					[
						SNew(STextBlock).Text(FText::FromString(TEXT("/"))).Font(Face(TEXT("BlackItalic"), 15)).ColorAndOpacity(Pink)
					];
				}
				SkillRow->AddSlot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(STextBlock).Text(FText::FromString(Skills[I].ToUpper())).Font(Face(TEXT("BoldCondensedItalic"), 15, 200)).ColorAndOpacity(White)
				];
			}

			// A key of the keyboard, as the prompts show it.
			auto Key = [](const TCHAR* Letter, float Size)
			{
				return SNew(SBorder).BorderImage(KeyBrush()).Padding(FMargin(Size * 0.68f, 1, Size * 0.68f, 2))
				[
					SNew(STextBlock).Text(FText::FromString(Letter)).Font(Face(TEXT("Black"), Size)).ColorAndOpacity(Ink)
				];
			};

			ChildSlot
			[
				SNew(SOverlay)
				.Visibility(EVisibility::HitTestInvisible)

				// Name and roles, top centre, over the opening view: the name in the journey's own slanted capitals with
				// their pink shadow; under it one lockup of two slanted bands, what he is on the accent and what he works
				// in on the dark, a pink stroke between each.
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 30, 0, 0)
				[
					SAssignNew(Header, SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[
						SNew(STextBlock)
						.Text(InPawn->GetHeaderName().ToUpper())
						.Font(Display(TEXT("BlackItalic"), 58, 2, 60))
						.ColorAndOpacity(White)
						.ShadowOffset(FVector2D(5, 5))
						.ShadowColorAndOpacity(Pink)
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
					[
						SNew(SOverlay)
						+ SOverlay::Slot().Padding(FMargin(4, 4, -4, -4))
						[
							SAssignNew(RoleShade, SImage).Image(SolidBrush()).ColorAndOpacity(WithAlpha(Ink, 0.85f))
						]
						+ SOverlay::Slot()
						[
							SAssignNew(RoleBand, SSunset)
						]
						+ SOverlay::Slot().Padding(FMargin(26, 5, 28, 6))
						[
							SNew(STextBlock).Text(FText::FromString(RoleLead.ToUpper())).Font(Face(TEXT("BoldCondensedItalic"), 22, 180)).ColorAndOpacity(Ink)
						]
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 5, 0, 0)
					[
						SNew(SOverlay)
						+ SOverlay::Slot()
						[
							SAssignNew(SkillBand, SImage).Image(SolidBrush()).ColorAndOpacity(FLinearColor(0.010f, 0.007f, 0.022f, 0.86f))
						]
						+ SOverlay::Slot().Padding(FMargin(22, 6, 22, 7))
						[
							SkillRow
						]
					]
				]

				// The hint: at the start, and again when the greeting at the gate is over. A mouse whose wheel rolls, and
				// what the wheel does.
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 30)
				[
					SAssignNew(Hint, SBorder).BorderImage(ChipBrush()).Padding(FMargin(14, 8, 18, 8))
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(SScrollMouse)
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(12, 0, 0, 0)
						[
							SNew(STextBlock)
							.Text(FText::FromString(TEXT("SCROLL TO MOVE FORWARD")))
							.Font(Face(TEXT("BoldCondensed"), 14, 220))
							.ColorAndOpacity(White)
						]
					]
				]

				// The stop, bottom centre.
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)
				[
					SAssignNew(Stop, SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[
						SAssignNew(Kicker, STextBlock).Font(Display(TEXT("BoldCondensed"), 14, 1, 220)).ColorAndOpacity(White)
						.ShadowOffset(FVector2D(0, 2)).ShadowColorAndOpacity(Soft)
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 2, 0, 0)
					[
						// White slanted capitals with their own pink shadow set hard behind them.
						SAssignNew(Title, STextBlock).Font(Display(TEXT("BlackItalic"), 44, 2, 20)).ColorAndOpacity(White)
						.ShadowOffset(FVector2D(4, 4)).ShadowColorAndOpacity(Pink)
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
					[
						SAssignNew(Summary, STextBlock).Font(Display(TEXT("Medium"), 17, 1)).ColorAndOpacity(White)
						.ShadowOffset(FVector2D(0, 2)).ShadowColorAndOpacity(Soft)
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 12, 0, 0)
					[
						// The prompt, on a slab of its own so it reads over snow as over night.
						SAssignNew(Prompt, SBorder).BorderImage(ChipBrush()).Padding(FMargin(12, 6, 14, 7))
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
							[
								Key(TEXT("E"), 12.f)
							]
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10, 0, 0, 0)
							[
								SNew(STextBlock).Text(FText::FromString(TEXT("DETAILS"))).Font(Face(TEXT("BoldCondensed"), 14, 120)).ColorAndOpacity(White)
							]
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(10, 0, 0, 0)
							[
								SNew(STextBlock).Text(FText::FromString(TEXT("or tap here"))).Font(Face(TEXT("Regular"), 12)).ColorAndOpacity(WithAlpha(White, 0.6f))
							]
						]
					]
				]

				// The view dims a little behind the details.
				+ SOverlay::Slot()
				[
					SAssignNew(Scrim, SImage).Image(SolidBrush()).ColorAndOpacity(FLinearColor(0.012f, 0.f, 0.03f, 1.f))
				]

				// The details, as a pause menu: the chapters as tabs, a line of the accent under them, then the page.
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(0, 0, 0, 40)
				[
					SAssignNew(Panel, SBox).WidthOverride(600.f)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight()
						[
							TabRow
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SBox).HeightOverride(3.f)
							[
								SNew(SSunset)
							]
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
						SNew(SBorder).BorderImage(PanelBrush()).Padding(FMargin(14, 14, 14, 14))
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight()
							[
								// The cover: the project's picture across the panel, 16:9.
								SAssignNew(CoverBox, SBox).HeightOverride(322.f)
								[
									SAssignNew(Cover, SImage)
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 12, 10, 0)
							[
								SAssignNew(PanelKicker, STextBlock).Font(Face(TEXT("BoldCondensed"), 13, 160)).ColorAndOpacity(Pink)
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 2, 10, 0)
							[
								SAssignNew(PanelTitle, STextBlock).Font(Face(TEXT("BlackItalic"), 30, 10)).ColorAndOpacity(White).WrapTextAt(540.f)
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 5, 10, 0)
							[
								SAssignNew(MetaRow, SBox)
								[
									SAssignNew(Meta, STextBlock).Font(Face(TEXT("BoldCondensed"), 14, 40)).ColorAndOpacity(Aqua).WrapTextAt(540.f)
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 12, 10, 0)
							[
								SNew(SBox).HeightOverride(1.f)
								[
									SNew(SImage).Image(SolidBrush()).ColorAndOpacity(WithAlpha(White, 0.16f))
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 14, 10, 0)
							[
								SAssignNew(Body, STextBlock).Font(Face(TEXT("Regular"), 14)).ColorAndOpacity(WithAlpha(White, 0.94f))
								.LineHeightPercentage(1.3f).WrapTextAt(540.f)
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 4, 10, 0)
							[
								RowBox
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 16, 10, 0)
							[
								SAssignNew(FootRow, SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 14, 0)
								[
									SAssignNew(TagBox, SBorder).BorderImage(TagBrush()).Padding(FMargin(9, 3, 9, 4))
									[
										SAssignNew(Tag, STextBlock).Font(Face(TEXT("BoldCondensed"), 13, 80)).ColorAndOpacity(Aqua)
									]
								]
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
								[
									Palette
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 16, 10, 0)
							[
								// What can be done here: watch the video, open the project's page, turn to another of the stop's pages.
								SAssignNew(ActionRow, SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
								[
									SAssignNew(VideoButton, SOverlay)
									+ SOverlay::Slot()
									[
										SNew(SSunset).Radius(2.f)
									]
									+ SOverlay::Slot().Padding(FMargin(14, 7, 16, 8))
									[
										SNew(STextBlock).Text(FText::FromString(TEXT("▶  WATCH VIDEO"))).Font(Face(TEXT("BoldCondensed"), 14, 90)).ColorAndOpacity(Ink)
									]
								]
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
								[
									SAssignNew(PageButton, SBorder).BorderImage(GhostBrush()).Padding(FMargin(14, 7, 16, 8))
									[
										SAssignNew(PageButtonText, STextBlock).Font(Face(TEXT("BoldCondensed"), 14, 90)).ColorAndOpacity(White)
									]
								]
								+ SHorizontalBox::Slot().FillWidth(1.f)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
								[
									SAssignNew(Pager, SHorizontalBox)
									+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
									[
										SAssignNew(PrevButton, SBorder).BorderImage(KeyBrush()).Padding(FMargin(11, 5, 11, 6))
										[
											SNew(STextBlock).Text(FText::FromString(TEXT("◀"))).Font(Face(TEXT("Bold"), 12)).ColorAndOpacity(Ink)
										]
									]
									+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(12, 0, 12, 0)
									[
										SAssignNew(PageText, STextBlock).Font(Face(TEXT("BoldCondensed"), 15, 60)).ColorAndOpacity(White)
									]
									+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
									[
										SAssignNew(NextButton, SBorder).BorderImage(KeyBrush()).Padding(FMargin(11, 5, 11, 6))
										[
											SNew(STextBlock).Text(FText::FromString(TEXT("▶"))).Font(Face(TEXT("Bold"), 12)).ColorAndOpacity(Ink)
										]
									]
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(10, 16, 10, 0).HAlign(HAlign_Right)
							[
								SAssignNew(Back, SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 9, 0)
								[
									Key(TEXT("E"), 12.f)
								]
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
								[
									SNew(STextBlock).Text(FText::FromString(TEXT("BACK"))).Font(Face(TEXT("BoldCondensed"), 14, 120)).ColorAndOpacity(White)
								]
							]
						]
						]
					]
				]

				// The ways to get in touch, at the last stop: a slanted band of the accent for a heading, and under it
				// the slabs, down the right-hand side.
				+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0, 0, 56, 64)
				[
					SAssignNew(Phone, SBox).WidthOverride(330.f)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(8, 0, 0, 12)
						[
							SNew(SOverlay)
							+ SOverlay::Slot().Padding(FMargin(4, 4, -4, -4))
							[
								SAssignNew(ContactShade, SImage).Image(SolidBrush()).ColorAndOpacity(WithAlpha(Ink, 0.85f))
							]
							+ SOverlay::Slot()
							[
								SAssignNew(ContactBand, SSunset)
							]
							+ SOverlay::Slot().Padding(FMargin(20, 4, 22, 5))
							[
								SNew(STextBlock).Text(FText::FromString(TEXT("REACH ME"))).Font(Face(TEXT("BlackItalic"), 20, 80)).ColorAndOpacity(Ink)
							]
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							Contacts
						]
					]
				]
				// The heads-up on entering a chapter: its name on a slanted band of the accent, for a moment.
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 72, 0, 0)
				[
					SAssignNew(Announce, SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
					[
						SAssignNew(AnnounceLead, STextBlock).Font(Display(TEXT("BoldCondensed"), 15, 1, 320)).ColorAndOpacity(White)
						.ShadowOffset(FVector2D(0, 2)).ShadowColorAndOpacity(Soft)
					]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 8, 0, 0)
					[
						SNew(SOverlay)
						+ SOverlay::Slot().Padding(FMargin(5, 5, -5, -5))
						[
							SAssignNew(BandShade, SImage).Image(SolidBrush()).ColorAndOpacity(WithAlpha(Ink, 0.85f))
						]
						+ SOverlay::Slot()
						[
							SAssignNew(Band, SSunset)
						]
						+ SOverlay::Slot().Padding(FMargin(34, 3, 38, 5))
						[
							SAssignNew(AnnounceName, STextBlock).Font(Face(TEXT("BlackItalic"), 46, 30)).ColorAndOpacity(White)
							.ShadowOffset(FVector2D(0, 2)).ShadowColorAndOpacity(WithAlpha(Ink, 0.3f))
						]
					]
				]

				// Top left: the menu button (the way home while the menu is open), music, and the menu's bar under them.
				+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(28, 24, 0, 0)
				[
					SAssignNew(Corner, SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SAssignNew(MenuButton, SBorder).BorderImage(ChipBrush()).Padding(FMargin(15, 9, 15, 10))
							[
								SAssignNew(MenuText, STextBlock).Font(Face(TEXT("BoldCondensed"), 15, 120)).ColorAndOpacity(White)
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
						[
							SAssignNew(MusicButton, SBorder).BorderImage(ChipBrush()).Padding(FMargin(15, 9, 15, 10))
							[
								SAssignNew(MusicText, STextBlock).Font(Face(TEXT("BoldCondensed"), 15, 120))
							]
						]
						// The look: the light, the sky and the grade together; a press goes on to the next of them.
						+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
						[
							SAssignNew(LookButton, SBorder).BorderImage(ChipBrush()).Padding(FMargin(15, 9, 15, 10))
							.Visibility(FParse::Param(FCommandLine::Get(), TEXT("LookButton")) ? EVisibility::Visible : EVisibility::Collapsed)   // hidden; -LookButton shows it for review
							[
								SNew(SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth()
								[
									SNew(STextBlock).Text(FText::FromString(TEXT("LOOK"))).Font(Face(TEXT("BoldCondensed"), 15, 120)).ColorAndOpacity(WithAlpha(White, 0.7f))
								]
								+ SHorizontalBox::Slot().AutoWidth().Padding(9, 0, 0, 0)
								[
									SAssignNew(LookText, STextBlock).Font(Face(TEXT("BoldCondensed"), 15, 120)).ColorAndOpacity(Orange)
								]
							]
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0).HAlign(HAlign_Left)
					[
						SAssignNew(Bar, SBox).WidthOverride(210.f)
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(SBox).HeightOverride(3.f)
								[
									SNew(SSunset)
								]
							]
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(SBorder).BorderImage(PanelBrush()).Padding(FMargin(6, 6, 6, 6))
								[
									BarBox
								]
							]
						]
					]
				]

				// Black over everything while the camera is moved from the menu.
				+ SOverlay::Slot()
				[
					SAssignNew(Curtain, SImage).Image(SolidBrush()).ColorAndOpacity(FLinearColor::Black)
				]
			];
			for (const TSharedPtr<SWidget>& Lean : { TSharedPtr<SWidget>(RoleBand), TSharedPtr<SWidget>(RoleShade), TSharedPtr<SWidget>(SkillBand),
				TSharedPtr<SWidget>(ContactBand), TSharedPtr<SWidget>(ContactShade) })
			{
				Lean->SetRenderTransform(FSlateRenderTransform(FShear2D(-0.21f, 0.f)));
				Lean->SetRenderTransformPivot(FVector2D(0.5, 0.5));
			}
			// The band and its shade lean the way the lettering does.
			Band->SetRenderTransform(FSlateRenderTransform(FShear2D(-0.21f, 0.f)));
			Band->SetRenderTransformPivot(FVector2D(0.5, 0.5));
			BandShade->SetRenderTransform(FSlateRenderTransform(FShear2D(-0.21f, 0.f)));
			BandShade->SetRenderTransformPivot(FVector2D(0.5, 0.5));
			Refresh(0.f);
		}

		virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override
		{
			SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
			Refresh(InDeltaTime);
		}

		/**
		 * A click or tap at Point, in pixels of a view Size pixels across: opens the details if it is on the prompt,
		 * closes them if it is on the panel's "Back", opens a link if it is on one of the phone's buttons. Returns
		 * whether it hit anything.
		 */
		bool Click(const FVector2D& Point, const FVector2D& Size)
		{
			AJourneyPawn* P = Pawn.Get();
			const FGeometry& Mine = GetTickSpaceGeometry();
			if (!P || Size.X < 1.0 || Size.Y < 1.0)
			{
				return false;
			}
			const FVector2D At = FVector2D(Mine.GetAbsolutePosition()) + Point / Size * FVector2D(Mine.GetAbsoluteSize());
			auto Hit = [&At](const TSharedPtr<SWidget>& W)
			{
				// A little slack around the target, for fingers.
				const FGeometry& G = W->GetTickSpaceGeometry();
				const FVector2D Local = G.AbsoluteToLocal(At);
				const FVector2D Extent(G.GetLocalSize());
				return W->GetVisibility().IsVisible() && Local.X > -6.0 && Local.Y > -6.0 && Local.X < Extent.X + 6.0 && Local.Y < Extent.Y + 6.0;
			};

			// The corner: with the menu shut its button opens it; with it open the button is the way home.
			if (Hit(MenuButton))
			{
				if (P->IsMenuOpen())
				{
					P->GoHome();
				}
				else
				{
					P->ToggleMenu();
				}
				return true;
			}
			if (Hit(MusicButton))
			{
				P->ToggleMusic();
				return true;
			}
			if (LookButton->GetVisibility().IsVisible() && Hit(LookButton))
			{
				P->NextLook();
				return true;
			}
			if (P->IsMenuOpen())
			{
				for (int32 I = 0; I < BarItems.Num(); ++I)
				{
					if (Hit(BarItems[I]))
					{
						P->GoToChapter(I);
						return true;
					}
				}
				P->ToggleMenu();                       // a click anywhere else shuts the menu
				return true;
			}

			const FJourneyCard* Data = P->GetShownCard();
			if (!Data || P->GetCardAlpha() < 0.5f)
			{
				return false;
			}
			if (P->IsCardOpen())
			{
				for (int32 I = 0; I < Tabs.Num(); ++I)
				{
					if (Hit(Tabs[I]))
					{
						P->GoToChapter(I);
						return true;
					}
				}
				if (Hit(VideoButton))
				{
					P->OpenVideo();
					return true;
				}
				if (Hit(PageButton))
				{
					P->OpenPage();
					return true;
				}
				if (Hit(PrevButton) || Hit(NextButton))
				{
					P->TurnPage(Hit(PrevButton) ? -1 : 1);
					return true;
				}
				if (Hit(Back))
				{
					P->ToggleCard();
					return true;
				}
			}
			else if (P->CanCardOpen() && Hit(Prompt))
			{
				P->ToggleCard();
				return true;
			}
			for (int32 I = 0; I < MaxLinks; ++I)
			{
				if (Data->Links.IsValidIndex(I) && Hit(Links[I]))
				{
					P->OpenLink(I);
					return true;
				}
			}
			return false;
		}

	private:
		static void Show(const TSharedPtr<SWidget>& W, bool bOn)
		{
			W->SetVisibility(bOn ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
		}

		void Fill(const FJourneyCard& Data, int32 PageIndex)
		{
			Kicker->SetText(FText::FromString(Data.Kicker.ToUpper()));
			Show(Kicker, !Data.Kicker.IsEmpty());
			Title->SetText(FText::FromString(Data.Title.ToUpper()));
			Show(Title, Data.WorldMesh == nullptr);            // letters standing in the world already say it
			Summary->SetText(FText::FromString(Data.Summary));
			Show(Summary, !Data.Summary.IsEmpty());

			// The details are the card's own, or those of the page it is turned to.
			const FJourneyPage* PageData = Data.Pages.IsValidIndex(PageIndex) ? &Data.Pages[PageIndex] : nullptr;
			const FString& TitleText = PageData ? PageData->Title : Data.Title;
			const FString& MetaText = PageData ? PageData->Meta : (Data.Meta.IsEmpty() ? Data.Summary : Data.Meta);
			const FString& BodyText = PageData ? PageData->Body : Data.Body;
			const FString& TagText = PageData ? PageData->Tag : Data.Tag;
			const TArray<FLinearColor>& Colours = PageData ? PageData->Palette : Data.Palette;
			UTexture2D* Picture = PageData ? PageData->Cover.Get() : Data.Cover.Get();
			const FString& Video = PageData ? PageData->Video : Data.Video;

			Show(CoverBox, Picture != nullptr);
			if (Picture)
			{
				CoverBrush = FSlateBrush();
				CoverBrush.SetResourceObject(Picture);
				CoverBrush.ImageSize = FVector2D(572.0, 322.0);
				CoverBrush.DrawAs = ESlateBrushDrawType::Image;
				Cover->SetImage(&CoverBrush);
			}
			PanelKicker->SetText(FText::FromString(PageData ? FString(TEXT("PROJECT")) : Data.Kicker.ToUpper()));
			PanelTitle->SetText(FText::FromString(TitleText.ToUpper()));
			Meta->SetText(FText::FromString(MetaText));
			Show(MetaRow, !MetaText.IsEmpty());
			Body->SetText(FText::FromString(BodyText));
			Show(Body, !BodyText.IsEmpty());
			for (int32 I = 0; I < MaxRows; ++I)
			{
				const bool bRow = !PageData && Data.Rows.IsValidIndex(I);
				Show(Rows[I], bRow);
				if (bRow)
				{
					RowLabels[I]->SetText(FText::FromString(Data.Rows[I].Label.ToUpper()));
					RowTexts[I]->SetText(FText::FromString(Data.Rows[I].Text));
				}
			}
			Tag->SetText(FText::FromString(TagText.ToUpper()));
			Show(TagBox, !TagText.IsEmpty());
			Show(PaletteRow, Colours.Num() > 0);
			for (int32 I = 0; I < 4; ++I)
			{
				Show(Swatches[I], Colours.IsValidIndex(I));
				if (Colours.IsValidIndex(I))
				{
					Swatches[I]->SetBorderBackgroundColor(Colours[I]);
				}
			}
			Show(FootRow, !TagText.IsEmpty() || Colours.Num() > 0);
			Show(VideoButton, !Video.IsEmpty());
			const FString& Link = PageData ? PageData->Link : Data.Link;
			const FString& LinkLabel = PageData ? PageData->LinkLabel : Data.LinkLabel;
			Show(PageButton, !Link.IsEmpty());
			PageButtonText->SetText(FText::FromString((LinkLabel.IsEmpty() ? FString(TEXT("Open")) : LinkLabel).ToUpper() + TEXT("  \u2197")));
			Show(Pager, Data.Pages.Num() > 1);
			PageText->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), PageIndex + 1, Data.Pages.Num())));
			Show(ActionRow, !Video.IsEmpty() || !Link.IsEmpty() || Data.Pages.Num() > 1);
			for (int32 I = 0; I < MaxLinks; ++I)
			{
				Show(Links[I], Data.Links.IsValidIndex(I));
				if (Data.Links.IsValidIndex(I))
				{
					// ToUpper leaves accented letters as they are; the one in use is put right by hand.
					LinkTexts[I]->SetText(FText::FromString(Data.Links[I].Label.ToUpper().Replace(TEXT("\u00E9"), TEXT("\u00C9"), ESearchCase::CaseSensitive)));
					// Where it leads, as a person would say it: the address without its scheme, or that it is a file.
					FString Note = Data.Links[I].Url;
					if (Note.RemoveFromStart(TEXT("mailto:")) || Note.RemoveFromStart(TEXT("https://")) || Note.RemoveFromStart(TEXT("http://")))
					{
						Note.RemoveFromStart(TEXT("www."));
					}
					else
					{
						Note = Note.EndsWith(TEXT(".pdf")) ? TEXT("Open the PDF") : TEXT("Open");
					}
					LinkNotes[I]->SetText(FText::FromString(Note));
				}
			}
		}

		void Refresh(float DeltaTime)
		{
			AJourneyPawn* P = Pawn.Get();
			if (!P)
			{
				return;
			}
			const AJourneyPath* Path = P->GetPath();
			Header->SetRenderOpacity(P->GetIntroAlpha());
			const FJourneyCard* Data = P->GetShownCard();
			const int32 Showing = P->GetShownCardIndex() * 64 + P->GetPage();
			if (Showing != FilledCard)
			{
				FilledCard = Showing;
				if (Data)
				{
					Fill(*Data, P->GetPage());
				}
			}

			// Entering a chapter (not the first, and not on the first frame): its name comes up, holds and goes.
			const int32 Now = P->GetChapter();
			if (Now != AnnouncedChapter)
			{
				// Not after a jump from the menu or a tab: the camera lands at the stop itself, whose title says it.
				// Only going forward: coming back into a chapter one has already been through needs no announcement.
				if (AnnouncedChapter >= 0 && Now > AnnouncedChapter && P->GetFade() < 0.5f && Path && Path->Chapters.IsValidIndex(Now))
				{
					const FJourneyChapter& Entered = Path->Chapters[Now];
					AnnounceLead->SetText(FText::FromString(Entered.Lead.ToUpper()));
					AnnounceName->SetText(FText::FromString((Entered.Headline.IsEmpty() ? Entered.Name : Entered.Headline).ToUpper()));
					AnnounceTime = 0.f;
				}
				AnnouncedChapter = Now;
			}
			AnnounceTime += DeltaTime;
			const float Banner = SmoothStep01(AnnounceTime / 0.35f) * (1.f - SmoothStep01((AnnounceTime - 2.4f) / 0.6f)) * (1.f - P->GetFade())
				* (P->IsCardOpen() || P->IsMenuOpen() ? 0.f : 1.f);
			Announce->SetVisibility(Banner > 0.004f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			Announce->SetRenderOpacity(Banner);
			Announce->SetRenderTransform(FSlateRenderTransform(FScale2D(0.92f + 0.08f * SmoothStep01(AnnounceTime / 0.35f))));
			Announce->SetRenderTransformPivot(FVector2D(0.5, 0.0));

			// The corner, the menu's bar and the curtain.
			const bool bMenu = P->IsMenuOpen();
			Corner->SetRenderOpacity(FMath::Max(P->GetRideAlpha(), bMenu ? 1.f : 0.f));
			Corner->SetVisibility(P->GetRideAlpha() > 0.02f || bMenu ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			MenuText->SetText(FText::FromString(bMenu ? TEXT("\u2190  HOME") : TEXT("\u2261  MENU")));
			MusicText->SetText(FText::FromString(P->IsMusicOn() ? TEXT("MUSIC ON") : TEXT("MUSIC OFF")));
			LookText->SetText(P->GetLookName().ToUpper());
			MusicText->SetColorAndOpacity(P->IsMusicOn() ? Pink : WithAlpha(White, 0.7f));
			BarAlpha = FMath::FInterpTo(BarAlpha, bMenu ? 1.f : 0.f, DeltaTime, 12.f);
			Bar->SetVisibility(BarAlpha > 0.02f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			Bar->SetRenderOpacity(BarAlpha);
			Bar->SetRenderTransform(FSlateRenderTransform(FVector2D((BarAlpha - 1.0) * 40.0, 0.0)));
			for (int32 I = 0; I < BarItems.Num(); ++I)
			{
				const bool bHere = I == P->GetChapter();
				BarItems[I]->SetBorderBackgroundColor(bHere ? White : FLinearColor(1.f, 1.f, 1.f, 0.f));
				BarMarks[I]->SetColorAndOpacity(bHere ? Pink : FLinearColor(1.f, 1.f, 1.f, 0.f));
				BarNames[I]->SetColorAndOpacity(bHere ? Ink : White);
			}
			Curtain->SetVisibility(P->GetFade() > 0.004f ? EVisibility::HitTestInvisible : EVisibility::Hidden);
			Curtain->SetRenderOpacity(P->GetFade());
			const float A = Data ? SmoothStep01(P->GetCardAlpha()) : 0.f;
			const bool bOpen = Data && P->IsCardOpen();
			OpenAlpha = FMath::FInterpTo(OpenAlpha, bOpen ? 1.f : 0.f, DeltaTime, 10.f);
			const float Open = SmoothStep01(OpenAlpha);

			// The stop's name gives way to the panel while that is open, and the hint to both.
			Stop->SetVisibility(A * (1.f - Open) > 0.02f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			Stop->SetRenderOpacity(A * (1.f - Open));
			Stop->SetRenderTransform(FSlateRenderTransform(FVector2D(0.0, (1.0 - A) * 22.0)));
			Show(Prompt, Data && P->CanCardOpen());
			const float HintAlpha = P->GetHintAlpha() * (Data ? 1.f - A : 1.f);
			Hint->SetRenderOpacity(HintAlpha);
			Hint->SetVisibility(HintAlpha > 0.01f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);

			Scrim->SetVisibility(Open * A > 0.004f ? EVisibility::HitTestInvisible : EVisibility::Hidden);
			Scrim->SetRenderOpacity(0.36f * Open * A);
			Panel->SetVisibility(Open > 0.004f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			Panel->SetRenderOpacity(Open * A);
			Panel->SetRenderTransform(FSlateRenderTransform(FScale2D(0.96f + 0.04f * Open)));
			Panel->SetRenderTransformPivot(FVector2D(0.5, 1.0));
			const int32 Chapter = P->GetChapter();
			for (int32 I = 0; I < Tabs.Num(); ++I)
			{
				Tabs[I]->SetBorderBackgroundColor(I == Chapter ? White : FLinearColor(0.010f, 0.007f, 0.022f, 0.78f));
				TabNames[I]->SetColorAndOpacity(I == Chapter ? Ink : WithAlpha(White, 0.72f));
			}

			const bool bPhone = Data && Data->Links.Num() > 0;
			Phone->SetVisibility(bPhone && A > 0.004f ? EVisibility::SelfHitTestInvisible : EVisibility::Hidden);
			Phone->SetRenderOpacity(A);
			Phone->SetRenderTransform(FSlateRenderTransform(FVector2D((1.0 - A) * 90.0, 0.0)));
		}

		TWeakObjectPtr<AJourneyPawn> Pawn;
		TSharedPtr<SWidget> Corner, MenuButton, MusicButton, LookButton, Bar, CoverBox, ActionRow, VideoButton, Pager, PrevButton, NextButton;
		TSharedPtr<STextBlock> MenuText, MusicText, LookText, PageText, PageButtonText;
		TSharedPtr<SWidget> PageButton;
		TSharedPtr<SImage> Cover, Curtain, Scrim, BandShade, RoleShade, SkillBand, ContactShade;
		TSharedPtr<SSunset> Band, RoleBand, ContactBand;
		TArray<TSharedPtr<SImage>> BarMarks;
		TArray<TSharedPtr<SBorder>> BarItems;
		TArray<TSharedPtr<STextBlock>> BarNames;
		TSharedPtr<SWidget> Announce;
		TSharedPtr<STextBlock> AnnounceName, AnnounceLead;
		int32 AnnouncedChapter = -1;
		float AnnounceTime = 100.f;
		FSlateBrush CoverBrush;
		float BarAlpha = 0.f;
		TSharedPtr<SWidget> Hint, Header, Stop, Prompt, Panel, Back, Phone, MetaRow, FootRow, TagBox, PaletteRow;
		TSharedPtr<STextBlock> Kicker, Title, Summary, PanelKicker, PanelTitle, Meta, Body, Tag;
		TArray<TSharedPtr<SBorder>> Tabs;
		TArray<TSharedPtr<STextBlock>> TabNames;
		TSharedPtr<SBorder> Swatches[4];
		TSharedPtr<SWidget> Rows[MaxRows];
		TSharedPtr<STextBlock> RowLabels[MaxRows], RowTexts[MaxRows], LinkTexts[MaxLinks], LinkNotes[MaxLinks];
		TSharedPtr<SBorder> Links[MaxLinks];
		float OpenAlpha = 0.f;
		int32 FilledCard = -2;
	};
}

// ---------------------------------------------------------------------------------------------------------------

AJourneyGameMode::AJourneyGameMode()
{
	DefaultPawnClass = AJourneyPawn::StaticClass();
}

AJourneyPawn::AJourneyPawn()
{
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessPlayer = EAutoReceiveInput::Disabled;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	Camera->SetFieldOfView(62.f);
	Camera->bConstrainAspectRatio = false;

	auto Make = [](const TCHAR* Name, FColor Sun, float Pitch, float Yaw, float Intensity, FColor Fog, float Sky, float Glow)
	{
		FTimeOfDay T;
		T.Name = Name;
		T.SunRotation = FRotator(Pitch, Yaw, 0.f);
		T.SunColor = FLinearColor(Sun);
		T.SunIntensity = Intensity;
		T.FogColor = FLinearColor(Fog);
		T.SkyLightIntensity = Sky;
		T.LampGlow = Glow;
		return T;
	};
	TimesOfDay = {
		Make(TEXT("Night"), FColor(0x6F, 0x86, 0xD8), -4.f, 20.f, 0.35f, FColor(0x1A, 0x22, 0x3C), 0.55f, 1.f),
		Make(TEXT("Dawn"), FColor(0xFF, 0xB8, 0x8A), -5.f, 175.f, 5.f, FColor(0xE6, 0xA4, 0x96), 0.9f, 0.2f),
		Make(TEXT("Day"), FColor(0xFF, 0xEE, 0xD8), -38.f, 120.f, 8.f, FColor(0xC4, 0xD4, 0xE6), 1.1f, 0.f),
		Make(TEXT("Sunset"), FColor(0xFF, 0xB0, 0x78), -7.f, 192.f, 6.f, FColor(0xEE, 0xA2, 0x88), 1.f, 0.35f),
	};
}

void AJourneyPawn::BeginPlay()
{
	Super::BeginPlay();

	if (TActorIterator<AJourneyPath> It(GetWorld()); It)
	{
		Path = *It;
	}
	if (TActorIterator<AJourneyTrain> It(GetWorld()); It)
	{
		Train = *It;
	}

	BuildRider();
	if (Path && !Path->bShowRider)
	{
		RiderRoot->SetVisibility(false, true);
		ScooterRoot->SetVisibility(false, true);
	}
	else if (Path)
	{
		bool bHasScooter = false;
		for (const FJourneyStage& S : Path->Stages)
		{
			bHasScooter |= S.Mode == EJourneyMode::Scooter;
		}
		ScooterRoot->SetVisibility(bHasScooter, true);
	}

	// Review aids: -JourneyAt=0.42 starts 42% along the route, -JourneyTime=0..3 picks the light.
	float StartFraction = 0.f;
	if (Path && FParse::Value(FCommandLine::Get(), TEXT("JourneyAt="), StartFraction))
	{
		Distance = TargetDistance = FMath::Clamp(StartFraction, 0.f, 1.f) * Path->Length();
	}
	FParse::Value(FCommandLine::Get(), TEXT("JourneyTime="), ForcedTime);
	// Start already framed as the first stage asks, so the opening view is exact from the first frame.
	if (Path && Path->Stages.Num() > 0)
	{
		const FJourneyStage& First = Path->Stages[FMath::Clamp(Path->StageAt(Distance), 0, Path->Stages.Num() - 1)];
		CurrentOffset = First.CameraOffset;
		CurrentLensShift = First.LensShift;
		CurrentCoverFit = First.CoverFit;
	}
	FString ShotList;
	if (FParse::Value(FCommandLine::Get(), TEXT("JourneyShots="), ShotList, /*bShouldStopOnSeparator*/ false))
	{
		TArray<FString> Parts;
		ShotList.ParseIntoArray(Parts, TEXT(","));
		for (const FString& Part : Parts)
		{
			Shots.Add(FCString::Atof(*Part));
		}
		FParse::Value(FCommandLine::Get(), TEXT("JourneyShotDir="), ShotDir);
		if (ShotDir.IsEmpty())
		{
			ShotDir = FPaths::ProjectSavedDir() / TEXT("Shots");
		}
		ShotIndex = 0;
	}
	FString PoseList;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabPoses="), PoseList, /*bShouldStopOnSeparator*/ false))
	{
		TArray<FString> Items;
		PoseList.ParseIntoArray(Items, TEXT(";"));
		for (const FString& Item : Items)
		{
			TArray<FString> V;
			Item.ParseIntoArray(V, TEXT("_"));
			if (V.Num() < 6)
			{
				continue;
			}
			const FVector Loc(FCString::Atof(*V[0]), FCString::Atof(*V[1]), FCString::Atof(*V[2]));
			LabPoses.Add(FTransform(FRotator(FCString::Atof(*V[3]), FCString::Atof(*V[4]), 0.f), Loc));
			LabFovs.Add(FCString::Atof(*V[5]));
		}
		FParse::Value(FCommandLine::Get(), TEXT("JourneyShotDir="), ShotDir);
		if (ShotDir.IsEmpty())
		{
			ShotDir = FPaths::ProjectSavedDir() / TEXT("Shots");
		}
		LabIndex = LabPoses.Num() > 0 ? 0 : -1;
	}
	FString FilmList;
	if (FParse::Value(FCommandLine::Get(), TEXT("Film="), FilmList, /*bShouldStopOnSeparator*/ false))
	{
		auto Point = [](const FString& Text)
		{
			TArray<FString> V;
			Text.ParseIntoArray(V, TEXT("_"));
			return V.Num() >= 3 ? FVector(FCString::Atof(*V[0]), FCString::Atof(*V[1]), FCString::Atof(*V[2])) : FVector::ZeroVector;
		};
		TArray<FString> Items;
		FilmList.ParseIntoArray(Items, TEXT(";"));
		for (const FString& Item : Items)
		{
			TArray<FString> V;
			Item.ParseIntoArray(V, TEXT(":"));
			if (V.Num() < 7)
			{
				continue;
			}
			FFilmClip Clip;
			Clip.Name = V[0];
			Clip.From = Point(V[1]);
			Clip.To = Point(V[2]);
			Clip.AimFrom = Point(V[3]);
			Clip.AimTo = Point(V[4]);
			Clip.Fov = FCString::Atof(*V[5]);
			Clip.Frames = FMath::Max(2, FMath::RoundToInt(FCString::Atof(*V[6]) * 60.f));
			Clip.RouteAt = V.Num() > 7 ? FCString::Atof(*V[7]) : 0.f;
			FilmClips.Add(Clip);
		}
		FParse::Value(FCommandLine::Get(), TEXT("JourneyShotDir="), ShotDir);
		if (ShotDir.IsEmpty())
		{
			ShotDir = FPaths::ProjectSavedDir() / TEXT("Shots");
		}
		if (FilmClips.Num() > 0)
		{
			FilmIndex = 0;
			LabIndex = 0;                                                             // the light and the route hold still, as in the lab
			FApp::SetUseFixedTimeStep(true);
			FApp::SetFixedDeltaTime(1.0 / 60.0);
		}
	}
	UpdateLighting();
	FParse::Value(FCommandLine::Get(), TEXT("GateWalk="), FrozenWalk);
	SetupAvatar();
	BuildWorldTexts();

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->bShowMouseCursor = true;
		PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false));
	}
	if (GEngine && GEngine->GameViewport && GetWorld() && GetWorld()->IsGameWorld())
	{
		bMenuOpen = FParse::Param(FCommandLine::Get(), TEXT("MenuOpen"));           // review aid: the menu's bar, open
		if (!IsClean())                            // filming: nothing is drawn over the view
		{
			Overlay = SNew(SJourneyOverlay, this);
			GEngine->GameViewport->AddViewportWidgetContent(Overlay.ToSharedRef(), 10);
		}
	}
}

void AJourneyPawn::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Overlay.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Overlay.ToSharedRef());
	}
	Overlay.Reset();
	Super::EndPlay(Reason);
}

void AJourneyPawn::SetupPlayerInputComponent(UInputComponent* Input)
{
	Super::SetupPlayerInputComponent(Input);
	Input->BindAxisKey(EKeys::MouseWheelAxis, this, &AJourneyPawn::OnWheel);
	Input->BindAxisKey(EKeys::Down, this, &AJourneyPawn::OnForwardAxis);
	Input->BindAxisKey(EKeys::S, this, &AJourneyPawn::OnForwardAxis);
	Input->BindAxisKey(EKeys::Up, this, &AJourneyPawn::OnBackAxis);
	Input->BindAxisKey(EKeys::W, this, &AJourneyPawn::OnBackAxis);
	Input->BindAxisKey(EKeys::SpaceBar, this, &AJourneyPawn::OnForwardAxis);
	Input->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &AJourneyPawn::OnClick);
	// Left and right turn the pages of a stop that has several things to show.
	Input->BindKey(EKeys::Left, IE_Pressed, this, &AJourneyPawn::OnPrevPage);
	Input->BindKey(EKeys::Right, IE_Pressed, this, &AJourneyPawn::OnNextPage);
	Input->BindKey(EKeys::V, IE_Pressed, this, &AJourneyPawn::OpenVideo);
	Input->BindKey(EKeys::M, IE_Pressed, this, &AJourneyPawn::ToggleMenu);
	if (FParse::Param(FCommandLine::Get(), TEXT("LookButton")))
	{
		Input->BindKey(EKeys::L, IE_Pressed, this, &AJourneyPawn::NextLook);
	}
	Input->BindKey(EKeys::Home, IE_Pressed, this, &AJourneyPawn::GoHome);
	Input->BindKey(EKeys::Enter, IE_Pressed, this, &AJourneyPawn::ToggleCard);
	Input->BindKey(EKeys::E, IE_Pressed, this, &AJourneyPawn::ToggleCard);
	// Measuring: P shows the frame rate; with it showing, 7 8 9 0 switch the far snow, the near snow, the tower's
	// clouds and the lamps' lights off and on, to see what each costs.
	Input->BindKey(EKeys::P, IE_Pressed, this, &AJourneyPawn::TogglePerf);
	Input->BindKey(EKeys::Seven, IE_Pressed, this, &AJourneyPawn::PerfFarSnow);
	Input->BindKey(EKeys::Eight, IE_Pressed, this, &AJourneyPawn::PerfNearSnow);
	Input->BindKey(EKeys::Nine, IE_Pressed, this, &AJourneyPawn::PerfClouds);
	Input->BindKey(EKeys::Zero, IE_Pressed, this, &AJourneyPawn::PerfLights);
	Input->BindTouch(IE_Pressed, this, &AJourneyPawn::OnTouchPressed);
	Input->BindTouch(IE_Repeat, this, &AJourneyPawn::OnTouchMoved);
}

void AJourneyPawn::AddUnits(float Units)
{
	if (!Path)
	{
		return;
	}
	const int32 Stage = Path->StageAt(TargetDistance);
	const float Scale = Path->Stages.IsValidIndex(Stage) ? Path->Stages[Stage].SpeedScale : 1.f;
	TargetDistance = FMath::Clamp(TargetDistance + Units * StepCm * Scale, 0.f, Path->Length());
	IdleTime = 0.f;
}

void AJourneyPawn::OnWheel(float Value)
{
	// Wheel down (negative) moves forward, like scrolling down a page.
	// Browsers report about 3 per wheel notch and trackpads send many small deltas: scale to one unit per
	// notch and cap a frame's worth so a fast flick glides instead of jumping.
	if (!FMath::IsNearlyZero(Value))
	{
		AddUnits(FMath::Clamp(-Value / 3.f, -1.5f, 1.5f));
	}
}

void AJourneyPawn::OnForwardAxis(float Value)
{
	if (!FMath::IsNearlyZero(Value) && GetWorld())
	{
		AddUnits(Value * GetWorld()->GetDeltaSeconds() * 6.f);
	}
}

void AJourneyPawn::OnBackAxis(float Value)
{
	OnForwardAxis(-Value);
}

void AJourneyPawn::OnTouchPressed(ETouchIndex::Type Finger, FVector Location)
{
	bTouching = true;
	TouchLastY = Location.Y;
	ClickAt(FVector2D(Location.X, Location.Y));
}

void AJourneyPawn::OnClick()
{
	float X = 0.f, Y = 0.f;
	const APlayerController* PC = Cast<APlayerController>(GetController());
	if (PC && PC->GetMousePosition(X, Y))
	{
		ClickAt(FVector2D(X, Y));
	}
}

void AJourneyPawn::ClickAt(const FVector2D& Point)
{
	// The same tap arrives as a touch and as a click on some browsers: take it once.
	const double Now = FPlatformTime::Seconds();
	if (!Overlay.IsValid() || !GEngine || !GEngine->GameViewport || Now - LastClick < 0.12)
	{
		return;
	}
	FVector2D Size(0.0, 0.0);
	GEngine->GameViewport->GetViewportSize(Size);
	if (StaticCastSharedPtr<SJourneyOverlay>(Overlay)->Click(Point, Size))
	{
		LastClick = Now;
	}
}

void AJourneyPawn::OnTouchMoved(ETouchIndex::Type Finger, FVector Location)
{
	if (bTouching)
	{
		const float Delta = TouchLastY - Location.Y; // swipe up = forward
		TouchLastY = Location.Y;
		AddUnits(Delta / 60.f);
	}
}

FText AJourneyPawn::GetHeaderName() const
{
	return Path ? FText::FromString(Path->HeaderName) : FText::GetEmpty();
}

FText AJourneyPawn::GetHeaderRole() const
{
	return Path ? FText::FromString(Path->HeaderRole) : FText::GetEmpty();
}

void AJourneyPawn::ApplyLight(const FTimeOfDay& T)
{
	if (TActorIterator<ADirectionalLight> It(GetWorld()); It)
	{
		if (UDirectionalLightComponent* L = Cast<UDirectionalLightComponent>(It->GetLightComponent()))
		{
			L->SetWorldRotation(T.SunRotation);
			L->SetLightColor(T.SunColor);
			L->SetIntensity(T.SunIntensity);
		}
	}
	if (TActorIterator<AExponentialHeightFog> It(GetWorld()); It)
	{
		It->GetComponent()->SetFogInscatteringColor(T.FogColor);
	}
	if (TActorIterator<ASkyLight> It(GetWorld()); It)
	{
		It->GetLightComponent()->SetIntensity(T.SkyLightIntensity);
	}
}

void AJourneyPawn::UpdateLighting()
{
	if (TimesOfDay.Num() == 0 || (Path && !Path->bDriveLighting) || LabIndex >= 0)
	{
		return;
	}
	int32 From = 3, To = 3;
	float A = 1.f;
	if (ForcedTime >= 0)
	{
		From = To = FMath::Clamp(ForcedTime, 0, TimesOfDay.Num() - 1);
	}
	else if (Path && Path->Stages.Num() > 0)
	{
		const int32 Stage = Path->StageAt(Distance);
		const FJourneyStage& S = Path->Stages[Stage];
		To = FMath::Clamp(S.TimeOfDay, 0, TimesOfDay.Num() - 1);
		From = Stage > 0 ? FMath::Clamp(Path->Stages[Stage - 1].TimeOfDay, 0, TimesOfDay.Num() - 1) : To;
		A = SmoothStep01((Distance - Path->StageStart(Stage)) / FMath::Max(1.f, S.LightBlend));
	}
	const float Key = From * 10.f + To + A * 0.999f;
	if (FMath::IsNearlyEqual(Key, LastLightKey, 0.0005f))
	{
		return;
	}
	LastLightKey = Key;

	const FTimeOfDay& F = TimesOfDay[From];
	const FTimeOfDay& T = TimesOfDay[To];
	FTimeOfDay Now = T;
	Now.SunRotation = FQuat::Slerp(F.SunRotation.Quaternion(), T.SunRotation.Quaternion(), A).Rotator();
	Now.SunColor = FMath::Lerp(F.SunColor, T.SunColor, A);
	Now.SunIntensity = FMath::Lerp(F.SunIntensity, T.SunIntensity, A);
	Now.FogColor = FMath::Lerp(F.FogColor, T.FogColor, A);
	Now.SkyLightIntensity = FMath::Lerp(F.SkyLightIntensity, T.SkyLightIntensity, A);
	ApplyLight(Now);
}

namespace
{
	/** A look, as it is at the start of the journey; toward the end each grows dark in its own measure. */
	struct FLook
	{
		const TCHAR* Name;
		FLinearColor Sun;                      // the key light: colour times strength
		float SunYaw, SunPitch;
		FLinearColor SkyTint;
		float Sky;                             // of the level's own sky light
		FLinearColor Fog;
		float FogDensity;                      // of the level's own
		FLinearColor Horizon, Zenith, Mist;
		float NightDim;                        // what is left of its colours at the journey's end
		float NightBlue;                       // and how far they turn to the blue of night
		FVector4 Saturation, Contrast, Gain, Shadows;
		float Bloom, Vignette, Exposure;
		float Marker;                          // how far the stops' glow is turned up, to read against this look
	};

	// The first is the level as it is built (its light, fog and grade are read from the level, see LookOwn).
	const FLook Looks[] = {
		{ TEXT("Blue Hour"), FLinearColor(0.39f, 0.64f, 1.2f), 25.f, -28.f, FLinearColor(0.16f, 0.24f, 0.61f), 1.f,
			FLinearColor(0.18f, 0.25f, 0.34f), 1.f, FLinearColor(0.27f, 0.35f, 0.47f), FLinearColor(0.13f, 0.17f, 0.28f), FLinearColor(0.34f, 0.42f, 0.54f),
			1.f, 1.f, FVector4(0.82, 0.88, 0.95, 1), FVector4(1.06, 1.06, 1.06, 1), FVector4(0.9, 0.95, 1.08, 1), FVector4(0.92, 0.97, 1.1, 1), 1.2f, 0.45f, 0.7f, 1.f },
		// The sun just down, low and from the side: long warm light, a peach horizon under a violet sky.
		{ TEXT("Golden Dusk"), FLinearColor(2.5f, 1.25f, 0.55f), 72.f, -11.f, FLinearColor(0.62f, 0.42f, 0.50f), 0.9f,
			FLinearColor(0.44f, 0.28f, 0.24f), 1.1f, FLinearColor(0.86f, 0.47f, 0.28f), FLinearColor(0.17f, 0.17f, 0.36f), FLinearColor(0.92f, 0.60f, 0.42f),
			0.10f, 0.6f, FVector4(1.06, 1.0, 0.94, 1), FVector4(1.08, 1.08, 1.08, 1), FVector4(1.08, 0.99, 0.9, 1), FVector4(0.94, 0.9, 1.1, 1), 1.7f, 0.5f, 0.55f, 1.5f },
		// Deep night under a high moon: cold, hard shadows, the lamps and windows carrying the picture.
		{ TEXT("Moonlit Night"), FLinearColor(0.20f, 0.30f, 0.62f), -35.f, -48.f, FLinearColor(0.10f, 0.16f, 0.45f), 0.4f,
			FLinearColor(0.022f, 0.032f, 0.070f), 0.8f, FLinearColor(0.036f, 0.052f, 0.115f), FLinearColor(0.006f, 0.009f, 0.030f), FLinearColor(0.055f, 0.075f, 0.145f),
			0.8f, 0.2f, FVector4(0.9, 0.94, 1.0, 1), FVector4(1.14, 1.14, 1.14, 1), FVector4(0.88, 0.95, 1.14, 1), FVector4(0.85, 0.95, 1.2, 1), 2.1f, 0.62f, 0.95f, 1.f },
		// A white winter morning: flat bright light from an overcast sky, thick pale air, colour drained.
		{ TEXT("Frost Morning"), FLinearColor(1.7f, 1.62f, 1.5f), 150.f, -34.f, FLinearColor(0.72f, 0.80f, 0.95f), 1.9f,
			FLinearColor(0.60f, 0.66f, 0.75f), 1.7f, FLinearColor(0.76f, 0.81f, 0.88f), FLinearColor(0.42f, 0.53f, 0.72f), FLinearColor(0.86f, 0.89f, 0.94f),
			0.30f, 0.5f, FVector4(0.72, 0.74, 0.78, 1), FVector4(0.98, 0.98, 0.98, 1), FVector4(1.0, 1.0, 1.03, 1), FVector4(0.96, 0.98, 1.05, 1), 0.7f, 0.22f, 0.1f, 2.2f },
		// Night in the journey's own colours: a magenta horizon under violet, pink key light, teal in the shadows.
		{ TEXT("Neon Night"), FLinearColor(1.15f, 0.26f, 0.80f), 60.f, -19.f, FLinearColor(0.42f, 0.22f, 0.85f), 0.6f,
			FLinearColor(0.20f, 0.055f, 0.24f), 1.0f, FLinearColor(0.56f, 0.11f, 0.42f), FLinearColor(0.045f, 0.025f, 0.19f), FLinearColor(0.62f, 0.20f, 0.56f),
			0.5f, 0.15f, FVector4(1.2, 1.15, 1.2, 1), FVector4(1.12, 1.12, 1.12, 1), FVector4(1.05, 0.93, 1.1, 1), FVector4(0.78, 1.0, 1.22, 1), 2.3f, 0.58f, 0.8f, 1.2f },
	};
	const int32 NumLooks = UE_ARRAY_COUNT(Looks);
	const int32 FirstLook = 0;                 // the look the journey opens in: Blue Hour

	FVector4 Mix(const FVector4& A, const FVector4& B, float T)
	{
		return A + (B - A) * T;
	}
}

FText AJourneyPawn::GetLookName() const
{
	return FText::FromString(Looks[FMath::Clamp(LookIndex, 0, NumLooks - 1)].Name);
}

void AJourneyPawn::NextLook()
{
	LookFrom = LookShown;
	LookIndex = (LookIndex + 1) % NumLooks;
	LookAlpha = 0.f;
}

AJourneyPawn::FLookState AJourneyPawn::LookAt(int32 Index, float Night) const
{
	const FLook& L = Looks[FMath::Clamp(Index, 0, NumLooks - 1)];
	FLookState S;
	// The first look's light, fog and grade are the level's own.
	const bool bOwn = Index == 0;
	// By the square it is night: a look's colours fall to a share of themselves and turn toward night's blue.
	auto Fall = [&](const FLinearColor& Day, const FLinearColor& BlueNight)
	{
		return FMath::Lerp(Day, FMath::Lerp(Day * L.NightDim, BlueNight, L.NightBlue), Night);
	};
	S.Sun = Fall(bOwn ? LookOwn.Sun : L.Sun, FLinearColor(0.10f, 0.15f, 0.36f));
	S.SkyTint = bOwn ? LookOwn.SkyTint : L.SkyTint;
	S.Sky = L.Sky * FMath::Lerp(1.f, FMath::Lerp(L.NightDim, 0.30f, L.NightBlue), Night);
	S.Fog = Fall(bOwn ? LookOwn.Fog : L.Fog, FLinearColor(0.020f, 0.028f, 0.060f));
	S.FogDensity = L.FogDensity;
	S.Horizon = Fall(L.Horizon, FLinearColor(0.030f, 0.042f, 0.090f));
	S.Zenith = Fall(L.Zenith, FLinearColor(0.006f, 0.009f, 0.028f));
	S.Mist = Fall(L.Mist, FLinearColor(0.050f, 0.066f, 0.125f));
	S.SunRotation = bOwn ? LookOwn.SunRotation : FRotator(L.SunPitch, L.SunYaw, 0.f).Quaternion();
	S.Saturation = bOwn ? LookOwn.Saturation : L.Saturation;
	S.Contrast = bOwn ? LookOwn.Contrast : L.Contrast;
	S.Gain = bOwn ? LookOwn.Gain : L.Gain;
	S.Shadows = bOwn ? LookOwn.Shadows : L.Shadows;
	S.Bloom = bOwn ? LookOwn.Bloom : L.Bloom;
	S.Vignette = bOwn ? LookOwn.Vignette : L.Vignette;
	S.Exposure = bOwn ? LookOwn.Exposure : L.Exposure;
	S.Marker = L.Marker;
	return S;
}

void AJourneyPawn::ApplyLook(const FLookState& S)
{
	UWorld* World = GetWorld();
	if (TActorIterator<ADirectionalLight> It(World); It)
	{
		const float Level = FMath::Max(S.Sun.GetMax(), 0.001f);
		It->GetLightComponent()->SetLightColor(S.Sun * (1.f / Level));
		It->GetLightComponent()->SetIntensity(Level);
		It->SetActorRotation(S.SunRotation);
	}
	if (TActorIterator<ASkyLight> It(World); It)
	{
		It->GetLightComponent()->SetIntensity(DuskSky * S.Sky);
		It->GetLightComponent()->SetLightColor(S.SkyTint);
	}
	if (TActorIterator<AExponentialHeightFog> It(World); It)
	{
		It->GetComponent()->SetFogInscatteringColor(S.Fog);
		It->GetComponent()->SetFogDensity(DuskFogDensity * S.FogDensity);
	}
	for (UMaterialInstanceDynamic* M : SkyMaterials)
	{
		M->SetVectorParameterValue(TEXT("Horizon"), S.Horizon);
		M->SetVectorParameterValue(TEXT("Zenith"), S.Zenith);
		// The screen with the sky on it (the opening view) works the height fog out for itself: it is told the fog.
		M->SetVectorParameterValue(TEXT("FogColor"), S.Fog);
		M->SetScalarParameterValue(TEXT("FogDensity"), DuskFogDensity * S.FogDensity / 1000.f);
	}
	for (UMaterialInstanceDynamic* M : HazeMaterials)
	{
		M->SetVectorParameterValue(TEXT("HazeColor"), S.Horizon);
		M->SetVectorParameterValue(TEXT("MistColor"), S.Mist);
	}
	// On white snow in bright light, more light only bleaches the marker: there it is made denser and a deep
	// orange instead, and its ring is kept from burning out to white.
	const float Deep = FMath::Clamp((S.Marker - 1.f) / 1.2f, 0.f, 1.f);
	for (UMaterialInstanceDynamic* M : MarkerRings)
	{
		M->SetScalarParameterValue(TEXT("EmissiveStrength"), MarkerRingBase * FMath::Lerp(1.f, 0.32f, Deep));
		M->SetVectorParameterValue(TEXT("EmissiveColor"), FMath::Lerp(FLinearColor(1.f, 0.62f, 0.05f), FLinearColor(1.f, 0.24f, 0.f), Deep));
		M->SetVectorParameterValue(TEXT("Color"), FMath::Lerp(FLinearColor(1.f, 0.74f, 0.12f), FLinearColor(1.f, 0.30f, 0.f), Deep));
	}
	for (UMaterialInstanceDynamic* M : MarkerGlows)
	{
		M->SetScalarParameterValue(TEXT("Boost"), S.Marker);
		M->SetVectorParameterValue(TEXT("Color"), FMath::Lerp(FLinearColor(1.f, 0.66f, 0.04f), FLinearColor(1.f, 0.30f, 0.f), Deep));
	}
	if (TActorIterator<APostProcessVolume> It(World); It)
	{
		FPostProcessSettings& G = It->Settings;
		G.bOverride_ColorSaturation = G.bOverride_ColorContrast = G.bOverride_ColorGain = G.bOverride_ColorGainShadows = true;
		G.bOverride_BloomIntensity = G.bOverride_VignetteIntensity = G.bOverride_AutoExposureBias = true;
		G.ColorSaturation = S.Saturation;
		G.ColorContrast = S.Contrast;
		G.ColorGain = S.Gain;
		G.ColorGainShadows = S.Shadows;
		G.BloomIntensity = S.Bloom;
		G.VignetteIntensity = S.Vignette;
		G.AutoExposureBias = S.Exposure;
	}
}

void AJourneyPawn::UpdateNight()
{
	// Past the projects the evening runs out: by the square it is night, and what is lit there is lit by lamps.
	// The look (the M key's neighbour L, or its button) changes the light, the sky, the air and the grade together.
	if (!Path || Path->NightTo <= Path->NightFrom || (LabIndex >= 0 && FilmIndex < 0))
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!bNightReady)
	{
		bNightReady = true;
		LookOwn = LookAt(1, 0.f);                // anything the level does not say
		if (TActorIterator<ADirectionalLight> It(World); It)
		{
			LookOwn.Sun = It->GetLightComponent()->GetLightColor() * It->GetLightComponent()->Intensity;
			LookOwn.SunRotation = It->GetActorQuat();
		}
		if (TActorIterator<ASkyLight> It(World); It)
		{
			DuskSky = It->GetLightComponent()->Intensity;
			LookOwn.SkyTint = It->GetLightComponent()->GetLightColor();
		}
		if (TActorIterator<AExponentialHeightFog> It(World); It)
		{
			LookOwn.Fog = It->GetComponent()->FogInscatteringLuminance;
			DuskFogDensity = It->GetComponent()->FogDensity;
		}
		if (TActorIterator<APostProcessVolume> It(World); It)
		{
			const FPostProcessSettings& G = It->Settings;
			LookOwn.Saturation = G.ColorSaturation;
			LookOwn.Contrast = G.ColorContrast;
			LookOwn.Gain = G.ColorGain;
			LookOwn.Shadows = G.ColorGainShadows;
			LookOwn.Bloom = G.BloomIntensity;
			LookOwn.Vignette = G.VignetteIntensity;
			LookOwn.Exposure = G.AutoExposureBias;
		}
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			UStaticMeshComponent* C = It->GetStaticMeshComponent();
			const bool bSky = It->ActorHasTag(TEXT("SkyDome"));
			const bool bTower = It->ActorHasTag(TEXT("Tower"));
			if (!C)
			{
				continue;
			}
			for (int32 I = 0; I < C->GetNumMaterials(); ++I)
			{
				// The sky, the tower and its fog; and anything else that sinks into the haze with distance (the far
				// houses, the church), since the haze is the sky's colour and must turn with it.
				bool bHazed = false;
				if (!bSky && !bTower)
				{
					const UMaterialInterface* Mat = C->GetMaterial(I);
					float Haze = 0.f, IntroHaze = 0.f;
					if (Mat)
					{
						Mat->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Haze")), Haze);
						Mat->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("IntroHaze")), IntroHaze);
					}
					bHazed = Haze > 0.01f || IntroHaze > 0.01f;
				}
				if (!bSky && !bTower && !bHazed)
				{
					continue;
				}
				if (UMaterialInstanceDynamic* M = C->CreateDynamicMaterialInstance(I))
				{
					(bSky ? SkyMaterials : HazeMaterials).Add(M);
				}
			}
		}
		UE_LOG(LogTemp, Display, TEXT("JOURNEY looks: %d sky and %d hazed materials"), SkyMaterials.Num(), HazeMaterials.Num());
		int32 First = FirstLook;                   // -Look=2: start in that look (a review aid)
		FParse::Value(FCommandLine::Get(), TEXT("Look="), First);
		LookIndex = FMath::Clamp(First, 0, NumLooks - 1);
		LookAlpha = 1.f;
	}
	const float Night = SmoothStep01((Distance - Path->NightFrom) / (Path->NightTo - Path->NightFrom));
	const bool bTurning = LookAlpha < 1.f;
	if (!bTurning && FMath::IsNearlyEqual(Night, LastNight, 0.002f))
	{
		return;
	}
	LastNight = Night;
	LookAlpha = FMath::Min(1.f, LookAlpha + (World ? World->GetDeltaSeconds() : 0.016f) / 1.6f);
	const FLookState To = LookAt(LookIndex, Night);
	const float A = SmoothStep01(LookAlpha);
	FLookState S = To;
	if (A < 1.f)
	{
		const FLookState& F = LookFrom;
		S.Sun = FMath::Lerp(F.Sun, To.Sun, A);
		S.SkyTint = FMath::Lerp(F.SkyTint, To.SkyTint, A);
		S.Fog = FMath::Lerp(F.Fog, To.Fog, A);
		S.Horizon = FMath::Lerp(F.Horizon, To.Horizon, A);
		S.Zenith = FMath::Lerp(F.Zenith, To.Zenith, A);
		S.Mist = FMath::Lerp(F.Mist, To.Mist, A);
		S.SunRotation = FQuat::Slerp(F.SunRotation, To.SunRotation, A);
		S.Sky = FMath::Lerp(F.Sky, To.Sky, A);
		S.FogDensity = FMath::Lerp(F.FogDensity, To.FogDensity, A);
		S.Bloom = FMath::Lerp(F.Bloom, To.Bloom, A);
		S.Vignette = FMath::Lerp(F.Vignette, To.Vignette, A);
		S.Exposure = FMath::Lerp(F.Exposure, To.Exposure, A);
		S.Marker = FMath::Lerp(F.Marker, To.Marker, A);
		S.Saturation = Mix(F.Saturation, To.Saturation, A);
		S.Contrast = Mix(F.Contrast, To.Contrast, A);
		S.Gain = Mix(F.Gain, To.Gain, A);
		S.Shadows = Mix(F.Shadows, To.Shadows, A);
	}
	LookShown = S;
	ApplyLook(S);
}

// ---------------------------------------------------------------------------------------------------------------
// Rider and scooter

void AJourneyPawn::BuildRider()
{
	RiderRoot = NewObject<USceneComponent>(this, TEXT("RiderRoot"), RF_Transient);
	RiderRoot->SetUsingAbsoluteLocation(true);
	RiderRoot->SetUsingAbsoluteRotation(true);
	RiderRoot->SetupAttachment(RootComponent);
	RiderRoot->RegisterComponent();

	ScooterRoot = NewObject<USceneComponent>(this, TEXT("ScooterRoot"), RF_Transient);
	ScooterRoot->SetUsingAbsoluteLocation(true);
	ScooterRoot->SetUsingAbsoluteRotation(true);
	ScooterRoot->SetupAttachment(RootComponent);
	ScooterRoot->RegisterComponent();

	const FLinearColor Shirt = BerlinStyle::Hex(TEXT("#1d1f24"));
	const FLinearColor Jeans = BerlinStyle::Hex(TEXT("#2c3a52"));
	const FLinearColor Skin = BerlinStyle::Hex(TEXT("#c99673"));
	const FLinearColor Hair = BerlinStyle::Hex(TEXT("#15110f"));
	const FLinearColor Shoe = BerlinStyle::Hex(TEXT("#f2efe9"));

	RiderSet.Init(this, RiderRoot, true);
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Jeans);  // 0 left leg
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Jeans);  // 1 right leg
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Skin);   // 2 left arm
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Skin);   // 3 right arm
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Shoe);   // 4 left shoe
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Shoe);   // 5 right shoe
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Shirt);  // 6 left sleeve
	RiderSet.Add(EBerlinShape::Cube, FTransform::Identity, Shirt);  // 7 right sleeve
	RiderSet.Add(EBerlinShape::Cylinder, FTransform::Identity, Shirt); // 0 torso
	RiderSet.Add(EBerlinShape::Sphere, FTransform::Identity, Skin, 0.f, 0.7f); // 0 head
	RiderSet.Add(EBerlinShape::Sphere, FTransform::Identity, Hair, 0.f, 0.9f); // 1 hair
	RiderSet.MarkDirty();

	// An e-scooter in Berlin teal, built along +X with the deck at 16 cm.
	const FLinearColor Teal = BerlinStyle::Hex(TEXT("#1f9e89"));
	const FLinearColor Dark = BerlinStyle::Hex(TEXT("#22252b"));
	ScooterSet.Init(this, ScooterRoot, true);
	ScooterSet.Add(EBerlinShape::Cube, FTransform(FRotator::ZeroRotator, FVector(0, 0, 16), FVector(1.05, 0.2, 0.06)), Teal, 0.f, 0.4f);
	ScooterSet.Add(EBerlinShape::Cube, FTransform(FRotator::ZeroRotator, FVector(52, 0, 112), FVector(0.06, 0.56, 0.05)), Dark);
	ScooterSet.Add(EBerlinShape::Cylinder, FTransform(FRotator(-12, 0, 0), FVector(46, 0, 62), FVector(0.06, 0.06, 1.0)), Teal, 0.f, 0.4f);
	ScooterSet.Add(EBerlinShape::Cylinder, FTransform(FRotator(0, 0, 90), FVector(52, 0, 11), FVector(0.22, 0.22, 0.06)), Dark);
	ScooterSet.Add(EBerlinShape::Cylinder, FTransform(FRotator(0, 0, 90), FVector(-50, 0, 11), FVector(0.22, 0.22, 0.06)), Dark);
	ScooterSet.Add(EBerlinShape::Sphere, FTransform(FRotator::ZeroRotator, FVector(56, 0, 98), FVector(0.07)), FLinearColor::White, 4.f);
	ScooterSet.MarkDirty();
}

void AJourneyPawn::PoseRider(const FTransform& Frame, EJourneyMode Mode, float Phase, float Lean)
{
	RiderRoot->SetWorldTransform(Frame);
	const bool bVisible = Mode != EJourneyMode::Train && (!Path || Path->bShowRider);
	RiderRoot->SetVisibility(bVisible, true);
	if (!bVisible)
	{
		return;
	}

	const bool bScooter = Mode == EJourneyMode::Scooter;
	const float Deck = bScooter ? 19.f : 0.f;
	const float Swing = bScooter ? 0.f : FMath::Sin(Phase) * 30.f;
	const float Bob = bScooter ? 0.f : FMath::Abs(FMath::Cos(Phase)) * 3.f;
	const FQuat Body = FRotator(bScooter ? -6.f - Lean : 0.f, 0.f, 0.f).Quaternion();
	const FVector Up(0, 0, Deck + Bob);

	auto Limb = [&](const FVector& Pivot, float Pitch, const FVector& Size)
	{
		const FQuat Q = Body * FRotator(Pitch, 0.f, 0.f).Quaternion();
		const FVector Center = Up + Body.RotateVector(Pivot) + Q.RotateVector(FVector(0, 0, -Size.Z * 0.5f));
		return FTransform(Q, Center, Size / 100.f);
	};
	auto Foot = [&](const FVector& Pivot, float Pitch, float LegLen)
	{
		const FQuat Q = Body * FRotator(Pitch, 0.f, 0.f).Quaternion();
		const FVector Ankle = Up + Body.RotateVector(Pivot) + Q.RotateVector(FVector(0, 0, -LegLen));
		return FTransform(FQuat(Body), Ankle + FVector(6, 0, 3), FVector(0.26, 0.12, 0.08));
	};

	const float LegL = bScooter ? 6.f : Swing;
	const float LegR = bScooter ? -4.f : -Swing;
	const float ArmL = bScooter ? 58.f : -Swing * 0.8f;
	const float ArmR = bScooter ? 58.f : Swing * 0.8f;

	RiderSet.SetTransform(EBerlinShape::Cube, 0, Limb(FVector(0, -9, 90), LegL, FVector(15, 15, 88)));
	RiderSet.SetTransform(EBerlinShape::Cube, 1, Limb(FVector(0, 9, 90), LegR, FVector(15, 15, 88)));
	RiderSet.SetTransform(EBerlinShape::Cube, 2, Limb(FVector(0, -25, 150), ArmL, FVector(10, 10, 64)));
	RiderSet.SetTransform(EBerlinShape::Cube, 3, Limb(FVector(0, 25, 150), ArmR, FVector(10, 10, 64)));
	RiderSet.SetTransform(EBerlinShape::Cube, 4, Foot(FVector(0, -9, 90), LegL, 88.f));
	RiderSet.SetTransform(EBerlinShape::Cube, 5, Foot(FVector(0, 9, 90), LegR, 88.f));
	RiderSet.SetTransform(EBerlinShape::Cube, 6, Limb(FVector(0, -25, 152), ArmL, FVector(14, 14, 22)));
	RiderSet.SetTransform(EBerlinShape::Cube, 7, Limb(FVector(0, 25, 152), ArmR, FVector(14, 14, 22)));
	RiderSet.SetTransform(EBerlinShape::Cylinder, 0, FTransform(Body, Up + Body.RotateVector(FVector(0, 0, 121)), FVector(0.46, 0.34, 0.64)));
	RiderSet.SetTransform(EBerlinShape::Sphere, 0, FTransform(Body, Up + Body.RotateVector(FVector(0, 0, 171)), FVector(0.27)));
	RiderSet.SetTransform(EBerlinShape::Sphere, 1, FTransform(Body, Up + Body.RotateVector(FVector(-3, 0, 180)), FVector(0.27, 0.27, 0.18)));
	RiderSet.MarkInstancesDirty();
}

// ---------------------------------------------------------------------------------------------------------------

FTransform AJourneyPawn::FrameAt(float D, bool bKeepPitch) const
{
	const USplineComponent* S = Path->Spline;
	const FVector Loc = S->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
	FVector Dir = S->GetDirectionAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
	if (!bKeepPitch)
	{
		Dir.Z = 0.0;
	}
	Dir = Dir.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	return FTransform(Dir.Rotation(), Loc);
}

// ---------------------------------------------------------------------------------------------------------------
// The gate's greeting

void AJourneyPawn::SetupAvatar()
{
	if (!Path || Path->HoldPoint < 0 || !Path->AvatarMesh || !GetWorld() || IsClean())      // filming: nobody past the bench
	{
		return;
	}
	HoldDistance = Path->PointDistance(Path->HoldPoint);
	Avatar = GetWorld()->SpawnActor<AJourneyAvatar>();
	if (!Avatar)
	{
		return;
	}
	Avatar->SetActorScale3D(FVector(Path->AvatarScale));
	Avatar->Setup(Path->AvatarMesh, Path->AvatarIdle, Path->AvatarWalk, Path->AvatarWave, Path->AvatarMaterials, Path->SparkMesh, Path->SparkMaterials);
	Avatar->SetActorHiddenInGame(true);

	// He gathers out of the air in the middle passage, facing the camera.
	const FTransform Hold = FrameAt(HoldDistance, false);
	WalkTo = Path->AvatarStand;
	FaceYaw = (Hold.GetLocation() - WalkTo).GetSafeNormal2D().Rotation().Yaw;
	AppearClock = -1.f;
	WaveClock = 100.f;

	Gate = EGate::Waiting;
	// Reviews and a start past the gate skip the walk: he is already standing there.
	if (FrozenWalk < 0.f && (Distance > HoldDistance + 1.f || Shots.Num() > 0))
	{
		FinishGate();
	}
}

void AJourneyPawn::FinishGate()
{
	Gate = EGate::Done;
	GateReveal = 1.f;
	GateTime = 10.f;
	AppearClock = 100.f;
	AvatarWalk = 0.f;
	if (Avatar)
	{
		Avatar->SetActorHiddenInGame(false);
	}
}

void AJourneyPawn::PlaceAvatar(const FVector& Location, float FacingYaw)
{
	AvatarYaw = FacingYaw;
	// Lifted so the soles of his boots, not the mesh's origin, are on the ground.
	const FVector Lift(0.0, 0.0, Avatar->GetSoleDepth() * Path->AvatarScale);
	Avatar->SetActorLocationAndRotation(Location + Lift, FRotator(0.f, FacingYaw + Path->AvatarMeshYaw, 0.f));
}

void AJourneyPawn::UpdateAvatar(float DeltaSeconds)
{
	if (Gate == EGate::None || !Avatar)
	{
		return;
	}
	GateTime += DeltaSeconds;
	WaveClock += DeltaSeconds;
	FVector Location = WalkTo;
	bool bLooks = false;

	if (Gate == EGate::Waiting)
	{
		if (Distance < HoldDistance - 480.f)
		{
			return;
		}
		Gate = EGate::Appearing;
		GateTime = 0.f;
		AppearClock = 0.f;
		AvatarWalk = 0.f;
		Avatar->SetActorHiddenInGame(false);
	}
	if (AppearClock >= 0.f && AppearClock < 50.f)
	{
		// -GateWalk=0.5 holds the gathering half way, for a look at it.
		AppearClock = FrozenWalk >= 0.f ? FrozenWalk * AJourneyAvatar::AppearSeconds : AppearClock + DeltaSeconds;
	}
	if (Gate == EGate::Appearing)
	{
		AvatarYaw = FaceYaw;
		bLooks = true;
		// Whole: the greeting's text comes up, and he raises his hand with it.
		if (FrozenWalk < 0.f && AppearClock >= AJourneyAvatar::AppearSeconds)
		{
			Gate = EGate::Greeting;
			GateTime = 0.f;
			WaveClock = 0.f;
		}
	}
	else
	{
		AvatarWalk = FMath::FInterpTo(AvatarWalk, 0.f, DeltaSeconds, 6.f);
		GateReveal = FMath::Min(1.f, GateReveal + DeltaSeconds * 1.5f);
		AvatarYaw = FaceYaw;
		bLooks = true;
		if (Gate == EGate::Greeting && GateTime > 0.4f)
		{
			Gate = EGate::Done;
			GateTime = 0.f;
			IdleTime = 0.f;
		}
		// Once the camera is well down the avenue he is waiting where the ride ends (and back, if it returns).
		if (Gate == EGate::Done && Path->bAvatarAtEnd)
		{
			const bool bWant = Distance > HoldDistance + (bAvatarAtEnd ? 6000.f : 9000.f);
			if (bWant != bAvatarAtEnd)
			{
				bAvatarAtEnd = bWant;
				AvatarLook = 0.f;
			}
			if (bAvatarAtEnd)
			{
				Location = Path->AvatarEnd;
				AvatarYaw = Path->AvatarEndYaw;
			}
		}
	}
	PlaceAvatar(Location, AvatarYaw);

	// At the end of the ride he waves once more, as the ways to get in touch come up.
	const bool bNearEnd = bAvatarAtEnd && Distance > Path->Length() - 2600.f;
	if (bNearEnd && !bEndWaved)
	{
		WaveClock = 0.f;
	}
	bEndWaved = bNearEnd || (bEndWaved && Distance > Path->Length() - 4200.f);
	static const bool bReviewWave = FParse::Param(FCommandLine::Get(), TEXT("Wave"));      // review aid: hand held up
	static float ReviewWaveAt = -1.f;                                                       // -WaveAt=1.5: that moment of it
	static const bool bReviewWaveAt = FParse::Value(FCommandLine::Get(), TEXT("WaveAt="), ReviewWaveAt);
	if (bReviewWave || bReviewWaveAt)
	{
		WaveClock = bReviewWaveAt ? ReviewWaveAt : 2.2f;
	}
	const float Wave = SmoothStep01(WaveClock / 0.35f) * (1.f - SmoothStep01((WaveClock - 2.3f) / 0.5f));

	// His head follows the camera while it is in front of him or beside him.
	float Look = 0.f;
	if (bLooks)
	{
		const float To = (CamLocation - Location).GetSafeNormal2D().Rotation().Yaw;
		const float Delta = FMath::FindDeltaAngleDegrees(AvatarYaw, To);
		Look = FMath::Abs(Delta) < 120.f ? FMath::Clamp(Delta, -72.f, 72.f) : 0.f;
	}
	AvatarLook = FMath::FInterpTo(AvatarLook, Look, DeltaSeconds, 3.5f);
	Avatar->Pose(DeltaSeconds, AvatarWalk, AvatarPhase, AvatarLook, Wave, WaveClock);
	Avatar->SetAppear(AppearClock);
}

// ---------------------------------------------------------------------------------------------------------------
// Letters in the world, and the overlay's card

void AJourneyPawn::BuildWorldTexts()
{
	if (!Path || Path->Length() <= 0.f)
	{
		return;
	}
	const USplineComponent* S = Path->Spline;
	const float Length = Path->Length();
	// The title's mesh reads along its +X with +Y up and its face at Z = 0. Stood up, its X runs to the viewer's
	// right, its Y up, and its Z away from the viewer: in the frame whose X looks at the viewer, that is
	// X -> -Y, Y -> +Z, Z -> -X.
	const FQuat StandUp(FMatrix(FPlane(0, -1, 0, 0), FPlane(0, 0, 1, 0), FPlane(-1, 0, 0, 0), FPlane(0, 0, 0, 1)));
	WorldTexts.SetNum(Path->Cards.Num());
	for (int32 I = 0; I < Path->Cards.Num(); ++I)
	{
		const FJourneyCard& C = Path->Cards[I];
		if (!C.WorldMesh)
		{
			continue;
		}
		FWorldText& T = WorldTexts[I];
		T.Along = C.At + C.WorldAhead;
		const float D = FMath::Clamp(T.Along, 0.f, Length);
		FVector Dir = S->GetDirectionAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
		Dir.Z = 0.0;
		Dir = Dir.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		const FVector Right = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal();
		T.Location = S->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World) + Dir * (T.Along - D)
			+ Right * C.WorldSide + FVector(0.0, 0.0, C.WorldHeight);
		// The face looks back down the route, toward the camera.
		T.Rotation = FRotator(C.WorldPitch, (-Dir).Rotation().Yaw + C.WorldYaw, 0.f).Quaternion() * StandUp;
		T.Sink = C.WorldHeight + C.WorldMesh->GetBounds().BoxExtent.Y + 40.f;
		if (C.bWorldOnGround)
		{
			T.Location.Z -= C.WorldHeight;
			T.Rotation = FRotator(0.f, Dir.Rotation().Yaw + C.WorldYaw, 0.f).Quaternion();
			T.Sink = 0.f;
		}

		UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		M->SetupAttachment(RootComponent);
		M->SetUsingAbsoluteLocation(true);
		M->SetUsingAbsoluteRotation(true);
		M->SetUsingAbsoluteScale(true);
		M->SetMobility(EComponentMobility::Movable);
		M->SetStaticMesh(C.WorldMesh);
		M->SetCastShadow(false);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetVisibility(false);
		M->RegisterComponent();
		M->SetWorldLocationAndRotation(T.Location, T.Rotation);
		T.Mesh = M;
		TextComponents.Add(M);
		if (C.WorldMarker)
		{
			UStaticMeshComponent* K = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
			K->SetupAttachment(RootComponent);
			K->SetUsingAbsoluteLocation(true);
			K->SetUsingAbsoluteRotation(true);
			K->SetUsingAbsoluteScale(true);
			K->SetMobility(EComponentMobility::Movable);
			K->SetStaticMesh(C.WorldMarker);
			K->SetCastShadow(false);
			K->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			K->SetVisibility(false);
			K->RegisterComponent();
			K->SetWorldLocationAndRotation(T.Location - FVector(0.0, 0.0, C.WorldHeight) - Right * C.WorldSide, FRotator(0.f, Dir.Rotation().Yaw, 0.f));
			// Its ring (slot 0) and its glows (the rest) are turned up or down with the look.
			for (int32 Slot = 0; Slot < K->GetNumMaterials(); ++Slot)
			{
				if (UMaterialInstanceDynamic* Glow = K->CreateDynamicMaterialInstance(Slot))
				{
					if (Slot == 0)
					{
						Glow->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("EmissiveStrength")), MarkerRingBase);
						MarkerRings.Add(Glow);
					}
					else
					{
						MarkerGlows.Add(Glow);
					}
				}
			}
			T.Marker = K;
			TextComponents.Add(K);
		}
	}
}

void AJourneyPawn::UpdateWorldTexts(float DeltaSeconds)
{
	if (!Path)
	{
		return;
	}
	for (int32 I = 0; I < WorldTexts.Num(); ++I)
	{
		FWorldText& T = WorldTexts[I];
		if (!T.Mesh)
		{
			continue;
		}
		const FJourneyCard& C = Path->Cards[I];
		// They rise out of the ground as the camera comes within WorldReveal of them, hang there while it rides up
		// and under, and are put away once they are behind it.
		const float Ahead = T.Along - Distance;
		float A = Ahead > -250.f ? SmoothStep01((C.WorldReveal - Ahead) / 1100.f) : 0.f;
		if (C.bWorldOnGround)
		{
			// Street furniture: there whenever the camera is within sight of it, and until it is well behind.
			A = Ahead > -4000.f && Ahead < 16000.f ? 1.f : 0.f;
		}
		if (C.bWaitsForAvatar)
		{
			A *= GateReveal;
		}
		if (IsClean())
		{
			A = 0.f;                               // filming: nothing written in the world
		}
		if (T.Marker)
		{
			// The checkpoint is there from far off, before its title has risen, and until it is behind the camera.
			T.Marker->SetVisibility(Ahead > -400.f && Ahead < 14000.f && !IsClean());
		}
		if (FMath::IsNearlyEqual(A, T.Shown, 0.0005f))
		{
			continue;
		}
		T.Shown = A;
		T.Mesh->SetVisibility(A > 0.001f);
		// Ease out: quick at first, settling into place.
		const float Up = 1.f - FMath::Square(1.f - A);
		T.Mesh->SetWorldLocation(T.Location - FVector(0.0, 0.0, (1.f - Up) * T.Sink));
	}
}

void AJourneyPawn::UpdateCard(float DeltaSeconds)
{
	if (!Path)
	{
		return;
	}
	int32 Active = INDEX_NONE;
	for (int32 I = 0; I < Path->Cards.Num(); ++I)
	{
		const FJourneyCard& C = Path->Cards[I];
		if (!C.Title.IsEmpty() && Distance >= C.At - C.Lead && Distance <= C.At + C.Trail && (!C.bWaitsForAvatar || GateReveal > 0.f))
		{
			Active = I;
		}
	}
	if (ShownCard != Active)
	{
		CardAlpha = FMath::Max(0.f, CardAlpha - DeltaSeconds * 5.f);
		if (CardAlpha <= 0.f)
		{
			ShownCard = Active;
			CardOverride = 0;
			Page = 0;
		}
	}
	else if (ShownCard != INDEX_NONE)
	{
		CardAlpha = FMath::Min(1.f, CardAlpha + DeltaSeconds * 2.6f);
	}
}

namespace
{
	/** For filming the place: nothing drawn over it and nothing written in it, and nobody past the bench. Asked for
	 *  with ?clean in the page's address (or -Clean on the desktop). */
	bool IsClean()
	{
		static int32 Clean = -1;
		if (Clean < 0)
		{
			Clean = FParse::Param(FCommandLine::Get(), TEXT("Clean")) ? 1 : 0;
#if PLATFORM_WASM
			Clean = MAIN_THREAD_EM_ASM_INT({ try { return /[?&]clean(=|&|$)/.test(location.search) ? 1 : 0; } catch (e) { return 0; } }) ? 1 : Clean;
#endif
		}
		return Clean == 1;
	}

	/** Tells the page something happened (the page's shell script plays videos and music): a DOM event with a string. */
	void PageEvent(const char* Name, const FString& Detail)
	{
#if PLATFORM_WASM
		MAIN_THREAD_EM_ASM({
			try { window.dispatchEvent(new CustomEvent(UTF8ToString($0), { detail: UTF8ToString($1) })); } catch (e) {}
		}, Name, TCHAR_TO_UTF8(*Detail));
#endif
	}
}

void AJourneyPawn::TogglePerf()
{
	bPerf = !bPerf;
	PerfTime = 0.f;
	PerfFrames = 0;
	PageEvent("journey-fps", bPerf ? TEXT("...") : TEXT(""));
}

void AJourneyPawn::PerfSwitch(int32 Bit)
{
	if (!bPerf)
	{
		return;
	}
	PerfOff ^= 1 << Bit;
	for (TActorIterator<ASnowfall> It(GetWorld()); It; ++It)
	{
		const bool bFar = It->FlakeMaterial && It->FlakeMaterial->GetName().Contains(TEXT("SnowFar"));
		It->SetActorHiddenInGame((PerfOff & (bFar ? 1 : 2)) != 0);
	}
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		const UStaticMeshComponent* C = It->GetStaticMeshComponent();
		if (It->ActorHasTag(TEXT("Tower")) && C && C->GetStaticMesh() && C->GetStaticMesh()->GetName() == TEXT("Sphere"))
		{
			It->SetActorHiddenInGame((PerfOff & 4) != 0);
		}
	}
	for (TActorIterator<ALight> It(GetWorld()); It; ++It)
	{
		if (It->IsA<APointLight>())                        // spot lights are point lights too
		{
			It->GetLightComponent()->SetVisibility((PerfOff & 8) == 0);
		}
	}
}

void AJourneyPawn::TickPerf()
{
	// The frame rate as the game itself counts it, once a second: to the page (which shows it), and to the log.
	static const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("Bench"));
	if (IsClean() && Path && Path->Length() > 1.f)
	{
		// Filming: the page is told how far along the camera is, five times a second, so it knows when to stop.
		CleanTime += float(FApp::GetDeltaTime());
		if (CleanTime > 0.2f)
		{
			CleanTime = 0.f;
			PageEvent("journey-at", FString::Printf(TEXT("%.5f"), Distance / Path->Length()));
		}
	}
	if (!bPerf && !bLog)
	{
		return;
	}
	PerfTime += float(FApp::GetDeltaTime());
	++PerfFrames;
	if (PerfTime < 1.f)
	{
		return;
	}
	const FString Line = FString::Printf(TEXT("%.0f fps  %.1f ms  off:%s%s%s%s"), PerfFrames / PerfTime, 1000.f * PerfTime / PerfFrames,
		(PerfOff & 1) ? TEXT(" far-snow") : TEXT(""), (PerfOff & 2) ? TEXT(" near-snow") : TEXT(""), (PerfOff & 4) ? TEXT(" clouds") : TEXT(""),
		(PerfOff & 8) ? TEXT(" lights") : TEXT(""));
	PerfTime = 0.f;
	PerfFrames = 0;
	if (bPerf)
	{
		PageEvent("journey-fps", Line);
	}
	if (bLog)
	{
		UE_LOG(LogTemp, Display, TEXT("JOURNEYBENCH %.0f cm: %s"), Distance, *Line);
	}
}

void AJourneyPawn::OpenAddress(const FString& Url)
{
#if PLATFORM_WASM
	// The page opens it (a new tab, or a link to click if the browser blocks that); it also knows files beside it.
	PageEvent("journey-link", Url);
#else
	FPlatformProcess::LaunchURL(*Url, nullptr, nullptr);
#endif
}

int32 AJourneyPawn::NumPages() const
{
	const FJourneyCard* C = GetShownCard();
	return C ? C->Pages.Num() : 0;
}

void AJourneyPawn::TurnPage(int32 By)
{
	const int32 Num = NumPages();
	if (Num > 1 && IsCardOpen())
	{
		Page = ((Page + By) % Num + Num) % Num;
	}
}

void AJourneyPawn::OpenVideo()
{
	const FJourneyCard* C = GetShownCard();
	if (!C || !IsCardOpen())
	{
		return;
	}
	const FString Url = C->Pages.IsValidIndex(Page) ? C->Pages[Page].Video : C->Video;
	if (Url.IsEmpty())
	{
		return;
	}
#if PLATFORM_WASM
	PageEvent("journey-video", Url);       // the page plays it over the view
#else
	FPlatformProcess::LaunchURL(*Url, nullptr, nullptr);
#endif
}

void AJourneyPawn::OpenPage()
{
	const FJourneyCard* C = GetShownCard();
	if (C && IsCardOpen())
	{
		const FString Url = C->Pages.IsValidIndex(Page) ? C->Pages[Page].Link : C->Link;
		if (!Url.IsEmpty())
		{
			OpenAddress(Url);
		}
	}
}

void AJourneyPawn::ToggleMusic()
{
	bMusic = !bMusic;
	PageEvent("journey-music", bMusic ? TEXT("1") : TEXT("0"));
}

void AJourneyPawn::JumpTo(float NewDistance)
{
	if (Path)
	{
		JumpTarget = FMath::Clamp(NewDistance, 0.f, Path->Length());
		CardOverride = 0;
	}
}

void AJourneyPawn::GoHome()
{
	bMenuOpen = false;
	JumpTo(0.f);
}

void AJourneyPawn::GoToChapter(int32 Index)
{
	if (!Path || !Path->Chapters.IsValidIndex(Index))
	{
		return;
	}
	bMenuOpen = false;
	// The first chapter is the greeting at the gate: a little short of it, so he walks in as the camera arrives.
	float To = Path->Chapters[Index].Start;
	if (Index == 0)
	{
		To = Gate != EGate::None ? HoldDistance - (Gate == EGate::Done ? 0.f : 700.f) : 0.f;
	}
	else
	{
		// Otherwise the chapter's first stop.
		float Best = TNumericLimits<float>::Max();
		for (const FJourneyCard& C : Path->Cards)
		{
			if (!C.Title.IsEmpty() && C.At >= Path->Chapters[Index].Start - 1.f && C.At < Best)
			{
				Best = C.At;
			}
		}
		To = Best < TNumericLimits<float>::Max() ? Best : To;
	}
	JumpTo(To);
	if (Index == 0 && Gate != EGate::Done)
	{
		// From there the camera walks the last steps to the hold by itself.
		PendingTarget = HoldDistance;
	}
}

bool AJourneyPawn::CanCardOpen() const
{
	const FJourneyCard* C = GetShownCard();
	return C && (!C->Meta.IsEmpty() || !C->Body.IsEmpty() || C->Rows.Num() > 0 || C->Pages.Num() > 0);
}

bool AJourneyPawn::IsCardOpen() const
{
	const FJourneyCard* C = GetShownCard();
	if (!C || !CanCardOpen())
	{
		return false;
	}
	if (CardOverride != 0)
	{
		return CardOverride > 0;
	}
	// Stopped: no scrolling for a moment and the camera has caught up with where it was sent.
	const bool bStopped = IdleTime > 0.45f && FMath::Abs(TargetDistance - Distance) < 40.f;
	static const bool bReviewOpen = FParse::Param(FCommandLine::Get(), TEXT("CardsOpen"));   // review aid
	return bReviewOpen || (C->bOpensWhenStopped && bStopped);
}

void AJourneyPawn::ToggleCard()
{
	// The visitor's choice holds until the card changes, also against a card that opens by itself.
	if (CanCardOpen())
	{
		CardOverride = IsCardOpen() ? -1 : 1;
	}
}

void AJourneyPawn::OpenLink(int32 Index)
{
	const FJourneyCard* C = GetShownCard();
	if (C && C->Links.IsValidIndex(Index) && !C->Links[Index].Url.IsEmpty())
	{
		OpenAddress(C->Links[Index].Url);
	}
}

const FJourneyCard* AJourneyPawn::GetShownCard() const
{
	return Path && Path->Cards.IsValidIndex(ShownCard) ? &Path->Cards[ShownCard] : nullptr;
}

int32 AJourneyPawn::GetChapter() const
{
	int32 Found = 0;
	if (Path)
	{
		for (int32 I = 0; I < Path->Chapters.Num(); ++I)
		{
			if (Distance + 1.f >= Path->Chapters[I].Start)
			{
				Found = I;
			}
		}
	}
	return Found;
}

float AJourneyPawn::GetChapterProgress(int32 Index) const
{
	if (!Path || !Path->Chapters.IsValidIndex(Index))
	{
		return 0.f;
	}
	const float Start = Path->Chapters[Index].Start;
	const float End = Path->Chapters.IsValidIndex(Index + 1) ? Path->Chapters[Index + 1].Start : Path->Length();
	return FMath::Clamp((Distance - Start) / FMath::Max(1.f, End - Start), 0.f, 1.f);
}

float AJourneyPawn::GetHintAlpha() const
{
	float A = GetIntroAlpha();
	// At the gate it comes back once he has said hello, to say the way is open.
	if (Gate == EGate::Done && FMath::Abs(Distance - HoldDistance) < 80.f)
	{
		A = FMath::Max(A, SmoothStep01((GateTime - 0.3f) / 0.8f));
	}
	const float Time = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	return A * (0.72f + 0.28f * FMath::Sin(Time * 2.4f));
}

float AJourneyPawn::GetIntroAlpha() const
{
	return 1.f - SmoothStep01((Distance - 300.f) / 1400.f);
}

float AJourneyPawn::GetRideAlpha() const
{
	return 1.f - GetIntroAlpha();
}

float AJourneyPawn::GetLabelAlpha() const
{
	if (LabelIndex < 0)
	{
		return 0.f;
	}
	return SmoothStep01(TimeSinceLabel / 0.8f) * (1.f - SmoothStep01((TimeSinceLabel - 7.f) / 1.5f) * 0.55f);
}

TOptional<float> AJourneyPawn::GetProgress() const
{
	return Path && Path->Length() > 0.f ? Distance / Path->Length() : 0.f;
}

void AJourneyPawn::UpdateLabel()
{
	int32 Found = -1;
	for (int32 I = 0; I < Path->Labels.Num(); ++I)
	{
		// A place is named from where it is reached until the camera is well past it.
		const float At = Path->PointDistance(Path->Labels[I].AtPoint);
		if (Distance + 150.f >= At && Distance <= At + 9000.f)
		{
			Found = I;
		}
	}
	if (Found != LabelIndex)
	{
		LabelIndex = Found;
		TimeSinceLabel = 0.f;
		LabelTitle = Found >= 0 ? Path->Labels[Found].Title : FString();
	}
}

void AJourneyPawn::TickShots(float DeltaSeconds)
{
	if (!Path || !Shots.IsValidIndex(ShotIndex))
	{
		return;
	}
#if WITH_EDITOR
	if ((GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
		|| FAssetCompilingManager::Get().GetNumRemainingAssets() > 0)
	{
		ShotTimer = 0.f;
		return;
	}
#endif
	// Up to 1 a shot is a fraction of the route; larger values are centimetres along it.
	const float Want = Shots[ShotIndex] > 1.5f ? FMath::Min(Shots[ShotIndex], Path->Length()) : Shots[ShotIndex] * Path->Length();
	if (!FMath::IsNearlyEqual(TargetDistance, Want))
	{
		// Jump there, then let the camera and light settle.
		Distance = TargetDistance = Want;
		bCameraInitialised = false;
		ShotTimer = 0.f;
		return;
	}
	ShotTimer += DeltaSeconds;
	if (ShotTimer > 2.5f && ShotTimer - DeltaSeconds <= 2.5f)
	{
		const FString File = ShotDir / FString::Printf(TEXT("shot_%02d_%03d.png"), ShotIndex, FMath::RoundToInt(Want / Path->Length() * 1000.f));
		FScreenshotRequest::RequestScreenshot(File, /*bShowUI*/ true, /*bAddFilenameSuffix*/ false);
		UE_LOG(LogTemp, Display, TEXT("JOURNEY SHOT %s at %.0f cm: camera %s rot %s fov %.1f"), *File, Distance,
			*CamLocation.ToString(), *CamRotation.ToString(), Camera ? Camera->FieldOfView : -1.f);
	}
	if (ShotTimer > 3.5f)
	{
		++ShotIndex;
		ShotTimer = 0.f;
		if (!Shots.IsValidIndex(ShotIndex))
		{
			UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
		}
	}
}

void AJourneyPawn::TickLab(float DeltaSeconds)
{
#if WITH_EDITOR
	if ((GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
		|| FAssetCompilingManager::Get().GetNumRemainingAssets() > 0)
	{
		LabTimer = 0.f;
		return;
	}
#endif
	SetActorLocationAndRotation(LabPoses[LabIndex].GetLocation(), LabPoses[LabIndex].Rotator());
	if (Camera)
	{
		Camera->SetFieldOfView(LabFovs[LabIndex]);
	}
	LabTimer += DeltaSeconds;
	if (LabTimer > 3.0f && LabTimer - DeltaSeconds <= 3.0f)
	{
		const FString File = ShotDir / FString::Printf(TEXT("lab_%02d.png"), LabIndex);
		FScreenshotRequest::RequestScreenshot(File, /*bShowUI*/ false, /*bAddFilenameSuffix*/ false);
	}
	if (LabTimer > 4.0f)
	{
		LabTimer = 0.f;
		if (!LabPoses.IsValidIndex(++LabIndex))
		{
			LabIndex = -1;
			UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
		}
	}
}

void AJourneyPawn::TickFilm(float DeltaSeconds)
{
#if WITH_EDITOR
	if ((GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
		|| FAssetCompilingManager::Get().GetNumRemainingAssets() > 0)
	{
		FilmTimer = 0.f;
		return;
	}
#endif
	const FFilmClip& Clip = FilmClips[FilmIndex];
	// The light is the route's at this fraction of it (day at the start, night by the square).
	if (Path)
	{
		Distance = TargetDistance = FMath::Clamp(Clip.RouteAt, 0.f, 1.f) * Path->Length();
	}
	UpdateNight();
	// Held on the first frame for a few seconds (the snow and the textures settle), then one picture a frame.
	FilmTimer += DeltaSeconds;
	if (FilmFrame < 0 && FilmTimer > 4.f)
	{
		FilmFrame = 0;
	}
	const float T = FMath::Clamp(float(FMath::Max(FilmFrame, 0)) / float(Clip.Frames - 1), 0.f, 1.f);
	const FVector Loc = FMath::Lerp(Clip.From, Clip.To, T);
	const FVector Aim = FMath::Lerp(Clip.AimFrom, Clip.AimTo, T);
	SetActorLocationAndRotation(Loc, (Aim - Loc).Rotation());
	if (Camera)
	{
		Camera->SetFieldOfView(Clip.Fov);
	}
	if (FilmFrame < 0)
	{
		return;
	}
	const FString File = ShotDir / Clip.Name / FString::Printf(TEXT("f_%04d.png"), FilmFrame + 1);
	FScreenshotRequest::RequestScreenshot(File, /*bShowUI*/ false, /*bAddFilenameSuffix*/ false);
	if (++FilmFrame >= Clip.Frames)
	{
		FilmFrame = -1;
		FilmTimer = 0.f;
		if (!FilmClips.IsValidIndex(++FilmIndex))
		{
			FilmIndex = -1;
			UKismetSystemLibrary::QuitGame(this, nullptr, EQuitPreference::Quit, false);
		}
	}
}

void AJourneyPawn::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (FilmIndex >= 0)
	{
		TickFilm(DeltaSeconds);
		return;
	}
	if (LabIndex >= 0)
	{
		TickLab(DeltaSeconds);
		return;
	}
	TickShots(DeltaSeconds);
	TickPerf();
	TimeSinceLabel += DeltaSeconds;
	if (!Path || Path->Length() <= 0.f)
	{
		return;
	}

	// A jump from the menu: the view goes to black, the camera is moved while nothing can be seen, and it comes back.
	if (JumpTarget >= 0.f)
	{
		Fade = FMath::Min(1.f, Fade + DeltaSeconds * 4.5f);
		if (Fade >= 1.f)
		{
			Distance = TargetDistance = FMath::Clamp(JumpTarget, 0.f, Path->Length());
			JumpTarget = -1.f;
			if (PendingTarget >= 0.f)
			{
				TargetDistance = PendingTarget;
				PendingTarget = -1.f;
			}
			bCameraInitialised = false;
			DistanceSpeed = 0.f;
			CardAlpha = 0.f;
			if (Gate != EGate::None && Gate != EGate::Done && Distance > HoldDistance + 1.f)
			{
				FinishGate();
			}
		}
	}
	else
	{
		Fade = FMath::Max(0.f, Fade - DeltaSeconds * 2.2f);
	}
	// Until the avatar has walked in and turned round, the camera goes no further than the gate.
	if (Gate != EGate::None && Gate != EGate::Done)
	{
		TargetDistance = FMath::Min(TargetDistance, HoldDistance);
	}
	IdleTime += DeltaSeconds;
	const float Prev = Distance;
	// The camera's place follows the scrolling like a weight on a spring that never overshoots: it gathers speed
	// and loses it gradually, forward and back alike, instead of lurching off at each turn of the wheel.
	{
		const float Step = FMath::Min(DeltaSeconds, 0.1f);
		const float Omega = 2.f / FMath::Max(0.05f, 1.75f / FMath::Max(Smoothing, 0.1f));
		const float X = Omega * Step;
		const float Decay = 1.f / (1.f + X + 0.48f * X * X + 0.235f * X * X * X);
		const float Off = Distance - TargetDistance;
		const float Temp = (DistanceSpeed + Omega * Off) * Step;
		DistanceSpeed = (DistanceSpeed - Omega * Temp) * Decay;
		Distance = TargetDistance + (Off + Temp) * Decay;
	}
	const float Moved = Distance - Prev;
	WalkPhase += Moved / 24.f;
	UpdateLabel();
	UpdateLighting();
	UpdateNight();
	UpdateAvatar(DeltaSeconds);
	UpdateWorldTexts(DeltaSeconds);
	UpdateCard(DeltaSeconds);

	const int32 Stage = Path->StageAt(Distance);
	const FJourneyStage& Info = Path->Stages.IsValidIndex(Stage) ? Path->Stages[Stage] : FJourneyStage();

	// Scooter: parked at the start of its stage until the rider reaches it, left at the end afterwards.
	for (int32 I = 0; I < Path->Stages.Num(); ++I)
	{
		if (Path->Stages[I].Mode == EJourneyMode::Scooter)
		{
			const float D = FMath::Clamp(Distance, Path->StageStart(I), Path->StageEnd(I));
			FTransform F = FrameAt(D, false);
			F.AddToTranslation(F.GetRotation().RotateVector(FVector(Info.Mode == EJourneyMode::Scooter ? 4.f : 40.f, 0, 0)));
			ScooterRoot->SetWorldTransform(F);
			ScooterRoot->SetVisibility(Distance < Path->StageEnd(I) + 4000.f, true);
		}
		if (Path->Stages[I].Mode == EJourneyMode::Train && Train)
		{
			const float Start = Path->StageStart(I);
			const float End = Path->StageEnd(I);
			const float Head = FMath::Clamp(Distance, Start, End) + Train->CarLength * 0.5f + 150.f;
			for (int32 C = 0; C < Train->NumCars; ++C)
			{
				const float D = FMath::Clamp(Head - C * (Train->CarLength + Train->CarGap), 0.f, Path->Length());
				Train->SetCarWorldTransform(C, FrameAt(D, true));
			}
		}
	}

	// Rider.
	const FTransform Frame = FrameAt(Distance, false);
	const float Speed = DeltaSeconds > 0.f ? Moved / DeltaSeconds : 0.f;
	PoseRider(Frame, Info.Mode, WalkPhase, FMath::Clamp(Speed / 400.f, -4.f, 6.f));

	// Camera: blend toward the next stage's framing over the last stretch of this one.
	FVector Offset = Info.CameraOffset;
	float LookAhead = Info.LookAhead;
	float LookHeight = Info.LookHeight;
	float LookSide = Info.LookSide;
	float Fov = Info.FieldOfView;
	float Shift = Info.LensShift;
	float Cover = Info.CoverFit;
	if (Path->Stages.IsValidIndex(Stage + 1))
	{
		// Over the last stretch of a stage, and most of a short one: it shows its own framing where it begins, and the
		// change to the next is never crowded into a step or two.
		const float End = Path->StageEnd(Stage);
		const float Blend = FMath::Clamp(0.85f * (End - Path->StageStart(Stage)), 1.f, 1600.f);
		const float A = SmoothStep01((Distance - (End - Blend)) / Blend);
		Offset = FMath::Lerp(Offset, Path->Stages[Stage + 1].CameraOffset, A);
		LookAhead = FMath::Lerp(LookAhead, Path->Stages[Stage + 1].LookAhead, A);
		LookHeight = FMath::Lerp(LookHeight, Path->Stages[Stage + 1].LookHeight, A);
		LookSide = FMath::Lerp(LookSide, Path->Stages[Stage + 1].LookSide, A);
		Fov = FMath::Lerp(Fov, Path->Stages[Stage + 1].FieldOfView, A);
		Shift = FMath::Lerp(Shift, Path->Stages[Stage + 1].LensShift, A);
		Cover = FMath::Lerp(Cover, Path->Stages[Stage + 1].CoverFit, A);
	}
	CurrentLensShift = Shift;
	CurrentCoverFit = Cover;
	CurrentOffset = FMath::VInterpTo(CurrentOffset, Offset, DeltaSeconds, 2.5f);

	const FVector Fwd = Frame.GetRotation().GetForwardVector();
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
	const FVector Anchor = Frame.GetLocation();
	const FVector WantLoc = Anchor - Fwd * CurrentOffset.X + Right * CurrentOffset.Y + FVector(0, 0, CurrentOffset.Z);
	// Past the end of the route the look target carries on straight ahead, so the last stretch keeps looking down
	// the street instead of tipping up at a point right above the camera.
	const float LookAt = Distance + LookAhead;
	FVector LookBase = Path->Spline->GetLocationAtDistanceAlongSpline(FMath::Clamp(LookAt, 0.f, Path->Length()), ESplineCoordinateSpace::World);
	if (LookAt > Path->Length())
	{
		LookBase += Path->Spline->GetDirectionAtDistanceAlongSpline(Path->Length(), ESplineCoordinateSpace::World) * (LookAt - Path->Length());
	}
	const FVector Look = LookBase + FVector(0, 0, LookHeight) + Right * LookSide;
	const FRotator WantRot = (Look - WantLoc).Rotation();

	if (!bCameraInitialised)
	{
		CamLocation = WantLoc;
		CamRotation = WantRot;
		bCameraInitialised = true;
	}
	CamLocation = FMath::VInterpTo(CamLocation, WantLoc, DeltaSeconds, 9.f);
	CamRotation = FMath::RInterpTo(CamRotation, WantRot, DeltaSeconds, 5.f);
	SetActorLocationAndRotation(CamLocation, CamRotation);
	if (Camera)
	{
		Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView, Fov, DeltaSeconds, 3.f));
	}
}


void AJourneyPawn::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)
{
	Super::CalcCamera(DeltaTime, OutResult);
	if (CurrentLensShift == 0.f && CurrentCoverFit == 0.f)
	{
		return;
	}
	// The stage's framing is given for a 16:9 frame. A 16:9 picture that covers the window (CSS object-fit: cover)
	// is cropped left and right in a narrower window and top and bottom in a wider one; with CoverFit the view
	// follows it, so the opening view lines up with the loading screen's drawing in a window of any shape.
	// The engine's default (AspectRatio_MaintainYFOV) keeps the height of the view, which is already what a
	// covering picture does in a narrower window. In a wider one the width has to be kept instead.
	const float Reference = 16.f / 9.f;
	float Aspect = Reference;
	if (GEngine && GEngine->GameViewport)
	{
		FVector2D Size(16.0, 9.0);
		GEngine->GameViewport->GetViewportSize(Size);
		if (Size.X > 1.0 && Size.Y > 1.0)
		{
			Aspect = float(Size.X / Size.Y);
		}
	}
	const float Wide = Aspect / Reference;
	if (Wide <= 1.f)
	{
		// The lens shift is a share of the frame's height, which is unchanged.
		OutResult.OffCenterProjectionOffset.Y = CurrentLensShift;
		return;
	}
	// How much wider than the stage's field of view the view is: all of the extra width without CoverFit (the
	// engine's default), none of it with CoverFit.
	const float Spread = FMath::Lerp(Wide, 1.f, CurrentCoverFit);
	OutResult.AspectRatioAxisConstraint = AspectRatio_MaintainXFOV;
	OutResult.FOV = FMath::RadiansToDegrees(2.f * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(OutResult.FOV * 0.5f)) * Spread));
	// The frame is now less tall than the 16:9 one the shift was given for.
	OutResult.OffCenterProjectionOffset.Y = CurrentLensShift * Wide / Spread;
}
