# PLAN-WEB chapter illustration sources

The PNGs in [chapter-images](../../tools/plan_web/chapter-images/) come from two
sources. All except the four [KAMP-G images](#kamp-g-images) were generated for
PLAN-WEB-I-A with the built-in OpenAI ImageGen tool on 7 December 2026.
They are product assets for the campaign overview and its public planning
snapshots. The originals were resized to the delivery profile with their
alpha channels preserved. The set uses no third-party artwork or reference images.

Each generation used this prompt with the corresponding subject below.

> Use case: illustration-story. Asset: square transparent chapter illustration
> for a campaign-planning website displayed at 90px. Subject: [subject].
> Consistent field-guide spot art: softly layered colored pencil pigment with
> visible fine hatching and a fine dark graphite contour, restrained natural
> colors, clear recognizable compact silhouette and moderate detail. Center,
> whole motif visible with some transparent padding. True transparent background
> outside the drawing, no ground shadow, rectangular field, label, lettering,
> border or watermark.

| File stem | Subject |
| --- | --- |
| `nordeuropa` | A single white and rust-red lighthouse on a small rocky coastal outcrop |
| `suedeuropa` | One olive twig with silvery-green leaves and a few purple and green olives |
| `osteuropa` | One Eastern European painted Easter egg with red, blue and cream folk geometry |
| `nordafrika` | One date palm with a compact hint of sandy ground |
| `afrika-suedlich-sahara` | One stout baobab with a broad branching crown |
| `west-zentralasien` | One round felt yurt with a low domed roof and simple patterned door |
| `suedasien-himalaya` | A single Himalayan snow peak with one short line of prayer flags in front |
| `suedostasien-festland` | A single Southeast Asian carved temple gable with curved rising roof finials |
| `suedostasien-inselwelten` | One traditional Southeast Asian outrigger boat, three-quarter side view |
| `ozeanien-pazifik` | One arcing silver fern frond with clear leaflets |
| `nordamerika` | One standing American bison in profile |
| `mittelamerika-karibik` | One stepped Maya pyramid with a central stair and small summit temple |
| `suedamerika` | One black and yellow toucan with a warm orange bill perched on a short branch |
| `fantasy` | One small green curled-up sleeping dragon, small folded wings and curled tail |
| `science-fiction-alienwelten` | One small original retro-futuristic spacecraft angled in three-quarter view, blue-grey body and restrained copper details |

## KAMP-G images

Claude Code drew these four on 24 December 2026 for the split chapters. No image
model was used: a purpose-written Python script (NumPy, Pillow) composes each
motif from its own shapes, with directional pencil pigment, relief shading and
graphite contours, and reduces it to the same delivery profile. The set uses no
third-party artwork, photographs or reference images. The script is not part of
the repository.

| File stem | Subject |
| --- | --- |
| `westeuropa` | A Dutch tower windmill with brick base, gallery and four lattice sails |
| `mitteleuropa` | A carved Black Forest cuckoo clock with bird, leaves and two cone weights |
| `japan` | A red torii with dark top beam on a small patch of ground |
| `china-korea-mongolei` | A five-storey pagoda with green tiled roofs and golden finial |
