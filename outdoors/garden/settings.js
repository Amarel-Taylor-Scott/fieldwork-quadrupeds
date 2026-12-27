// Browser and Node share the same input grid. Dimensions use whole inches.
// These are display bounds for one printable bed. Change them for larger projects.
const settings = {
  source: 'https://extension.colostate.edu/resource/block-style-layout-in-raised-bed-vegetable-gardens/',
  fields: {
    width:    {label:'Length', min:12, max:192, initial:112},
    height:   {label:'Depth', min:12, max:96, initial:44},
    spacing:  {label:'Spacing', min:4, max:36, initial:8},
    reach:    {label:'Arm reach', min:1, max:60, initial:24},
    gap:      {label:'Clear strip', min:0, max:96, initial:24},
    offset:   {label:'Strip position', min:0, max:100, initial:50, unit:'%'},
    access:   {label:'Reach from', choices:{both:'Both long edges', front:'Bottom edge', back:'Top edge'}, initial:'both'}
  },
  // Use integer hundredths of an inch so CSV coordinates reproduce the test.
  grid: {
    unit:100, phaseDivisions:4,
    patterns:[
      {name:'Square', shift:false, across:false},
      {name:'Staggered rows', shift:true, across:false},
      {name:'Staggered columns', shift:true, across:true}
    ]
  },
  examples: [
    {name:'Central strip', edits:{}},
    {name:'Open rectangle', edits:{width:96,height:48,gap:0}},
    {name:'Side access', edits:{access:'front',offset:16,reach:21}},
    {name:'Limited reach', edits:{width:55,height:60,spacing:11,gap:7,offset:0,reach:16}},
    {name:'Exact fit', edits:{width:24,height:24,spacing:8,gap:0}},
    {name:'Fully reserved', edits:{width:32,gap:32}}
  ],
  // Artistic settings are independent of geometry and do not affect scoring.
  art: {
    seed:37, size:1380, height:690, duration:5600, maxStage:100,
    palettes:{
      woodcut:['#18372b','#336540','#62913e','#97b94d','#cae069','#f2f0b7'],
      print:['#222f51','#175871','#178d8a','#55bdb0','#f8bb59','#fff6d9']
    },
    layers:[{count:7,length:0.96,start:0,finish:0.78},{count:6,length:0.76,start:0.2,finish:0.88},{count:5,length:0.51,start:0.48,finish:1},{count:4,length:0.29,start:0.61,finish:1}]
  },
  movie: {width:1440,height:810,fps:24,seconds:9,crf:17,threads:2,poster:8.3,
    initial:1.8, cut:2.15, reveal:2.5, finish:7.6, seedSize:0.18}
}
if (typeof module !== 'undefined') module.exports=settings
