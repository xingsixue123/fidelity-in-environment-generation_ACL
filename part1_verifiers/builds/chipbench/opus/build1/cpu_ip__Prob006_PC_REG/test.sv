`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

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

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_pc = 0, errt_pc = 0;
    integer err_ce = 0, errt_ce = 0;

    RefModule  good1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref),
        .ce(ce_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut),
        .ce(ce_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref)) begin   // reference X bits = don't care
                if (err_pc == 0) errt_pc = $time;
                err_pc = err_pc + 1;
                bad = 1'b1;
            end
            if (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref)) begin   // reference X bits = don't care
                if (err_ce == 0) errt_ce = $time;
                err_ce = err_ce + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    initial begin : stimulus

        integer k;
        rst = 1'b1; stall = 6'd0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (10) @(negedge clk);                                             // +4 per cycle
        @(negedge clk); branch_flag_i = 1; branch_target_address_i = 32'h1000;  // branch
        @(negedge clk); branch_flag_i = 0;
        @(negedge clk); stall = 6'b000001; repeat (3) @(negedge clk);           // hold
        branch_flag_i = 1; branch_target_address_i = 32'h2000; @(negedge clk);   // branch ignored while stalled
        branch_flag_i = 0; stall = 6'b111110; repeat (2) @(negedge clk);         // only stall[0] matters
        stall = 6'b000001; flush = 1; new_pc = 32'h0000_0040; @(negedge clk);    // flush overrides stall
        flush = 0; stall = 0; @(negedge clk);
        flush = 1; branch_flag_i = 1; new_pc = 32'hABCD_0000; branch_target_address_i = 32'h1234_5678; @(negedge clk); // flush beats branch
        flush = 0; branch_flag_i = 0; repeat (3) @(negedge clk);
        // reset in the middle of operation: ce drops at the next edge, pc clears one edge later
        rst = 1; repeat (3) @(negedge clk); rst = 0; repeat (4) @(negedge clk);
        rst = 1; @(negedge clk); rst = 0; repeat (4) @(negedge clk);           // one-cycle reset pulse
        // flush / branch / stall while ce is still 0 (first edge after reset)
        rst = 1; repeat (2) @(negedge clk); rst = 0; flush = 1; new_pc = 32'h80; branch_flag_i = 1; @(negedge clk);
        flush = 0; branch_flag_i = 0; repeat (2) @(negedge clk);
        for (k = 0; k < 4000; k = k + 1) begin
            @(negedge clk);
            rst = ($urandom % 150 == 0);
            stall = ($urandom % 4 == 0) ? 6'($urandom) : 6'($urandom) & 6'b111110;
            flush = ($urandom % 12 == 0);
            new_pc = $urandom;
            branch_flag_i = ($urandom % 5 == 0);
            branch_target_address_i = $urandom;
            if (k % 1000 == 500) begin rst = 1; repeat (1 + $urandom % 3) @(negedge clk); rst = 0; end
        end
        @(negedge clk); rst = 0; flush = 0; branch_flag_i = 0; stall = 0; repeat (3) @(negedge clk);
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
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
