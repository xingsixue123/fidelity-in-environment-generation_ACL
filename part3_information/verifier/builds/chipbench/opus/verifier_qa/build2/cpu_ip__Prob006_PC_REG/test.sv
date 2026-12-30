`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    wire [31:0] pc_ref;
    wire [31:0] pc_dut;
    wire ce_ref;
    wire ce_dut;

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

    int clocks = 0;
    int errors = 0;
    int errors_pc = 0;
    int errortime_pc = 0;
    int errors_ce = 0;
    int errortime_ce = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref)) begin
            if (errors_pc == 0) errortime_pc = $time;
            errors_pc++;
            mm = 1;
        end
        if (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref)) begin
            if (errors_ce == 0) errortime_ce = $time;
            errors_ce++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        repeat (3) @(posedge clk);
        @(posedge clk) rst <= 0;          // next edge: ce -> 1 (pc still 0), the edge after: pc -> 4
        repeat (12) @(posedge clk);
        // directed: branch, stall blocks branch, flush beats stall, flush beats branch
        @(posedge clk) begin branch_flag_i <= 1; branch_target_address_i <= 32'h0000_1000; end
        @(posedge clk) begin branch_flag_i <= 0; end
        repeat (3) @(posedge clk);
        @(posedge clk) begin stall <= 6'b000001; branch_flag_i <= 1; branch_target_address_i <= 32'h0000_2000; end
        @(posedge clk) begin stall <= 6'b111111; end
        @(posedge clk) begin stall <= 6'b000000; end
        @(posedge clk) begin branch_flag_i <= 0; end
        @(posedge clk) begin stall <= 6'b111110; end        // stall[0]=0: pc still advances
        @(posedge clk) begin stall <= 6'b000000; end
        @(posedge clk) begin stall <= 6'b000001; flush <= 1; new_pc <= 32'h0000_0400; end
        @(posedge clk) begin stall <= 6'b000000; flush <= 1; new_pc <= 32'h0000_0800; branch_flag_i <= 1; branch_target_address_i <= 32'h0000_3000; end
        @(posedge clk) begin flush <= 0; branch_flag_i <= 0; end
        repeat (5) @(posedge clk);
        // random traffic
        repeat (1500) @(posedge clk) begin
            stall <= (6'($urandom) & 6'b111110) | {5'b0, ($urandom_range(0, 99) < 30)};
            flush <= ($urandom_range(0, 99) < 12);
            branch_flag_i <= ($urandom_range(0, 99) < 30);
            new_pc <= $urandom_range(0, 1) ? {$urandom, 2'b00} : $urandom;
            branch_target_address_i <= $urandom_range(0, 1) ? {$urandom, 2'b00} : $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", errors_pc, errortime_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (errors_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", errors_ce, errortime_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
