function baseline(gates,point,wires,terms,cols,labels,policy,examples,path,trace,times)
    n = length(wires)
    allsignals = (1 << n) - 1
    masks = policy == "completa" ? [allsignals] : sort(collect(0:allsignals);by=m->(count_ones(m),m))
    for mask in masks
        active = sum(1 << (j-1) for (j,t) in enumerate(terms) if (t & mask) == t)
        start = time_ns()
        coeff,_ = solve(cols,labels,active)
        times[1] += (time_ns()-start)/1e9
        if !isnothing(coeff)
            println(trace,"$(length(examples))\t$point\t$active\tpropuesta\t-\t$coeff")
            start = time_ns()
            export_patch(path,gates,point,wires,terms,coeff)
            times[1] += (time_ns()-start)/1e9
            return true
        end
        println(trace,"$(length(examples))\t$point\t$active\tinconsistente\t-\t$mask")
    end
    false
end
