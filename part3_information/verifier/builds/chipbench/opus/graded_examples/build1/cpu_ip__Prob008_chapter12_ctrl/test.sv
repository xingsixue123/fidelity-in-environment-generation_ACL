`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic        rst,
    output logic [31:0] excepttype_i,
    output logic [31:0] cp0_epc_i,
    output logic        stallreq_from_if,
    output logic        stallreq_from_id,
    output logic        stallreq_from_ex,
    output logic        stallreq_from_mem
);
    logic [31:0] codes [0:21];

    initial begin
        codes[0]  = 32'h00000000; codes[1]  = 32'h00000001; codes[2]  = 32'h00000008;
        codes[3]  = 32'h0000000a; codes[4]  = 32'h0000000c; codes[5]  = 32'h0000000d;
        codes[6]  = 32'h0000000e; codes[7]  = 32'h00000002; codes[8]  = 32'h00000009;
        codes[9]  = 32'h0000000b; codes[10] = 32'h0000000f; codes[11] = 32'h00000010;
        codes[12] = 32'h00000101; codes[13] = 32'h80000008; codes[14] = 32'h0001000e;
        codes[15] = 32'hFFFFFFFF; codes[16] = 32'h00000020; codes[17] = 32'h0000002a;
        codes[18] = 32'h00000004; codes[19] = 32'h0000001e; codes[20] = 32'h0000010d;
        codes[21] = 32'h00000003;

        rst <= 1'b1; excepttype_i <= 32'h1; cp0_epc_i <= 32'h1234_5678;
        {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= 4'b1111;
        @(posedge clk);
        // reset dominates everything: all code / stall combinations with rst=1
        for (int i = 0; i < 22; i++) begin
            for (int s = 0; s < 16; s += 5) begin
                @(posedge clk);
                excepttype_i <= codes[i]; cp0_epc_i <= $urandom;
                {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= s[3:0];
            end
        end
        @(posedge clk) rst <= 1'b0; excepttype_i <= 32'h0; {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= 4'b0000;
        // exhaustive: every listed/unlisted code x every stall combination (rst = 0), with a
        // default (no exception / no stall) cycle in between so the previous new_pc is 0
        for (int i = 0; i < 22; i++) begin
            for (int s = 0; s < 16; s++) begin
                @(posedge clk);
                excepttype_i <= codes[i]; cp0_epc_i <= $urandom;
                {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= s[3:0];
                @(posedge clk);
                excepttype_i <= 32'h0; cp0_epc_i <= $urandom;
                {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= 4'b0000;
            end
        end
        // ERET with changing EPC while excepttype stays 0xe
        repeat (20) begin
            @(posedge clk);
            excepttype_i <= 32'he; cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= $urandom;
        end
        // single-bit walks on excepttype (only exact listed codes are vectors)
        for (int b = 0; b < 32; b++) begin
            @(posedge clk);
            excepttype_i <= 32'h1 << b; cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= $urandom;
            @(posedge clk);
            excepttype_i <= 32'h0;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= $urandom;
        end
        // random sequences (codes biased to listed ones), occasional reset
        repeat (2000) begin
            @(posedge clk);
            rst <= ($urandom_range(0, 15) == 0);
            excepttype_i <= ($urandom_range(0, 2) == 0) ? 32'h0 :
                            ($urandom_range(0, 9) == 0) ? $urandom : codes[$urandom_range(0, 21)];
            cp0_epc_i <= $urandom;
            {stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem} <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_new_pc;
        int errortime_new_pc;
        int errors_flush;
        int errortime_flush;
        int errors_stall;
        int errortime_stall;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem;
    logic [31:0] excepttype_i, cp0_epc_i;
    logic [31:0] new_pc_ref, new_pc_dut;
    logic        flush_ref, flush_dut;
    logic [5:0]  stall_ref, stall_dut;

    stimulus_gen stim1 (.clk, .rst, .excepttype_i, .cp0_epc_i, .stallreq_from_if, .stallreq_from_id,
                        .stallreq_from_ex, .stallreq_from_mem);

    RefModule good1 (
        .rst, .excepttype_i, .cp0_epc_i, .stallreq_from_if, .stallreq_from_id, .stallreq_from_ex,
        .stallreq_from_mem, .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));

    TopModule top_module1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(stallreq_from_if),
        .stallreq_from_id(stallreq_from_id), .stallreq_from_ex(stallreq_from_ex),
        .stallreq_from_mem(stallreq_from_mem), .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    wire tb_match = ( { new_pc_ref, flush_ref, stall_ref } ===
                      ( { new_pc_ref, flush_ref, stall_ref } ^ { new_pc_dut, flush_dut, stall_dut } ^ { new_pc_ref, flush_ref, stall_ref } ) );

    // Sample 1 time unit before every clock edge (both phases).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (new_pc_ref !== (new_pc_ref ^ new_pc_dut ^ new_pc_ref)) begin
            if (stats1.errors_new_pc == 0) stats1.errortime_new_pc = $time;
            stats1.errors_new_pc++;
        end
        if (flush_ref !== (flush_ref ^ flush_dut ^ flush_ref)) begin
            if (stats1.errors_flush == 0) stats1.errortime_flush = $time;
            stats1.errors_flush++;
        end
        if (stall_ref !== (stall_ref ^ stall_dut ^ stall_ref)) begin
            if (stats1.errors_stall == 0) stats1.errortime_stall = $time;
            stats1.errors_stall++;
        end
        #1;
    end

    final begin
        if (stats1.errors_new_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "new_pc", stats1.errors_new_pc, stats1.errortime_new_pc);
        else $display("Hint: Output '%s' has no mismatches.", "new_pc");
        if (stats1.errors_flush) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flush", stats1.errors_flush, stats1.errortime_flush);
        else $display("Hint: Output '%s' has no mismatches.", "flush");
        if (stats1.errors_stall) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "stall", stats1.errors_stall, stats1.errortime_stall);
        else $display("Hint: Output '%s' has no mismatches.", "stall");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
