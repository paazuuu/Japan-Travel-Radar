// The pages by what there is to see and do; topics as in collector/sources/data/guides.json.
export interface GuideTheme {
  theme: string;
  title: string;
  about: string;
  /** In the order of the page; none when the page is a single list. */
  topics: [topic: string, label: string][];
  note?: string;
}

export const GUIDES: GuideTheme[] = [
  {
    theme: "culture", title: "日本の中の外国文化", about: "コリアタウン、中華街、モスク、異人館など。見どころと、町ができたわけを紹介します。",
    topics: [["culture:korea", "韓国・朝鮮"], ["culture:china", "中国"], ["culture:west", "西洋"], ["culture:world", "そのほかの国"]],
  },
  {
    theme: "history", title: "歴史をやさしく", about: "有名な寺や城の歴史を、むずかしい言葉を使わずに説明します。英語の説明もあります。",
    topics: [],
  },
  {
    theme: "experience", title: "体験する", about: "工場見学、ヘリコプター、操縦体験、坐禅、写経、お茶会。料金と予約のしかたも載せています。",
    topics: [["experience:ride", "乗り物と、ふだん入れない場所"], ["experience:work", "仕事の体験・工場見学"], ["experience:temple", "お寺での体験"], ["experience:tea", "お茶"], ["experience:safety", "地震や火事の体験"]],
    note: "日にちと料金は変わることがあります。申し込む前に、それぞれの公式ページで確認してください。",
  },
  {
    theme: "craft", title: "陶芸・ものづくり", about: "清水焼、宇治の朝日焼、信楽焼、丹波焼、赤膚焼の陶芸と、織物、ガラス、墨、包丁づくり。料金を1つずつ載せています。",
    topics: [["craft:pottery", "陶芸"], ["craft:other", "織物・ガラス・墨・包丁・お菓子"]],
    note: "陶芸の作品は、焼いてから届きます。早い所で3週間、長い所で半年かかります。送料は別のことが多いので、申し込むときに確認してください。",
  },
  {
    theme: "sea", title: "海で遊ぶ・釣る", about: "釣った魚を料理してくれる宿、釣り公園、潮干狩り、地引き網、磯の生き物。料金を1つずつ載せています。",
    topics: [
      ["sea:inn", "釣った魚を料理してくれる宿"], ["sea:fisher", "漁師の宿・釣り船のある宿"], ["sea:eat", "とった魚をその場で食べる"],
      ["sea:fish", "海で釣る"], ["sea:catch", "貝や魚をつかまえる"], ["sea:play", "磯の生き物・海遊び"],
    ],
    note: "海が荒れると中止になります。子どもには必ずライフジャケットを着せ、大人がそばにいてください。決められた場所のほかで貝や魚をとると、漁業の決まりに反することがあります。",
  },
  {
    theme: "outdoors", title: "キャンプと大きな公園", about: "キャンプ場と、自然の中で一日のんびりできる広い公園です。",
    topics: [["outdoors:park", "のんびりできる大きな公園"], ["outdoors:camp", "キャンプ場"]],
    note: "冬は閉まるキャンプ場が多くあります。開いているかどうかと料金は、予約の前に確認してください。",
  },
  {
    theme: "sports", title: "体を動かす", about: "スキー、スケート、プール、アスレチックができる場所です。",
    topics: [["sports:ski", "スキー・雪遊び"], ["sports:skate", "スケート"], ["sports:pool", "プール"], ["sports:athletic", "アスレチック"]],
    note: "スキー場は雪の様子で、プールとスケート場は季節で、営業が変わります。出かける日に開いているか確認してください。",
  },
];
