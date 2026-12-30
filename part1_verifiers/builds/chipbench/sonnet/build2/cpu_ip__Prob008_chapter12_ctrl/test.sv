module tb;
    reg         rst;
    reg  [31:0] excepttype_i;
    reg  [31:0] cp0_epc_i;
    reg         stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire [31:0] new_pc_ref, new_pc_dut;
    wire        flush_ref, flush_dut;
    wire [5:0]  stall_ref, stall_dut;

    RefModule good1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));

    TopModule top_module1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    integer errors = 0;
    integer samples = 0;
    integer errors_pc = 0, errors_flush = 0, errors_stall = 0;
    integer seed = 32'h1234abcd;

    // new_pc is unspecified for an exception value outside the table (rst low, excepttype != 0)
    function automatic bit pc_defined(input r, input [31:0] e);
        if (r) return 1'b1;
        case (e)
            32'h0, 32'h1, 32'h8, 32'ha, 32'hd, 32'hc, 32'he: return 1'b1;
            default: return 1'b0;
        endcase
    endfunction

    task automatic check;
        bit pcok;
        begin
            pcok = pc_defined(rst, excepttype_i);
            // no reset, no exception, at least one stall request: the prompt does not define new_pc (item 3 is silent, item 4 only covers
            // "no stall request"; the original design lets new_pc keep its previous value) -> not compared
            if (!rst && excepttype_i == 32'h0 && (stallreq_from_if || stallreq_from_id || stallreq_from_ex || stallreq_from_mem)) pcok = 1'b0;
            samples = samples + 1;
            if (flush_ref !== flush_dut) errors_flush = errors_flush + 1;
            if (stall_ref !== stall_dut) errors_stall = errors_stall + 1;
            if (pcok && (new_pc_ref !== new_pc_dut)) errors_pc = errors_pc + 1;
            if ((flush_ref !== flush_dut) || (stall_ref !== stall_dut) || (pcok && (new_pc_ref !== new_pc_dut))) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b : ref(pc=%h fl=%b st=%b) dut(pc=%h fl=%b st=%b)",
                        $time, rst, excepttype_i, cp0_epc_i, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem,
                        new_pc_ref, flush_ref, stall_ref, new_pc_dut, flush_dut, stall_dut);
            end
        end
    endtask

    task automatic apply(input r, input [31:0] e, input [31:0] epc, input [3:0] req);
        begin
            rst = r; excepttype_i = e; cp0_epc_i = epc;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = req;
            #1 check;
            #3 check;   // again after a settle time (catches glitchy / delayed outputs)
        end
    endtask

    reg [31:0] list [0:19];
    integer i, j, k, r, n;
    reg [31:0] e, epc;

    initial begin
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} = 0;
        // exception values: table values, near misses, one-bit differences
        list[0]=32'h0; list[1]=32'h1; list[2]=32'h8; list[3]=32'ha; list[4]=32'hd; list[5]=32'hc; list[6]=32'he;
        list[7]=32'h2; list[8]=32'h3; list[9]=32'h4; list[10]=32'h5; list[11]=32'h6; list[12]=32'h7; list[13]=32'h9;
        list[14]=32'hb; list[15]=32'hf; list[16]=32'h10; list[17]=32'h80000001; list[18]=32'h00000100; list[19]=32'hffffffff;
        // exhaustive over rst x exception list x stall requests x several epc values
        for (r = 0; r < 2; r = r + 1)
            for (i = 0; i < 20; i = i + 1)
                for (j = 0; j < 16; j = j + 1)
                    for (k = 0; k < 4; k = k + 1) begin
                        case (k)
                            0: epc = 32'h0;
                            1: epc = 32'hffffffff;
                            2: epc = 32'h12345678;
                            default: epc = $random(seed);
                        endcase
                        apply(r[0], list[i], epc, j[3:0]);
                    end
        // single-bit exception values (every bit position) and complements
        for (i = 0; i < 32; i = i + 1)
            for (j = 0; j < 16; j = j + 1) begin
                apply(1'b0, 32'h1 << i, $random(seed), j[3:0]);
                apply(1'b0, ~(32'h1 << i), $random(seed), j[3:0]);
            end
        // exception value of table +- single bit flips
        for (i = 0; i < 7; i = i + 1)
            for (k = 0; k < 32; k = k + 1)
                apply(1'b0, list[i] ^ (32'h1 << k), $random(seed), $random(seed));
        // random
        for (n = 0; n < 20000; n = n + 1) begin
            r = ($random(seed) & 7) == 0;
            e = ($random(seed) & 3) == 0 ? list[$unsigned($random(seed)) % 20] : $random(seed);
            if (($random(seed) & 3) == 0) e = 0;
            apply(r[0], e, $random(seed), $random(seed));
        end
        // sweeping transitions: change one input at a time on a fixed context
        for (n = 0; n < 2000; n = n + 1) begin
            e = list[$unsigned($random(seed)) % 20];
            apply(1'b0, e, $random(seed), $random(seed));
            apply(1'b1, e, $random(seed), $random(seed));
            apply(1'b0, e, $random(seed), $random(seed));
        end
        $finish;
    end

    final begin
        $display("Hint: flush mismatches %0d, stall mismatches %0d, new_pc mismatches %0d", errors_flush, errors_stall, errors_pc);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
