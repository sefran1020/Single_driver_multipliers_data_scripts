# Eliminación GF(2) y exportación del piloto de ocho bits.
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

