include(ARGS[1])

function serve()
    gates = Vector{Vector{SubString{String}}}()
    windows = String[]
    examples = Tuple{Int,Int}[]
    policy = ""
    folder = ""
    for line in eachline(stdin)
        fields = split(line, '\t')
        if fields[1] == "OPEN"
            _, root, policy, folder = fields
            gates = split.(readlines(joinpath(root,"mutante.tsv")))
            windows = readlines(joinpath(root,"candidatos.tsv"))
            empty!(examples)
            println("READY")
        else
            a,b = parse.(Int,fields)
            push!(examples,(a,b))
            patch = joinpath(folder,"propuesta_$(length(examples)).tsv")
            times = zeros(1)
            stats = open(joinpath(folder,"traza.tsv"),"a") do io
                @timed propuesta(gates,windows,policy,examples,patch,io,times)
            end
            println(join((stats.value ? "patch" : "exhausted",stats.time,stats.compile_time),'\t'))
        end
        flush(stdout)
    end
end
serve()
