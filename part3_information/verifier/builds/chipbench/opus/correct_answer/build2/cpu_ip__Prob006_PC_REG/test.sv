`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// Inputs change right after a negedge (except deliberate off-edge rst glitches, which a
// synchronous design must ignore). Outputs are compared 1 ps before every clock edge.
// - ce is compared from the 1st posedge on, pc from the 2nd posedge on (both X before).
// - Masked: pc after a posedge where rst=1 while ce was still 1 (prompt only says pc is cleared
//   when ce==0; clearing pc already at that edge or updating it normally are both accepted).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst;
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;
    wire  [31:0] pc_ref, pc_dut;
    wire         ce_ref, ce_dut;

    RefModule good1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref), .ce(ce_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut), .ce(ce_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_pc = 0, errt_pc = 0, err_ce = 0, errt_ce = 0;
    int nposedge = 0;
    logic pc_mask = 1'b1;
    integer seed = 12345;

    always @(posedge clk) begin
        nposedge <= nposedge + 1;
        pc_mask  <= rst && ce_ref;       // edge with rst=1 while ce (before the edge) was 1
    end

    task automatic check();
        bit bpc, bce;
        bce = (nposedge >= 1) && (ce_ref !== ce_dut);
        bpc = (nposedge >= 2) && !pc_mask && (pc_ref !== pc_dut);
        samples++;
        if (bpc | bce) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (bpc) begin if (err_pc == 0) errt_pc = $time; err_pc++; end
        if (bce) begin if (err_ce == 0) errt_ce = $time; err_ce++; end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    // drive one cycle of inputs (right after a negedge)
    task automatic drive(input r, input [5:0] st, input fl, input [31:0] np, input br, input [31:0] bt);
        @(negedge clk);
        rst = r; stall = st; flush = fl; new_pc = np; branch_flag_i = br; branch_target_address_i = bt;
    endtask

    task automatic rnd_cycle(input r, input int p_stall, input int p_flush, input int p_br);
        logic [5:0] st;
        st = $random(seed);
        st[0] = (($unsigned($random(seed)) % 100) < p_stall);
        drive(r, st, (($unsigned($random(seed)) % 100) < p_flush), {$random(seed)} & 32'hFFFF_FFFC,
              (($unsigned($random(seed)) % 100) < p_br), {$random(seed)} & 32'hFFFF_FFFC);
    endtask

    task automatic idle(input r);
        drive(r, 6'd0, 1'b0, 32'd0, 1'b0, 32'd0);
    endtask

    initial begin
        rst = 1'b1; stall = 6'd0; flush = 1'b0; new_pc = 32'd0; branch_flag_i = 1'b0; branch_target_address_i = 32'd0;
        // initial reset: 3 posedges (5, 15, 25), released after the negedge at 30
        @(negedge clk); @(negedge clk);
        idle(1'b0);
        repeat (12) idle(1'b0);                       // plain +4 counting
        // directed cases
        drive(0, 6'b000001, 0, 32'h0000_1000, 0, 32'h0);           // stall: hold
        drive(0, 6'b111111, 0, 32'h0000_1000, 1, 32'h0000_2000);   // stall + branch: hold, branch not taken
        drive(0, 6'b000000, 0, 32'h0000_1000, 1, 32'h0000_2000);   // branch taken
        drive(0, 6'b000001, 1, 32'h0000_3000, 0, 32'h0);           // flush during stall -> new_pc
        drive(0, 6'b000000, 1, 32'h0000_4000, 1, 32'h0000_5000);   // flush + branch -> new_pc
        drive(0, 6'b111110, 0, 32'h0000_6000, 1, 32'h0000_7000);   // stall[5:1] set, stall[0]=0 -> branch
        drive(0, 6'b111110, 0, 32'h0000_6000, 0, 32'h0000_7000);   // -> +4
        drive(0, 6'b000001, 1, 32'h0000_8000, 1, 32'h0000_9000);   // flush + stall + branch -> new_pc
        drive(0, 6'b000001, 0, 32'h0000_8000, 0, 32'h0000_9000);   // hold
        drive(0, 6'b000001, 0, 32'h0000_8000, 0, 32'h0000_9000);   // hold
        idle(1'b0); idle(1'b0);
        drive(0, 6'b000000, 0, 32'h0, 1, 32'hFFFF_FFFC);           // branch to top of address space
        idle(1'b0); idle(1'b0);                                     // +4 wraps around
        // reset of 1 posedge with flush/branch pending, then flush/branch in the ce==0 cycle
        drive(1, 6'b000000, 1, 32'h0000_A000, 1, 32'h0000_B000);
        drive(0, 6'b000000, 1, 32'h0000_A000, 1, 32'h0000_B000);   // ce==0 at this edge -> pc cleared
        idle(1'b0); idle(1'b0); idle(1'b0);
        // reset of 2 posedges with random inputs
        rnd_cycle(1, 30, 30, 30); rnd_cycle(1, 30, 30, 30);
        drive(0, 6'b000001, 1, 32'h0000_C000, 1, 32'h0000_D000);   // ce==0: still cleared
        idle(1'b0);
        drive(0, 6'b000001, 0, 32'h0, 0, 32'h0);                    // stall right after reset
        idle(1'b0); idle(1'b0);
        // off-edge rst glitches that cover no posedge (must be ignored: ce changes only at a clock edge)
        @(posedge clk); #1 rst = 1'b1; #2 rst = 1'b0;
        @(negedge clk); #1 rst = 1'b1; #2 rst = 1'b0;
        idle(1'b0); idle(1'b0);
        // rst asserted right after a posedge, released right after the next posedge (one edge covered)
        @(posedge clk); #2 rst = 1'b1;
        @(posedge clk); #2 rst = 1'b0;
        repeat (4) idle(1'b0);
        // long random run with occasional resets of 1..4 posedges
        repeat (400) begin
            if (($unsigned($random(seed)) % 40) == 0) begin
                repeat (1 + $unsigned($random(seed)) % 4) rnd_cycle(1, 30, 30, 30);
            end
            rnd_cycle(0, 25, 10, 25);
        end
        // ends with stalls dominating
        repeat (50) rnd_cycle(0, 70, 5, 30);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", err_pc, errt_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (err_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", err_ce, errt_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
