include(joinpath(@__DIR__, "../piloto_16b/sintesis.jl"))

# Each bit is one example. Only examples with a mandatory value enter the fit.
function simulate(gates, inputs, mask, site, forced)
    v = copy(inputs)
    for (name, op, pins...) in gates
        x, y = v[first(pins)], v[last(pins)]
        v[name] = name == site ? forced : op == "AND" ? x & y : op == "XOR" ? xor(x,y) :
                  op == "OR" ? x | y : op == "NOT" ? xor(x,mask) : op == "BUF" ? x : error(op)
    end
    return v
end

function labeled(gates, examples, site, wires, width)
    mask = (big(1)<<length(examples))-1
    pack(fn) = sum((big(fn(a,b)) << (i-1)) for (i,(a,b)) in enumerate(examples))
    inputs = Dict("zero"=>big(0),"one"=>mask)
    for k in 0:width-1
        inputs["a$k"] = pack((a,b)->isodd(a>>k))
        inputs["b$k"] = pack((a,b)->isodd(b>>k))
    end
    z = simulate(gates,inputs,mask,site,big(0))
    o = simulate(gates,inputs,mask,site,mask)
    bad0 = bad1 = big(0)
    for k in 0:2*width-1
        expected = pack((a,b)->isodd((a*b)>>k))
        bad0 |= xor(expected,z["p$k"])
        bad1 |= xor(expected,o["p$k"])
    end
    !iszero(bad0 & bad1) && return nothing
    care = bad0 | bad1
    return [z[w] & care for w in wires],bad0,care
end

function fit(cols, target, care, ids)
    columns = [care; cols[ids]; [cols[ids[i]] & cols[ids[j]] for i in eachindex(ids) for j in i+1:length(ids)]]
    T = typeof(care)
    pivots = Dict{Int,Tuple{T,BigInt}}()
    for (i,c) in enumerate(columns)
        value,coef = c,big(1)<<(i-1)
        while !iszero(value)
            k = trailing_zeros(value)
            if !haskey(pivots,k)
                pivots[k] = (value,coef)
                break
            end
            v,b = pivots[k]
            value,coef = xor(value,v),xor(coef,b)
        end
    end
    coeff = big(0)
    while !iszero(target)
        k = trailing_zeros(target)
        haskey(pivots,k) || return nothing
        v,b = pivots[k]
        target,coeff = xor(target,v),xor(coeff,b)
    end
    return coeff
end

function separated(cols, ids, target, care)
    groups = [care]
    for i in ids
        groups = [g for old in groups for g in (old & cols[i], old & ~cols[i]) if !iszero(g)]
    end
    return all(g->iszero(g & target) || iszero(g & ~target),groups)
end

function pick(cols, target, care, policy; maxsupport=3)
    ids = collect(eachindex(cols))
    trials = 0
    if policy == "directa"
        coeff = fit(cols,target,care,ids)
        return isnothing(coeff) ? nothing : (ids,coeff),1
    end
    guided = policy in ("selector","poda")
    if guided
        filter!(i->cols[i]!=0 && cols[i]!=care,ids)
        unique!(i->cols[i],ids)
    end
    # "ordenacion": la puntuación del selector sin fusión, descarte ni poda.
    if policy in ("selector","ordenacion")
        pos,neg = count_ones(target),count_ones(care & ~target)
        function score(i)
            a,b = count_ones(cols[i] & target),count_ones(cols[i] & ~target)
            return a*(neg-b)+b*(pos-a)
        end
        sort!(ids;by=i->(-score(i),i))
    end
    maxsize = policy == "minima" ? length(ids) : min(maxsupport,length(ids))
    for k in 0:maxsize
        pos = collect(1:k)
        while true
            choice = ids[pos]
            if !guided || separated(cols,choice,target,care)
                trials += 1
                coeff = fit(cols,target,care,choice)
                isnothing(coeff) || return (choice,coeff),trials
            end
            j = k
            while j>0 && pos[j] == length(ids)-k+j
                j -= 1
            end
            j==0 && break
            pos[j] += 1
            for t in j+1:k
                pos[t] = pos[t-1]+1
            end
        end
    end
    return nothing,trials
end

function propose(gates,windows,examples,width,policy,path)
    count = 0
    for fields in windows
        site,wires... = fields
        obs = labeled(gates,examples,site,wires,width)
        isnothing(obs) && continue
        answer,trials = pick(obs...,policy)
        count += trials
        isnothing(answer) && continue
        ids,coeff = answer
        singles = [1<<(i-1) for i in eachindex(ids)]
        terms = [0; singles; [x|y for (i,x) in enumerate(singles) for y in singles[i+1:end]]]
        export_patch(path,gates,site,wires[ids],terms,coeff)
        return join(("patch",count,site,join(wires[ids],","),string(coeff)), '\t')
    end
    return "exhausted\t$count"
end

function validate()
    # Independent row elimination over the 16 possible patterns, including contradictory repetitions.
    cases = 0
    for seed in 0:63
        pats = [mod(7*i + seed*(i÷3),16) for i in 0:15]
        ys = [seed%2==0 ? isodd(count_ones(p & seed)) : isodd(count_ones((p*13+seed) & (i+seed))) for (i,p) in enumerate(pats)]
        mask = UInt64(65535)
        cols = [sum(UInt64(isodd(p>>k))<<(i-1) for (i,p) in enumerate(pats)) for k in 0:3]
        y = sum(UInt64(v)<<(i-1) for (i,v) in enumerate(ys))
        oracle = 5
        for m in 0:15
            ids = findall(i->isodd(m>>(i-1)),1:4)
            terms = [0; [1<<(i-1) for i in ids]; [(1<<(i-1))|(1<<(j-1)) for i in ids for j in ids if i<j]]
            rows = [sum(Int((p&t)==t)<<(j-1) for (j,t) in enumerate(terms)) for p in pats]
            reference,_ = solve(rows,ys,(1<<length(terms))-1)
            small = fit(cols,y,mask,ids)
            large = fit(big.(cols),big(y),big(mask),ids)
            @assert small == large == reference
            isnothing(reference) || (oracle=min(oracle,length(ids)))
            cases += 1
        end
        for policy in ("selector","enumeracion","ordenacion")
            answer,_ = pick(big.(cols),big(y),big(mask),policy;maxsupport=4)
            @assert (isnothing(answer) ? 5 : length(first(answer))) == oracle
        end
    end
    println("VALID\t$cases")
end

function serve()
    examples=Tuple{Int,Int}[]
    gates=windows=nothing
    width=0
    policy=folder=""
    for line in eachline(stdin)
        f=split(line,'\t')
        if first(f)=="OPEN"
            _,root,policy,folder,w=f
            width=parse(Int,w)
            gates=split.(readlines(joinpath(root,"mutante.tsv")))
            windows=split.(readlines(joinpath(root,"candidatos.tsv")))
            empty!(examples)
            println("READY")
        else
            a,b=parse.(Int,f)
            push!(examples,(a,b))
            println(propose(gates,windows,examples,width,policy,joinpath(folder,"propuesta.tsv")))
        end
        flush(stdout)
    end
end

ARGS==["--validar"] ? validate() : serve()
