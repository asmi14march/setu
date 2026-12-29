# Data

There is no real bridge data here yet.

To contribute a survey, add a folder with one CSV per recording (`time_s,x,y,z`, m/s², gravity included) and a `survey.csv`:

    file,span,time_s
    visit01.csv,1,0
    visit02.csv,2,600

Include a `notes.md` with the span type and length, phone model, position, weather, and proof that measuring was allowed.
Leave out faces, number plates and personal details. Label simulated or tabletop data clearly.
