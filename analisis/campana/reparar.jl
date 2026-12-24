include(joinpath(@__DIR__,"../piloto_16b/sintesis.jl"))
const WIDTH = parse(Int, ARGS[5])

function evalua(gates,a,b,point,forced)
    v = Dict("zero"=>0,"one"=>1)
    for k in 0:WIDTH-1
        v["a$k"] = (a>>k)&1
        v["b$k"] = (b>>k)&1
    end
    for g in gates
        name,op = g[1:2]
        x,y = v[g[3]],v[g[end]]
        v[name] = if name == point
            forced
        elseif op=="AND"
            x & y
        elseif op=="OR"
            x | y
        elseif op=="XOR"
            xor(x,y)
        elseif op=="NOT"
            1-x
        elseif op=="BUF"
            x
        else
            error("Operador desconocido $op")
        end
    end
    v, sum(v["p$k"]<<k for k in 0:2*WIDTH-1)==a*b
end

function propuesta(gates,candidatos,policy,examples,path,trace,times)
    for line in candidatos
        point,wires... = split(line)
        n = length(wires)
        singles = [1<<(k-1) for k in 1:n]
        terms = [0; singles; [x|y for (i,x) in enumerate(singles) for y in singles[i+1:end]]]
        rows,labels,cols = Int[],Bool[],Int[]
        seen = Set{Tuple{Int,Bool}}()
        impossible = false
        for (i,(a,b)) in enumerate(examples)
            v,ok0 = evalua(gates,a,b,point,0)
            _,ok1 = evalua(gates,a,b,point,1)
            if !ok0 && !ok1
                println(trace,"$(length(examples))\t$point\t3\tpunto\t$i\tcambiar")
                impossible = true
                break
            end
            ok0 == ok1 && continue
            pattern = sum(v[w]<<(j-1) for (j,w) in enumerate(wires))
            key = (pattern,ok1)
            key in seen && continue
            push!(seen,key)
            push!(rows,i)
            push!(labels,ok1)
            push!(cols,sum(Int(pattern & t == t) << (j-1) for (j,t) in enumerate(terms)))
        end
        impossible && continue
        active = 3
        while true
            t = time_ns()
            coeff,w = solve(cols,labels,active)
            times[1] += (time_ns()-t)/1e9
            if !isnothing(coeff)
                println(trace,"$(length(examples))\t$point\t$active\tpropuesta\t-\t$coeff")
                t = time_ns()
                export_patch(path,gates,point,wires,terms,coeff)
                times[1] += (time_ns()-t)/1e9
                return true
            end
            pair = collision(cols,labels,active & (((1<<n)-1)<<1))
            isempty(pair) || (w=pair)
            diff = foldl(xor,cols[w];init=0)
            available = [j for j in eachindex(terms) if !isodd(active>>(j-1))]
            if policy=="soporte_fijo"
                empty!(available)
            elseif policy=="guiada" || (policy=="pares" && !isempty(pair))
                filter!(j->isodd(diff>>(j-1)) && (isempty(pair) || j<=n+1),available)
            end
            action = isempty(available) ? "cambiar" : string(terms[first(available)])
            kind = isempty(pair) ? "base" : "soporte"
            println(trace,"$(length(examples))\t$point\t$active\t$kind\t",join(rows[w],","),"\t$action")
            isempty(available) && break
            j = first(available)
            active |= (1<<(j-1)) | (terms[j]<<1)
        end
    end
    false
end

function main()
    net,candidates,policy,dest = ARGS[1:4]
    policy in ("guiada","fija","pares","soporte_fijo") || error("Política desconocida")
    gates = split.(readlines(net))
    windows = readlines(candidates)
    examples = Tuple{Int,Int}[]
    open(joinpath(dest,"traza.tsv"),"w") do trace
        println(trace,"ejemplos\tpunto\tbase\tdiagnostico\tindices_ejemplos\taccion")
        for line in eachline(stdin)
            a,b = parse.(Int,split(line))
            (a,b) in examples && error("Contraejemplo repetido")
            push!(examples,(a,b))
            path = joinpath(dest,"propuesta_$(length(examples)).tsv")
            times = zeros(1)
            t = time_ns()
            found = propuesta(gates,windows,policy,examples,path,trace,times)
            total = (time_ns()-t)/1e9
            open(joinpath(dest,"fases_julia.tsv"),"a") do io
                length(examples)==1 && println(io,"ronda\tdiagnostico_y_recorrido_s\tsintesis_y_exportacion_s")
                println(io,length(examples),"\t",max(0,total-times[1]),"\t",times[1])
            end
            flush(trace)
            println(found ? "propuesta" : "agotada")
            flush(stdout)
        end
    end
end
main()

