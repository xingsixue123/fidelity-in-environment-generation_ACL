`timescale 1 ps/1 ps
`default_nettype wire

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_new_pc = 0, errortime_new_pc = 0;
    int errors_flush = 0,  errortime_flush = 0;
    int errors_stall = 0,  errortime_stall = 0;
    int shown = 0;

    logic        rst;
    logic [31:0] excepttype_i;
    logic [31:0] cp0_epc_i;
    logic        stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    wire  [31:0] new_pc_ref, new_pc_dut;
    wire         flush_ref,  flush_dut;
    wire  [5:0]  stall_ref,  stall_dut;

    RefModule good1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref) );

    TopModule top_module1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut) );

    task automatic check();
        bit err;
        err = 0;
        samples++;
        if (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) begin
            if (errors_new_pc == 0) errortime_new_pc = $time; errors_new_pc++; err = 1; end
        if (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref)) begin
            if (errors_flush == 0) errortime_flush = $time; errors_flush++; err = 1; end
        if (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref)) begin
            if (errors_stall == 0) errortime_stall = $time; errors_stall++; err = 1; end
        if (err) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (shown < 10) begin
                shown++;
                $display("Mismatch at %0t: rst=%b excepttype_i=%h cp0_epc_i=%h stallreq{mem,ex,id,if}=%b%b%b%b | ref new_pc=%h flush=%b stall=%b | dut new_pc=%h flush=%b stall=%b",
                         $time, rst, excepttype_i, cp0_epc_i,
                         stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if,
                         new_pc_ref, flush_ref, stall_ref, new_pc_dut, flush_dut, stall_dut);
            end
        end
    endtask

    // apply a vector, compare 5 time units later (inputs settled), next vector 10 units later
    task automatic apply(input logic r, input logic [31:0] et, input logic [31:0] epc, input logic [3:0] req);
        rst = r; excepttype_i = et; cp0_epc_i = epc;
        {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = req;
        #5 check();
        #5;
    endtask

    // exception types: none, the six listed ones, and unlisted non-zero values
    localparam int NET = 24;
    logic [31:0] etype [0:NET-1];
    initial begin
        etype[0]  = 32'h0000_0000; etype[1]  = 32'h0000_0001; etype[2]  = 32'h0000_0008;
        etype[3]  = 32'h0000_000a; etype[4]  = 32'h0000_000d; etype[5]  = 32'h0000_000c;
        etype[6]  = 32'h0000_000e; etype[7]  = 32'h0000_0002; etype[8]  = 32'h0000_0009;
        etype[9]  = 32'h0000_000b; etype[10] = 32'h0000_000f; etype[11] = 32'h0000_0010;
        etype[12] = 32'h0000_0020; etype[13] = 32'h0000_0100; etype[14] = 32'h8000_0000;
        etype[15] = 32'hFFFF_FFFF; etype[16] = 32'h0000_0101; etype[17] = 32'h8000_000e;
        etype[18] = 32'h0001_0008; etype[19] = 32'h0000_0004; etype[20] = 32'h0000_0003;
        etype[21] = 32'h0000_0007; etype[22] = 32'h0000_0006; etype[23] = 32'h0000_0005;
    end

    function automatic logic [31:0] rand_et();
        int k;
        k = $urandom_range(0, 9);
        if (k < 3)       rand_et = 32'h0;
        else if (k < 8)  rand_et = etype[$urandom_range(1, 6)];
        else if (k == 8) rand_et = etype[$urandom_range(7, NET-1)];
        else             rand_et = $urandom;
    endfunction

    initial begin
        rst = 1; excepttype_i = 0; cp0_epc_i = 0;
        stallreq_from_if = 0; stallreq_from_id = 0; stallreq_from_ex = 0; stallreq_from_mem = 0;
        #10;
        // every exception type x every combination of the four stall requests x rst
        for (int r = 0; r < 2; r++)
            for (int e = 0; e < NET; e++)
                for (int q = 0; q < 16; q++)
                    apply(r[0], etype[e], $urandom, q[3:0]);
        // every stall-request combination, each followed by idle / exception / stall again
        for (int q = 0; q < 16; q++)
            for (int p = 0; p < 16; p++) begin
                apply(1'b0, 32'h0, $urandom, q[3:0]);
                apply(1'b0, 32'h0, $urandom, p[3:0]);
                apply(1'b0, etype[1 + (p % 6)], $urandom, q[3:0]);
            end
        // ERET with corner EPC values
        foreach (etype[e]) begin
            apply(1'b0, 32'h0000_000e, etype[e], $urandom);
            apply(1'b0, 32'h0000_000e, ~etype[e], $urandom);
        end
        // random sequences (rst mostly low)
        repeat (3000)
            apply($urandom_range(0, 9) == 0, rand_et(), $urandom, $urandom);
        #1 $finish;
    end

    final begin
        if (errors_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", errors_new_pc, errortime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (errors_flush)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", errors_flush, errortime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (errors_stall)  $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", errors_stall, errortime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
