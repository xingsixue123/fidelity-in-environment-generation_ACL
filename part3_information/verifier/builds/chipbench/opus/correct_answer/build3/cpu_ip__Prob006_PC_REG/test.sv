`timescale 1 ps/1 ps

// PC register: reset for 3 edges, then random stall / flush / branch traffic with periodic resets.
// stall[0], flush and branch_flag_i are held 0 while rst=1 and on the first edge after rst is released (the edges at
// which ce=0 clears pc), so the order between "ce=0 clears pc" and the other rules is never exercised.
// Checking starts after the initial reset; pc is not compared after the first edge of a reset entered with ce=1.
module tb();
    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    wire [31:0] pc_ref, pc_dut;
    wire ce_ref, ce_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

    int errors = 0, samples = 0;
    int errc[2]; int errt[2];
    bit chk_en = 0;
    bit en_pc = 1;
    bit en_ce = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_pc && pc_ref !== 'x && pc_ref !== pc_dut) note(0, bad);
            if (en_ce && ce_ref !== 'x && ce_ref !== ce_dut) note(1, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    task automatic quiet();
        stall = {$urandom_range(0, 31), 1'b0}; flush = 0; branch_flag_i = 0;
        new_pc = $urandom; branch_target_address_i = $urandom;
    endtask
    task automatic do_reset(input int n);
        rst = 1; quiet();
        repeat (n) begin @(negedge clk); quiet(); end
        rst = 0;               // first edge after release: ce is still 0
        @(negedge clk);
    endtask

    initial begin : stimulus
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        repeat (3) @(negedge clk);
        chk_en = 1;
        rst = 0; quiet(); @(negedge clk);
        for (int i = 0; i < 3000; i++) begin
            if ($urandom_range(0, 99) == 0) do_reset($urandom_range(1, 3));
            stall = $urandom; stall[0] = ($urandom_range(0, 9) < 3);
            flush = ($urandom_range(0, 9) == 0);
            branch_flag_i = ($urandom_range(0, 3) == 0);
            new_pc = $urandom; branch_target_address_i = $urandom;
            if (i > 2500) begin flush = 0; branch_flag_i = 0; stall[0] = ($urandom_range(0, 9) == 0); end
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
