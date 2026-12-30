`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_pc = 0; int tb_errtime_pc = 0; bit tb_en_pc = 1;
    int tb_err_ce = 0; int tb_errtime_ce = 0; bit tb_en_ce = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    wire  [31:0] pc_ref;
    wire  [31:0] pc_dut;
    wire  ce_ref;
    wire  ce_dut;

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref),
        .ce(ce_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut),
        .ce(ce_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_pc && $isunknown(pc_ref)) tb_refx++;
        if (tb_en_pc && (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref))) begin
            if (tb_err_pc == 0) tb_errtime_pc = $time;
            tb_err_pc++;
            tb_any = 1'b1;
        end
        if (tb_en_ce && $isunknown(ce_ref)) tb_refx++;
        if (tb_en_ce && (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref))) begin
            if (tb_err_ce == 0) tb_errtime_ce = $time;
            tb_err_ce++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        // plain counting
        rst <= 0;
        repeat (12) @(posedge clk);
        // stall[0] holds the PC, other stall bits do not matter
        @(posedge clk) stall <= 6'b000001;
        @(posedge clk) stall <= 6'b111111;
        @(posedge clk) stall <= 6'b111110;
        @(posedge clk) stall <= 6'b000000;
        // branch, branch while stalled (not taken), flush while stalled (taken), flush + branch (flush wins)
        @(posedge clk) begin branch_flag_i <= 1; branch_target_address_i <= 32'h0000_1000; end
        @(posedge clk) begin branch_flag_i <= 1; branch_target_address_i <= 32'h0000_2000; stall <= 6'b000001; end
        @(posedge clk) begin branch_flag_i <= 0; flush <= 1; new_pc <= 32'h0000_0040; end
        @(posedge clk) begin flush <= 1; new_pc <= 32'h0000_0080; stall <= 0; branch_flag_i <= 1; branch_target_address_i <= 32'hDEAD_BEE0; end
        @(posedge clk) begin flush <= 0; branch_flag_i <= 0; end
        repeat (3) @(posedge clk);
        // reset while running: ce falls at the edge, pc becomes 0 one edge later; flush/branch ignored while ce=0
        @(posedge clk) rst <= 1;
        @(posedge clk) begin flush <= 1; new_pc <= 32'h1234_5678; end
        @(posedge clk) begin flush <= 0; branch_flag_i <= 1; branch_target_address_i <= 32'h5555_5554; end
        @(posedge clk) begin rst <= 0; branch_flag_i <= 0; end
        // flush in the first cycle after reset release (ce still 0 -> pc stays 0)
        @(posedge clk) begin flush <= 1; new_pc <= 32'h0000_0100; end
        @(posedge clk) begin flush <= 1; new_pc <= 32'h0000_0200; end
        @(posedge clk) flush <= 0;
        repeat (3) @(posedge clk);
        // rst changing in the middle of a cycle: ce must only change at a clock edge
        @(posedge clk) #2 rst = 1;
        @(posedge clk);
        @(posedge clk) #3 rst = 0;
        repeat (4) @(posedge clk);
        // random traffic
        repeat (3000) begin
            @(posedge clk);
            rst <= ($urandom_range(0,99) < 3);
            stall <= ($urandom_range(0,9) < 3) ? ($urandom | 6'b1) : ($urandom & 6'b111110);
            flush <= ($urandom_range(0,9) == 0);
            new_pc <= $urandom & 32'hFFFF_FFFC;
            branch_flag_i <= ($urandom_range(0,4) == 0);
            branch_target_address_i <= $urandom;
        end
        @(posedge clk) begin rst <= 0; stall <= 0; flush <= 0; branch_flag_i <= 0; end
        repeat (5) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", tb_err_pc, tb_errtime_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (tb_err_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", tb_err_ce, tb_errtime_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
