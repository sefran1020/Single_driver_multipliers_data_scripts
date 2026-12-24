using SHA
include(ARGS[1])

function replay(gates, windows, policy, rounds, patch, audit)
    examples = Tuple{Int,Int}[]
    trace = IOBuffer()
    times = zeros(2)
    elapsed = UInt64(0)
    for (a,b,digest) in rounds
        push!(examples,(a,b))
        start = time_ns()
        found = propuesta(gates,windows,policy,examples,patch,trace,times)
        elapsed += time_ns()-start
        @assert found == (digest != "-")
        if audit && found
            @assert bytes2hex(sha256(read(patch))) == digest
        end
    end
    return elapsed, round(Int,times[2]*1e9), take!(trace)
end

function measure()
    open(ARGS[3],"w") do out
        counts = length(ARGS)>5 && ARGS[6]=="counts"
        if counts
            println(out,"caso,limite,politica,sistemas,reducciones_fila,paridades_empaquetadas,filas_xor,paridades_consultadas")
        else
            println(out,"caso,limite,repeticion,posicion,politica,local_ns,bases_ns,bases,visitas")
        end
        for (i,line) in enumerate(readlines(ARGS[2]))
            case,limit,folder = split(line)
            gates = split.(readlines(joinpath(folder,"mutante.tsv")))
            windows = readlines(joinpath(folder,"candidatos.tsv"))
            policies = ["guiada","fija"]
            rounds = Dict(p=>[(parse(Int,a),parse(Int,b),h) for (a,b,h) in split.(readlines(joinpath(folder,p*".txt")))] for p in policies)
            expected = Dict(p=>read(joinpath(folder,p*".trace")) for p in policies)
            for rep in 0:(counts ? 0 : 30)
                order = isodd(i+rep) ? policies : reverse(policies)
                for (pos,p) in enumerate(order)
                    counts && fill!(OPS,0)
                    elapsed, basis, trace = replay(gates,windows,p,rounds[p],ARGS[4],rep==0)
                    @assert trace == expected[p]
                    if counts
                        println(out,join((case,limit,p,OPS...),","))
                    elseif rep > 0
                        lines = split(chomp(String(trace)),'\n')
                        bases = count(l -> split(l,'\t')[4] != "punto",lines)
                        println(out,join((case,limit,rep,pos,p,elapsed,basis,bases,length(lines)),","))
                    end
                end
            end
            flush(out)
        end
    end
end
measure()
