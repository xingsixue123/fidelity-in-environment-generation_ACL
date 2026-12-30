`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus for the PC register.
// Synchronous inputs are driven with nonblocking assignments right at the
// rising edge (they are sampled by the NEXT rising edge). rst is changed in
// the middle of a clock phase so that asynchronous / combinational reset
// handling of ce is distinguished from the required synchronous behaviour.
module tb_stim (
    input             clk,
    output logic        rst,
    output logic [5:0]  stall,
    output logic        flush,
    output logic [31:0] new_pc,
    output logic        branch_flag_i,
    output logic [31:0] branch_target_address_i
);
    // inputs for the next rising edge
    task automatic step(input [5:0] s, input f, input [31:0] np, input b, input [31:0] bt);
        @(posedge clk);
        stall <= s; flush <= f; new_pc <= np; branch_flag_i <= b; branch_target_address_i <= bt;
    endtask

    task automatic idle(input int n);
        repeat (n) step(6'd0, 1'b0, $urandom, 1'b0, $urandom);
    endtask

    task automatic rnd_step();
        logic [5:0] s;
        s = $urandom;
        s[0] = ($urandom_range(0, 3) == 0);
        step(s, ($urandom_range(0, 11) == 0), $urandom, ($urandom_range(0, 2) == 0), $urandom);
    endtask

    initial begin
        rst = 1'b1; stall = 6'd0; flush = 1'b0; new_pc = 32'h0;
        branch_flag_i = 1'b0; branch_target_address_i = 32'h0;

        // ---- initial reset held over 3 rising edges; flush/branch active meanwhile (ce=0 has priority)
        step(6'd0, 1'b1, 32'h0000_1234, 1'b1, 32'h0000_5678);
        step(6'h3f, 1'b1, 32'h0000_2234, 1'b0, 32'h0000_6678);
        @(posedge clk); #2 rst = 1'b0;                     // release mid-phase
        // edge after release: ce becomes 1, pc must still be cleared (ce was 0) even with flush
        flush <= 1'b1; new_pc <= 32'h0000_9999; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h0000_7777;
        idle(8);                                             // pc = 0,4,8,...

        // ---- stall[0]: hold, branch not taken
        step(6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);
        step(6'b000001, 1'b0, 32'h0, 1'b1, 32'h0040_0000);
        step(6'b111111, 1'b0, 32'h0, 1'b1, 32'h0040_0100);
        idle(2);
        // ---- other stall bits do not stop the PC
        step(6'b111110, 1'b0, 32'h0, 1'b0, 32'h0);
        step(6'b101010, 1'b0, 32'h0, 1'b1, 32'h0000_1000);   // branch taken (stall[0]=0)
        step(6'b010100, 1'b0, 32'h0, 1'b0, 32'h0);
        idle(2);
        // ---- branches
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h0040_0000);
        idle(3);
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h1000_0010);
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h2000_0020);        // back-to-back branches
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h2000_0020);        // branch to the same target
        idle(2);
        // ---- flush has priority over stall and branch
        step(6'b000001, 1'b1, 32'h8000_0180, 1'b1, 32'h0BAD_0BAD);
        step(6'b000001, 1'b0, 32'h0, 1'b0, 32'h0);           // stalled after flush
        idle(2);
        step(6'd0, 1'b1, 32'h0000_0380, 1'b1, 32'h0BAD_0BAD);
        step(6'd0, 1'b1, 32'hBFC0_0000, 1'b0, 32'h0);        // back-to-back flush
        step(6'h3f, 1'b1, 32'h0000_0000, 1'b0, 32'h0);
        idle(3);
        // ---- wrap-around and unaligned values
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'hFFFF_FFF4);
        idle(4);                                             // ...F8, ...FC, 0, 4
        step(6'd0, 1'b1, 32'hFFFF_FFFF, 1'b0, 32'h0);
        idle(2);                                             // 3, 7
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h0000_0001);
        idle(2);

        // ---- one-cycle reset in the middle of operation (asserted/released mid-phase)
        @(posedge clk); #3 rst = 1'b1;
        @(posedge clk); #3 rst = 1'b0;                      // exactly one rising edge saw rst=1
        flush <= 1'b0; branch_flag_i <= 1'b0; stall <= 6'd0;
        idle(5);
        // reset while flushing/branching; release with a flush pending
        step(6'd0, 1'b1, 32'h1111_1110, 1'b0, 32'h0);
        #2 rst = 1'b1;
        step(6'd0, 1'b1, 32'h2222_2220, 1'b1, 32'h3333_3330);
        step(6'b000001, 1'b1, 32'h4444_4440, 1'b0, 32'h0);
        #4 rst = 1'b0;
        step(6'd0, 1'b0, 32'h0, 1'b1, 32'h5555_5550);
        idle(3);
        // reset release with stall active: pc cleared then held at 0
        #1 rst = 1'b1;
        step(6'd1, 1'b0, 32'h0, 1'b0, 32'h0);
        step(6'd1, 1'b0, 32'h0, 1'b0, 32'h0);
        #2 rst = 1'b0;
        step(6'd1, 1'b0, 32'h0, 1'b1, 32'h6666_6660);
        step(6'd1, 1'b0, 32'h0, 1'b0, 32'h0);
        idle(3);

        // ---- glitches on rst that do not cover a rising edge must be ignored
        @(posedge clk); #1 rst = 1'b1;
        #8 rst = 1'b0;                                       // spans the falling edge only
        idle(3);
        @(posedge clk); #6 rst = 1'b1;                      // high across a falling edge sample
        #3 rst = 1'b0;
        idle(3);

        // ---- long reset with random activity
        @(posedge clk); #2 rst = 1'b1;
        repeat (10) rnd_step();
        #3 rst = 1'b0;
        idle(4);

        // ---- random operation with occasional resets / glitches
        repeat (2500) begin
            rnd_step();
            if ($urandom_range(0, 59) == 0) begin
                #($urandom_range(1, 4)) rst = 1'b1;
                repeat ($urandom_range(0, 3)) rnd_step();
                #($urandom_range(1, 4)) rst = 1'b0;
            end else if ($urandom_range(0, 99) == 0) begin
                #($urandom_range(1, 3)) rst = 1'b1;          // glitch, no rising edge covered
                #($urandom_range(1, 5)) rst = 1'b0;
            end
        end
        idle(5);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_pc = 0, errortime_pc = 0, errors_ce = 0, errortime_ce = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ... (rising at 5, 15, 25, ...)

    logic        rst;
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic [31:0] pc_ref, pc_dut;
    logic        ce_ref, ce_dut;

    tb_stim stim1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i));

    RefModule good1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref), .ce(ce_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut), .ce(ce_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref)) begin
                if (errors_pc == 0) errortime_pc = $time;
                errors_pc++;
                bad = 1'b1;
            end
            if (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref)) begin
                if (errors_ce == 0) errortime_ce = $time;
                errors_ce++;
                bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", errors_pc, errortime_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (errors_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", errors_ce, errortime_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
