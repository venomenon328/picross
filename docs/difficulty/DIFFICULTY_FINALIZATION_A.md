# DIFFICULTY-FINALIZATION-A · Bestandsvergleich

Der vollständige registrierte Bestand umfasst 147 Rätsel. Der native Kataloglauf hat jede Definition unter V2 und V3 analysiert. Der unabhängige Verifier hat jede Ableitungsspur vollständig nachvollzogen und die Zielmatrix bestätigt. Der anschließende Abgleich hat Quellen, Methoden, Bundle-Dateien, Checked-Ergebnisse und ihre Hashbindungen je ID geprüft.

Gottesanbeterin, Käthe Kollwitz und Riesenweta erreichten das Paararbeitslimit des Standardlaufs. Die geprüften Wiederholungen verwendeten für Analyse und Verifikation jeweils 100 Millionen Paararbeitsschritte und 300 Sekunden als explizite Grenzen. Die vollständige Auswahl wurde mit den Checked-Ergebnissen aus diesen nativen Läufen gebunden.

Alle 147 exakten V2- und V3-Scores, Komponenten, Messwerte und Ableitungsspuren stimmen überein. Das gilt auch für die sieben numerischen Sensitivitätsszenarien je Rätsel. Die Grenzdiagnostik und Szenariostufen folgen den jeweiligen exakten Grenzen. Gegenüber V2 wechseln sechs Rätsel die Stufe, gegenüber den gespeicherten 0.4-Werten sind es 66.

| Bestand | L1 | L2 | L3 | L4 | L5 | Offen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | 43 | 26 | 16 | 46 | 16 | 0 |
| V2 | 49 | 31 | 28 | 29 | 10 | 0 |
| V3 | 46 | 33 | 29 | 27 | 12 | 0 |

| Vergleich | Stufenwechsel | Anzahl |
| --- | --- | ---: |
| 0.4 → V3 | L1 → L2 | 14 |
| 0.4 → V3 | L2 → L1 | 16 |
| 0.4 → V3 | L3 → L1 | 1 |
| 0.4 → V3 | L3 → L2 | 9 |
| 0.4 → V3 | L4 → L3 | 22 |
| 0.4 → V3 | L5 → L3 | 1 |
| 0.4 → V3 | L5 → L4 | 3 |
| V2 → V3 | L1 → L2 | 3 |
| V2 → V3 | L2 → L3 | 1 |
| V2 → V3 | L4 → L5 | 2 |

