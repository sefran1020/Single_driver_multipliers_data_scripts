# Síntesis exhaustiva sobre cuatro señales y monomios de grado máximo dos.
const ROWS = 1 << 16
const SPEC = [BitVector(isodd(((r >> 8)*(r & 255)) >> k) for r in 0:ROWS-1) for k in 0:15]
const INPUTS = Dict(string(prefix,k) => BitVector(isodd(r >> (shift+k)) for r in 0:ROWS-1)
                    for (prefix,shift) in (("a",8),("b",0)) for k in 0:7)
INPUTS["zero"], INPUTS["one"] = falses(ROWS), trues(ROWS)

function cofactor(gates, point, value)
    vals = copy(INPUTS)
    for (out, op, args...) in gates
        x, y = vals[first(args)], vals[last(args)]
        vals[out] = if out == point
            INPUTS[value ? "one" : "zero"]
        elseif op == "AND"
            x .& y
        elseif op == "OR"
            x .| y
        elseif op == "XOR"
            x .⊻ y
        elseif op == "NOT"
            .!x
        elseif op == "BUF"
            x
        else
            error("Operador desconocido: $op")
        end
    end
    ok = trues(ROWS)
    for k in 0:15
        ok .&= vals[string("p",k)] .== SPEC[k+1]
    end
    vals, ok
end

# El identificador de un monomio es la máscara de las señales que multiplica.
function restrictions(vals, wires, ok0, ok1, terms)
    seen = Set{Tuple{Int,Bool}}()
    rows = Int[]
    labels = Bool[]
    columns = Int[]
    for row in 1:ROWS
        ok0[row] == ok1[row] && continue
        pattern = sum(Int(vals[w][row]) << (j-1) for (j,w) in enumerate(wires))
        key = (pattern,ok1[row])
        key in seen && continue
        push!(seen,key)
        push!(rows,row-1)
        push!(labels,ok1[row])
        push!(columns,sum(Int(pattern & t == t) << (j-1) for (j,t) in enumerate(terms)))
    end
    rows, labels, columns
end

# Eliminación sobre GF(2). Las filas testigo permiten auditar cada incompatibilidad.
function solve(columns, labels, active)
    pivots = Dict{Int,Tuple{Int,Bool,UInt64}}()
    for i in eachindex(columns)
        bits, rhs, witness = columns[i] & active, labels[i], UInt64(1) << (i-1)
        while bits != 0
            pivot = trailing_zeros(bits)
            if !haskey(pivots,pivot)
                pivots[pivot] = (bits,rhs,witness)
                break
            end
            b,r,w = pivots[pivot]
            bits, rhs, witness = bits ⊻ b, rhs ⊻ r, witness ⊻ w
        end
        bits == 0 && rhs && return (nothing,findall(j->isodd(witness >> (j-1)),eachindex(columns)))
    end
    solution = 0
    for pivot in sort(collect(keys(pivots));rev=true)
        bits,rhs,_ = pivots[pivot]
        if isodd(count_ones(solution & bits)) != rhs
            solution |= 1 << pivot
        end
    end
    solution, Int[]
end

function collision(columns, labels, singles)
    for i in eachindex(columns), j in 1:i-1
        labels[i] != labels[j] && (columns[i] ⊻ columns[j]) & singles == 0 && return [j,i]
    end
    Int[]
end

function export_patch(path,gates,point,wires,terms,coeff)
    open(path,"w") do io
        for g in gates
            if g[1] != point
                println(io,join(g," "))
                continue
            end
            acc = "zero"
            for (j,term) in enumerate(terms)
                isodd(coeff >> (j-1)) || continue
                factors = [w for (k,w) in enumerate(wires) if isodd(term >> (k-1))]
                wire = isempty(factors) ? "one" : first(factors)
                if length(factors) == 2
                    wire = "patch_and$j"
                    println(io,"$wire AND ",join(factors," "))
                end
                println(io,"patch_sum$j XOR $acc $wire")
                acc = "patch_sum$j"
            end
            println(io,"$point BUF $acc")
        end
    end
end

function search(net, candidates, policy, python, dest, trace, times)
    gates = [split(line) for line in readlines(net)]
    for line in readlines(candidates)
        point,wires... = split(line)
        n = length(wires)
        singles = [1<<(k-1) for k in 1:n]
        terms = [0; singles; [x|y for (i,x) in enumerate(singles) for y in singles[i+1:end]]]
        t = time_ns()
        vals,ok0 = cofactor(gates,point,false)
        _,ok1 = cofactor(gates,point,true)
        fail = findfirst(.!(ok0 .| ok1))
        if !isnothing(fail)
            times[1] += (time_ns()-t)/1e9
            println(trace,"$point\t3\tpunto\t$(fail-1)\tcambiar_punto")
            continue
        end
        rows,labels,cols = restrictions(vals,wires,ok0,ok1,terms)
        times[1] += (time_ns()-t)/1e9
        active = 3  # constante y primera señal
        while true
            t = time_ns()
            coeff,w = solve(cols,labels,active)
            times[2] += (time_ns()-t)/1e9
            if !isnothing(coeff)
                t = time_ns()
                patch = joinpath(dest,"parche.tsv")
                export_patch(patch,gates,point,wires,terms,coeff)
                times[2] += (time_ns()-t)/1e9
                println(trace,"$point\t$active\tsolucion\t-\t$coeff")
                t = time_ns()
                checker = joinpath(@__DIR__,"../piloto/verificar.py")
                verdict = readchomp(`$python $checker $patch`)
                times[3] += (time_ns()-t)/1e9
                return verdict == "0 0 0" ? "certificado" : "discrepancia_comprobador"
            end
            t = time_ns()
            support = (active >> 1) & ((1<<n)-1)
            pair = collision(cols,labels,support << 1)
            kind = isempty(pair) ? "base" : "soporte"
            isempty(pair) || (w = pair)
            diff = foldl(xor,cols[w];init=0)
            allowed = [j for j in eachindex(terms) if !isodd(active >> (j-1))]
            action = if policy == "soporte_fijo"
                nothing
            elseif policy == "fija"
                isempty(allowed) ? nothing : first(allowed)
            elseif kind == "soporte"
                findfirst(j->j <= n+1 && isodd(diff >> (j-1)),eachindex(terms))
            elseif policy == "pares"
                isempty(allowed) ? nothing : first(allowed)
            else
                # Elegir la primera columna que rompe la dependencia binaria.
                findfirst(j->isodd(diff >> (j-1)),eachindex(terms))
            end
            println(trace,"$point\t$active\t$kind\t",join(rows[w],","),"\t",
                    isnothing(action) ? "cambiar_punto" : string(terms[action]))
            times[1] += (time_ns()-t)/1e9
            isnothing(action) && break
            term = terms[action]
            active |= 1 << (action-1)
            # Incluir las señales necesarias al introducir un producto.
            active |= term << 1
        end
    end
    "busqueda_agotada"
end

function main()
    net,candidates,policy,python,dest = ARGS
    times = zeros(3)
    status = open(joinpath(dest,"traza.tsv"),"w") do trace
        println(trace,"punto\tbase\tdiagnostico\tfilas\taccion")
        search(net,candidates,policy,python,dest,trace,times)
    end
    open(joinpath(dest,"fases.tsv"),"w") do io
        println(io,"cofactores_y_diagnostico_s\tsintesis_y_exportacion_s\tcomprobacion_s")
        println(io,join(times,"\t"))
    end
    println(status)
end
main()
