`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst;
    reg  [5:0] stall;
    reg  flush;
    reg  [31:0] new_pc;
    reg  branch_flag_i;
    reg  [31:0] branch_target_address_i;
    wire [31:0] pc_ref;
    wire [31:0] pc_dut;
    wire ce_ref;
    wire ce_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_pc = 0, errt_pc = 0;
    reg en_pc = 1'b1;     // per-output compare enable
    integer err_ce = 0, errt_ce = 0;
    reg en_ce = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_pc && (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref))) begin
                    if (err_pc == 0) errt_pc = $time;
                    err_pc = err_pc + 1; bad = 1'b1;
                end
                if (en_ce && (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref))) begin
                    if (err_ce == 0) errt_ce = $time;
                    err_ce = err_ce + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, n;
    initial begin
        rst <= 1'b1; stall <= 6'd0; flush <= 1'b0; new_pc <= 32'h0; branch_flag_i <= 1'b0;
        branch_target_address_i <= 32'h0;
        @(posedge clk); started = 1'b1;
        repeat (3) @(posedge clk);
        rst <= 1'b0;
        // free running: pc advances by 4
        repeat (20) @(posedge clk);
        // directed: stall holds, branch blocked by stall, flush overrides stall and branch
        @(posedge clk) begin stall <= 6'b000001; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h1000; end
        @(posedge clk) begin stall <= 6'b111110; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h2000; end
        @(posedge clk) begin stall <= 6'b000001; flush <= 1'b1; new_pc <= 32'h3000; end
        @(posedge clk) begin stall <= 6'b000000; flush <= 1'b1; new_pc <= 32'h4000; branch_flag_i <= 1'b1; end
        @(posedge clk) begin flush <= 1'b0; branch_flag_i <= 1'b0; end
        repeat (3) @(posedge clk);
        // reset while running, then flush/branch during the ce=0 cycle (pc must still be cleared)
        @(posedge clk) begin rst <= 1'b1; end
        @(posedge clk) begin rst <= 1'b0; flush <= 1'b1; new_pc <= 32'h5555_0000; end
        @(posedge clk) begin flush <= 1'b0; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h6666_0000; end
        @(posedge clk) begin branch_flag_i <= 1'b0; end
        repeat (4) @(posedge clk);
        // random operation with occasional resets of random length
        for (i = 0; i < 3000; i = i + 1) begin
            @(posedge clk);
            if (({$random} % 60) == 0) begin
                rst <= 1'b1;
                n = 1 + {$random} % 3;
                repeat (n) begin
                    @(posedge clk);
                    stall <= $random; flush <= $random; branch_flag_i <= $random;
                    new_pc <= $random; branch_target_address_i <= $random;
                end
                rst <= 1'b0;
            end else begin
                stall <= {$random} % 4 == 0 ? ($random | 6'd1) : ($random & 6'b111110);
                flush <= ({$random} % 8) == 0;
                new_pc <= $random;
                branch_flag_i <= ({$random} % 3) == 0;
                branch_target_address_i <= $random;
            end
        end
        @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", err_pc, errt_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (err_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", err_ce, errt_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