Der [Quellbestand](https://github.com/venomenon328/picross/tree/25e4c59296dab47093a89dc7973c735741bfd127/content/puzzles) und der [reproduzierbare V3-Übergangsstand](https://github.com/venomenon328/picross/commit/f006a3ac0dd51a6f4a055c161b386b06980c4e7a) binden den Vergleich an die native Analyse.

| Bindung | SHA-256 |
| --- | --- |
| V2-Katalogergebnis | `cdf6537f7d36228195d81505e883a83927e8d397eeaa9db3bb0963d2ba00f8a1` |
| V3-Katalogergebnis | `c090ef26b0adeaf937152ec71f26b3211d30ecfa58d03f55e361eb9fd1e68ab7` |
| V3-Methodendefinition | `b44bbd70f4de89691f8dbd9857a479a87620915073b05f56a77686a017c14ef1` |
| V3-Implementierungsbindung der Analyse | `b794ee1817a6b997f356e6be68b8608b63cf4facc300934de94fa0b1528be820` |

## Übernahme

Die explizite Methodenaktivierung hat ausschließlich den Default-Datensatz geschrieben. Die separate Katalogübernahme hat alle 147 Ratings, die Laufzeitprojektion und den gebundenen Bericht geschrieben. Der Readback hat das Rating samt Revision, kompakter Analyse und Hashbindungen je ID verglichen. Die übrigen Datensatz- und Laufzeitfelder sowie die referenzierten Definitionen blieben identisch. Die identische Wiederholung nach Entfernung des temporären Lesers ergab `no-op`. Bytes und Änderungszeiten aller Zielpfade blieben gleich. Eine Recovery-Prüfung bestätigte den abgeschlossenen Journalzustand.

[Übernahmebericht](../../content/difficulty/reports/difficulty-finalization-a/report.md) · [Kanonischer Bericht](../../content/difficulty/reports/difficulty-finalization-a/report.json)

## Ergebnisse je Rätsel

Die Brüche geben die gespeicherten 0.4-Scores und die gemeinsam reproduzierten V2- und V3-Scores exakt an. Die Stufen stammen aus den jeweiligen Methoden.

| ID | Rätsel | 0.4 | V2 | V3 | Score 0.4 | Score V2 und V3 |
| --- | --- | --- | --- | --- | ---: | ---: |
| `pz-00f37200bcee4d548e2c910ce551d077` | Drachenfrucht | L3 | L3 | L3 | 404825/150738 | 239387659429/97689181920 |
| `pz-023b50b44d1c4698a6e17e65b6ea4337` | Ho Chi Minh | L4 | L4 | L4 | 113173/33696 | 1004345819623459/306600772786560 |
| `pz-0e0cbecdf3204063b6d008ab7ce92141` | Balut | L1 | L2 | L2 | 436/1267 | 1860999526207/1505731586240 |
| `pz-1b7bf32b1fa140918c0692c90d998752` | Chupacabra | L4 | L4 | L4 | 545895/153296 | 3203808319912337/895878639274080 |
| `pz-1e9cdac1f83a49d5982f93ded09e58de` | Pentagramm | L4 | L3 | L3 | 392788/109779 | 92753460450259/31004764527360 |
| `pz-20219e14dbe242689b9ef06297828f34` | Windspiel | L2 | L1 | L1 | 416221/255360 | 109933212709/116759699840 |
| `pz-20ecf7747bbf40828238ec26d1207172` | Qualle | L5 | L5 | L5 | 9/2 | 9119190535801427/2106462129045120 |
| `pz-22969714393847e697e8169a8b688efd` | Klauenhammer | L4 | L3 | L3 | 294037/86768 | 16194389979/6356970752 |
| `pz-25d245061b0c49c190788de8e5d0e45b` | Kolibri | L4 | L3 | L3 | 503924/140985 | 11056648143/3694433600 |
| `pz-2a8481f61e6443bda174bd3da67c` | Brandenburger Tor | L2 | L2 | L2 | 551255/326784 | 61519539839/51567876800 |
| `pz-3a744ae1b7cb4d38b0ac29d030ef` | Knoblauch | L4 | L4 | L4 | 27521/7708 | 870058053757/267578749360 |
| `pz-3e97c042f0bf474e8608a84ea034c246` | Yin-Yang | L4 | L3 | L3 | 116699/32980 | 61294100537/22006053410 |
| `pz-419437f56aba4603bf7a84bf0b624ba5` | Huhn | L2 | L2 | L2 | 893/484 | 115401300523/100453514352 |
| `pz-49a9e539419b48119e8f5f506fcf6dc7` | Banane | L3 | L1 | L1 | 30587/14880 | 1862513/2065840 |
| `pz-51405ea1ad194507a60c9b6701d802f0` | Japanische Teekanne | L4 | L3 | L3 | 2549065/731104 | 650533523443/235943321900 |
| `pz-5ad1e06e19ab475baebc582d4999daa5` | Gecko | L2 | L1 | L1 | 50033/27520 | 1940364357/2092703360 |
| `pz-5f5a379b5abb4c979ee23f807aec9418` | Chocolate Hills | L1 | L2 | L2 | 23/84 | 13390856789/12543368320 |
| `pz-6d980b0285604e22b8ecfce205aa008b` | Webcam | L1 | L1 | L2 | 1/4 | 19269/19270 |
| `pz-72561c715dd741f9b0082c7ad24802c1` | Pfirsich | L1 | L2 | L2 | 77/124 | 170806188361/128481553440 |
| `pz-72eb9b188896440c8a9a833e803835ec` | Koboldmaki | L4 | L4 | L4 | 23459/6448 | 240750904227181/67747124739840 |
| `pz-7635c2e042e349fc90ad9ae55681de0f` | Seepferdchen | L3 | L2 | L2 | 135379/61568 | 479450560697/423116003050 |
| `pz-7ec3dcd94bf84e698691ef4b5839` | Erbse | L1 | L1 | L1 | 79/256 | 3173777063/3401208720 |
| `pz-82758295d5d34284bbae2716f64f` | Schachspringer | L2 | L1 | L1 | 711853/446080 | 4409613512251/5129673485040 |
| `pz-86d1d588a88a46e6ac1285f0097afbca` | Cầu Vàng | L1 | L2 | L2 | 99/196 | 372788191/283002720 |
| `pz-87bf2975c82540a399a3d0c7fa180a25` | Om | L5 | L5 | L5 | 9/2 | 8277280545363793/1879091954223900 |
| `pz-8ea7f3dacdcc428a9fcff7a735bc` | Efeutute | L4 | L4 | L4 | 12150751/3318672 | 2959219055019/812077972160 |
| `pz-8ecddf77e80c4543bf4ec714fe3d` | Warnemünde | L4 | L4 | L4 | 4039695/1134224 | 488046040463/143793974100 |
| `pz-985d36c1634644fbb2c8a0bf7de3aa9f` | Ingwer | L2 | L1 | L1 | 1301317/696960 | 1820047183/1934930844 |
| `pz-9a79befc7a834e2d9d5896a477328962` | Buntspecht | L1 | L1 | L2 | 139/342 | 4343269353269/4349119881600 |
| `pz-9be288b9b5104da88fc8464184647ae7` | Game Boy | L5 | L5 | L5 | 9/2 | 44832290232797/10858344789600 |
| `pz-9d08697a30c749258b742ac979de9def` | Petronas Towers | L3 | L3 | L3 | 158421/56840 | 457452762623/168730381638 |
| `pz-9f7c59054ebb4f3f861e2bce3034320e` | Game Gear | L2 | L2 | L2 | 6065/3864 | 1931486153/1598382240 |
| `pz-a13368590b744814915eb722f5b2c5f2` | Sonnenblume | L4 | L4 | L4 | 169259/48600 | 837990437569/255976459200 |
| `pz-a358a1bf1b994efcbebeb55abf825789` | Kaktus | L2 | L1 | L1 | 9653/5760 | 1770453503/2499993040 |
| `pz-ad7164c2302a42e5953f6779a1c7` | Bier | L4 | L3 | L3 | 401963/119680 | 953985474667/344919383160 |
| `pz-ada-lovelace` | Ada Lovelace | L4 | L4 | L4 | 715947/199804 | 5801681606687/1747091171100 |
| `pz-albert-einstein` | Albert Einstein | L4 | L4 | L4 | 240266/66539 | 171673310799059/53521114415340 |
| `pz-andenkondor` | Andenkondor | L3 | L2 | L2 | 3489/1504 | 8284632067/6525672700 |
| `pz-angkor-wat` | Angkor Wat | L1 | L1 | L2 | 623/1600 | 256915727/258952320 |
| `pz-axolotl` | Axolotl | L1 | L1 | L1 | 1/2 | 907435517/1119104560 |
| `pz-b180c25084a34b019f35ad2244f03c24` | José Rizal | L4 | L4 | L4 | 8413221/2437856 | 350154835586939/108727337722640 |
| `pz-b19a0ccbe3164e1c8fd97267e57dd454` | Fledermaus | L1 | L1 | L1 | 901/1984 | 106230643/161934080 |
| `pz-b3368aea28ac4a11bf09e0dc9c48` | Hamburger | L4 | L3 | L3 | 4995/1568 | 963503564/381355289 |
| `pz-b5e2302bf71445c09caac76bbc2a7075` | Carabao | L4 | L4 | L4 | 67839/18848 | 68962683757/20194957440 |
| `pz-b6f94e528b48444985d0561cb48a5bc7` | Ankh | L3 | L2 | L3 | 689831/255360 | 684461/368424 |
| `pz-baklava` | Baklava | L1 | L1 | L1 | 5/8 | 17435593533/22641661600 |
| `pz-banh-mi` | Bánh Mì | L1 | L1 | L1 | 137/360 | 1998957311/2147967360 |
| `pz-banjo` | Banjo | L3 | L2 | L2 | 169903/72320 | 31090500841/24723369440 |
| `pz-baobaballee` | Baobaballee | L4 | L3 | L3 | 17613/5152 | 405298068557/144465552280 |
| `pz-baseballhandschuh` | Baseballhandschuh | L1 | L2 | L2 | 2099/6380 | 4817689691/4013696610 |
| `pz-bd2783fcd3eb428c933d15259961cfcd` | Silbermöwe | L4 | L4 | L4 | 19497029/5444420 | 10989399002317343/3399219295803760 |
| `pz-birne` | Birne | L2 | L1 | L1 | 21553/12160 | 84439787/109006040 |
| `pz-bissap` | Bissap | L1 | L1 | L1 | 23/80 | 673389259/852098752 |
| `pz-borschtsch` | Borschtsch | L1 | L1 | L1 | 311/988 | 3826390471/5145355800 |
| `pz-c71563f1b8c940de998afdd62f09` | Stirnlappenbasilisk | L4 | L4 | L4 | 3632737/995400 | 228988581557/63610758288 |
| `pz-carrom` | Carrom | L4 | L4 | L4 | 8441/2340 | 1396890770/420148053 |
| `pz-clownfisch` | Clownfisch | L1 | L1 | L1 | 269/684 | 159060758099/317408549280 |
| `pz-d2d41fd0fc604172a7586f7f41c55320` | Lemmy Kilmister | L4 | L4 | L4 | 27965879/8068960 | 239020259916037/70144904524800 |
| `pz-d6cb06cb41854b1da84f0ba2f043aa14` | Jinja | L4 | L3 | L3 | 5393/1680 | 411540687/137856628 |
| `pz-d7e68d1138a3448c8b2a4b07e8632350` | Rote Nelke | L5 | L5 | L5 | 91582/19725 | 319534003938913/72839323326000 |
| `pz-d829eb9b83e94f9c9357ee5ab9c9e359` | Marie Curie | L4 | L4 | L4 | 124071/38048 | 1094669331787/361204350528 |
| `pz-dad34b8331914c909e8ded79491dac94` | Regenbogen | L4 | L4 | L4 | 157398401/43664580 | 6762329438063/2037037743200 |
| `pz-dallah` | Dallah | L4 | L3 | L3 | 200931/58400 | 23710225869847/9554949939600 |
| `pz-dattel` | Dattel | L1 | L1 | L1 | 91/324 | 24424351/42414840 |
| `pz-dbbebc72556d4f0c9a37ab69275480e9` | Giraffe | L4 | L3 | L3 | 780923/226855 | 908911673794127/327177732733040 |
| `pz-dbcf38395b9f4dda86c8b3d6cdae1f2c` | Chicken Adobo | L2 | L2 | L2 | 167/108 | 114172519/83250360 |
| `pz-djembe` | Djembé | L2 | L1 | L1 | 1423/832 | 759221/853944 |
| `pz-dromedar` | Dromedar | L3 | L2 | L2 | 281661/132728 | 198242611748/161357844375 |
| `pz-duduk` | Duduk | L5 | L4 | L4 | 9/2 | 728531/238896 |
| `pz-durian` | Durian | L3 | L2 | L2 | 81071/34314 | 7465554307/5721310476 |
| `pz-e2e5092925ce4821a9219be7816b5931` | Tomate | L1 | L1 | L1 | 37/110 | 177794123/378052400 |
| `pz-e45e2e0d67a34f6aa8368f477454` | Kölner Dom | L2 | L2 | L2 | 80845/46452 | 162649841731/113132777604 |
| `pz-eedd1fe72af54714908d5b5aff34` | Regenwurm | L3 | L2 | L2 | 27539/11235 | 7840767142781/5251503022500 |
| `pz-eisfischen` | Eisfischen | L1 | L2 | L2 | 1565/3444 | 1786435788/1761285995 |
| `pz-eisvogel` | Eisvogel | L1 | L1 | L1 | 107/220 | 3035693623/3588786880 |
| `pz-erdbeere` | Erdbeere | L1 | L1 | L1 | 229/396 | 1526856253/1638954240 |
| `pz-f68e79ef419a4322b68d06817b39330d` | Torii | L2 | L1 | L1 | 7237/4480 | 250510511819/299318865120 |
| `pz-fahrrad` | Fahrrad | L5 | L5 | L5 | 9/2 | 1331657620046567/332067689843400 |
| `pz-falafel` | Falafel | L3 | L3 | L3 | 281/96 | 63014774969/26001339000 |
| `pz-fliegenpilz` | Fliegenpilz | L2 | L1 | L1 | 12167/7840 | 319245859/375615240 |
| `pz-fuchs` | Fuchs | L3 | L2 | L2 | 71973/30784 | 347526027521/288985232900 |
| `pz-fuji` | Fuji | L2 | L1 | L1 | 489/320 | 5815/10488 |
| `pz-fussball` | Fußball | L5 | L5 | L5 | 9/2 | 211556705018659/49536113638680 |
| `pz-gangesgavial` | Gangesgavial | L5 | L4 | L4 | 16603843/3637920 | 453124161731/132369357120 |
| `pz-geysir` | Geysir | L1 | L1 | L1 | 1/4 | 1411073/2031960 |
| `pz-golden-gate-bridge` | Golden Gate Bridge | L4 | L4 | L4 | 170027/46593 | 22454556254477/7068223871280 |
| `pz-gottesanbeterin` | Gottesanbeterin | L5 | L5 | L5 | 9/2 | 31439473924583/7335534122400 |
| `pz-hagia-sophia` | Hagia Sophia | L3 | L3 | L3 | 59/22 | 31020380409/11265501520 |
| `pz-halo-halo` | Halo-Halo | L1 | L1 | L1 | 443/1716 | 266691157/461744712 |
| `pz-heiltrank` | Heiltrank | L1 | L1 | L1 | 1/4 | 40379/83538 |
| `pz-heissluftballon` | Heißluftballon | L1 | L1 | L1 | 5531/14508 | 844838431/1867389160 |
| `pz-himeji-jo` | Himeji-jō | L4 | L4 | L4 | 3544663/985684 | 844376506404301/271555747995280 |
| `pz-honigbiene` | Honigbiene | L2 | L2 | L2 | 1409/720 | 10522927/10505040 |
| `pz-igel` | Igel | L1 | L1 | L1 | 161/324 | 2487599/5540535 |
| `pz-jeepney` | Jeepney | L1 | L2 | L2 | 7/24 | 487204241/446089600 |
| `pz-jurte` | Jurte | L2 | L1 | L1 | 10069/7040 | 343933170747/416036890360 |
| `pz-kaethe-kollwitz` | Käthe Kollwitz | L5 | L5 | L5 | 9/2 | 39548290489776013/8331052974655320 |
| `pz-koenigsprotea` | Königsprotea | L2 | L1 | L1 | 1109/640 | 76289/83928 |
| `pz-koettbullar` | Köttbullar | L1 | L1 | L1 | 5/14 | 72234821/80399280 |
| `pz-kragentrappe` | Kragentrappe | L4 | L4 | L4 | 2631133/739040 | 33682105277663/10225952110920 |
| `pz-kranich` | Kranich | L5 | L5 | L5 | 9/2 | 162375209668181/39079991064240 |
| `pz-libelle` | Libelle | L5 | L4 | L5 | 9/2 | 104252739053/26067295100 |
| `pz-lotuswurzel` | Lotuswurzel | L1 | L1 | L1 | 15595/27436 | 17993911037/21114087136 |
| `pz-lucha-libre` | Lucha Libre | L1 | L2 | L2 | 271/532 | 2773533187/2678225760 |
| `pz-lusekofte` | Lusekofte | L1 | L1 | L1 | 51/188 | 398171831/479199780 |
| `pz-macaron` | Macaron | L1 | L1 | L1 | 239/756 | 986593/1806840 |
| `pz-makirolle` | Makirolle | L2 | L2 | L2 | 5/3 | 3873219211/3323184480 |
| `pz-marienkaefer` | Marienkäfer | L4 | L3 | L3 | 299761/89440 | 4655665563/1661760800 |
| `pz-mate` | Mate | L1 | L1 | L1 | 1809/3268 | 3891770761/5683002980 |
| `pz-meteora` | Meteora | L1 | L1 | L1 | 527/1920 | 35949022283/56803507200 |
| `pz-mimic` | Mimic | L1 | L2 | L2 | 857/3127 | 786244914452867/646507459133760 |
| `pz-moai` | Moai | L1 | L1 | L1 | 1/3 | 336476971/669535680 |
| `pz-nashornvogel` | Nashornvogel | L1 | L1 | L1 | 1615/3776 | 180922301983/261866204160 |
| `pz-nasi-lemak` | Nasi Lemak | L1 | L2 | L2 | 602/1275 | 27234463021/23214900800 |
| `pz-nikola-tesla` | Nikola Tesla | L4 | L4 | L4 | 2131751/594580 | 3712788020383/1195615374240 |
| `pz-obwarzanek` | Obwarzanek | L2 | L1 | L1 | 2273/1240 | 61356793/68269440 |
| `pz-oktopus` | Oktopus | L4 | L4 | L4 | 1224869/347004 | 1216032496603/402569597430 |
| `pz-onigiri` | Onigiri | L5 | L3 | L3 | 9/2 | 5627573/2093520 |
| `pz-orbitalstadt` | Orbitalstadt | L2 | L2 | L2 | 9231/5600 | 27083604883147/21866890886400 |
| `pz-oware` | Oware | L1 | L1 | L1 | 5777/15300 | 3694682099/4726394400 |
| `pz-pak-choi` | Pak Choi | L2 | L2 | L2 | 26263/14560 | 7254689733/6500574080 |
| `pz-pfingstrose` | Pfingstrose | L1 | L2 | L2 | 3109/11060 | 661703126388709/639385651452240 |
| `pz-pinguin` | Pinguin | L5 | L4 | L5 | 9/2 | 1480299521/379544000 |
| `pz-quipu` | Quipu | L4 | L3 | L3 | 35018541/10345120 | 4119217783/1507050160 |
| `pz-radieschen` | Radieschen | L2 | L1 | L1 | 507/320 | 9294121487207/10297529579520 |
| `pz-reisterrassen` | Reisterrassen | L2 | L2 | L2 | 9479/4784 | 652426592854/378151703085 |
| `pz-rentier` | Rentier | L4 | L3 | L3 | 360889/100980 | 5881346873/2018278080 |
| `pz-rialtobruecke` | Rialtobrücke | L4 | L3 | L3 | 43431/12784 | 10601623/4136000 |
| `pz-riesenweta` | Riesenweta | L5 | L5 | L5 | 9/2 | 33516671086057/7643409210360 |
| `pz-salakot` | Salakot | L4 | L3 | L3 | 57759/17600 | 12715908653/5536002450 |
| `pz-samowar` | Samowar | L4 | L3 | L3 | 869497/266336 | 37506972623/13825863100 |
| `pz-schluessel` | Schlüssel | L4 | L3 | L3 | 166921/50880 | 49845038741/21074729200 |
| `pz-schnabeltier` | Schnabeltier | L5 | L4 | L4 | 87151/19584 | 312413249/94607040 |
| `pz-schnecke` | Schnecke | L4 | L3 | L3 | 149613/49280 | 905220269/424330192 |
| `pz-sepak-takraw` | Sepak Takraw | L1 | L1 | L1 | 883/2244 | 596856401/1083098120 |
| `pz-shiitake` | Shiitake | L2 | L1 | L1 | 4033/2160 | 9570139/10808590 |
| `pz-sputnik-1` | Sputnik 1 | L4 | L3 | L3 | 198755/56592 | 207401698097/70234130400 |
| `pz-stari-most` | Stari Most | L3 | L2 | L2 | 949253/425600 | 1187712289/1143148300 |
| `pz-taipei-101` | Taipei 101 | L1 | L1 | L1 | 7/20 | 2904704611/3142093640 |
| `pz-taiyaki` | Taiyaki | L1 | L1 | L1 | 951/2204 | 12062633411/19743233640 |
| `pz-tove-jansson` | Tove Jansson | L4 | L4 | L4 | 18061/5025 | 222271037/69503790 |
| `pz-venezianische-maske` | Venezianische Maske | L4 | L3 | L3 | 46537/15040 | 404027698761/165047366120 |
| `pz-walnuss` | Walnuss | L3 | L2 | L2 | 67429/28800 | 18582082/14333475 |
| `pz-wangari-maathai` | Wangari Maathai | L4 | L4 | L4 | 248546/69225 | 45945661843583/13895183055600 |
| `pz-wisent` | Wisent | L3 | L3 | L3 | 7461869/2944128 | 2670825077/1312938900 |
| `pz-zimtschnecke` | Zimtschnecke | L4 | L3 | L3 | 3014643/864640 | 79689698929/30207356400 |
| `pz-zitrone` | Zitrone | L2 | L1 | L1 | 10223/6440 | 326474283/498816640 |
