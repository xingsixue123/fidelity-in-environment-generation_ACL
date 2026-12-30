`timescale 1 ps/1 ps

// Combinational pipeline control (no clock port). Each vector is applied, outputs compared 5 ps later.
// flush and stall are always compared. new_pc is compared when rst=1, for the 6 listed exception
// types, and when there is neither an exception nor a stall request. new_pc is masked
// (unspecified by the prompt) for a non-zero excepttype_i that is not listed, and for the
// stall-request cases without exception (the prompt only specifies stall/flush there).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst;
    logic [31:0] excepttype_i, cp0_epc_i;
    logic        stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire  [31:0] new_pc_ref, new_pc_dut;
    wire         flush_ref, flush_dut;
    wire  [5:0]  stall_ref, stall_dut;

    RefModule good1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));
    TopModule top_module1 (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_np = 0, errt_np = 0, err_fl = 0, errt_fl = 0, err_st = 0, errt_st = 0;
    integer seed = 12345;

    function automatic bit listed(input [31:0] e);
        listed = (e == 32'h1) || (e == 32'h8) || (e == 32'ha) || (e == 32'hd) || (e == 32'hc) || (e == 32'he);
    endfunction

    task automatic check();
        bit bnp, bfl, bst, np_en;
        if (rst)                        np_en = 1'b1;
        else if (excepttype_i != 32'd0) np_en = listed(excepttype_i);
        else np_en = !(stallreq_from_if | stallreq_from_id | stallreq_from_ex | stallreq_from_mem);
        bnp = np_en && (new_pc_ref !== new_pc_dut);
        bfl = (flush_ref !== flush_dut);
        bst = (stall_ref !== stall_dut);
        samples++;
        if (bnp | bfl | bst) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (bnp) begin if (err_np == 0) errt_np = $time; err_np++; end
        if (bfl) begin if (err_fl == 0) errt_fl = $time; err_fl++; end
        if (bst) begin if (err_st == 0) errt_st = $time; err_st++; end
    endtask

    task automatic apply(input r, input [31:0] et, input [31:0] epc, input [3:0] req);
        rst = r; excepttype_i = et; cp0_epc_i = epc;
        {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = req;
        #5 check();
        #5;
    endtask

    function automatic [31:0] pick_et();
        int k;
        k = $unsigned($random(seed)) % 12;
        case (k)
            0, 1, 2: pick_et = 32'd0;
            3: pick_et = 32'h1;
            4: pick_et = 32'h8;
            5: pick_et = 32'ha;
            6: pick_et = 32'hd;
            7: pick_et = 32'hc;
            8: pick_et = 32'he;
            9: pick_et = 32'd2 + $unsigned($random(seed)) % 14;     // 2..15 (may hit listed ones)
            10: pick_et = $random(seed);                              // large random
            default: pick_et = 32'h1 << ($unsigned($random(seed)) % 32);
        endcase
    endfunction

    logic [31:0] ets[13];
    initial begin
        ets[0] = 32'h0; ets[1] = 32'h1; ets[2] = 32'h8; ets[3] = 32'ha; ets[4] = 32'hd; ets[5] = 32'hc;
        ets[6] = 32'he; ets[7] = 32'h2; ets[8] = 32'hf; ets[9] = 32'h100; ets[10] = 32'h8000_0000;
        ets[11] = 32'h0000_0101; ets[12] = 32'hFFFF_FFFF;
    end

    initial begin
        #1;
        // systematic: rst x exception types x all stall-request combinations
        for (int r = 0; r < 2; r++)
            for (int e = 0; e < 13; e++)
                for (int q = 0; q < 16; q++)
                    apply(r[0], ets[e], $random(seed), q[3:0]);
        // random sequences
        repeat (3000) begin
            logic r;
            r = (($unsigned($random(seed)) % 10) == 0);
            apply(r, pick_et(), $random(seed), $random(seed));
        end
        #1 $finish;
    end

    final begin
        if (err_np) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", err_np, errt_np);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (err_fl) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", err_fl, errt_fl);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (err_st) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", err_st, errt_st);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
