`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_pc = 0;
    int errortime_pc = 0;
    int errors_ce = 0;
    int errortime_ce = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic [31:0] pc_ref;
    logic [31:0] pc_dut;
    logic ce_ref;
    logic ce_dut;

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

    wire tb_match = (pc_ref === (pc_ref ^ pc_dut ^ pc_ref)) && (ce_ref === (ce_ref ^ ce_dut ^ ce_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(pc_ref === (pc_ref ^ pc_dut ^ pc_ref))) begin
            if (errors_pc == 0) errortime_pc = $time;
            errors_pc++;
        end
        if (!(ce_ref === (ce_ref ^ ce_dut ^ ce_ref))) begin
            if (errors_ce == 0) errortime_ce = $time;
            errors_ce++;
        end
    end

    initial begin
        rst <= 1'b1; stall <= 6'b0; flush <= 1'b0; new_pc <= 32'h0; branch_flag_i <= 1'b0;
        branch_target_address_i <= 32'h0;
        repeat (3) @(posedge clk);
        @(posedge clk) rst <= 1'b0;          // released; ce still 0 at the next edge
        repeat (2) @(posedge clk);           // pc: 0, then 4
        // directed priority cases
        @(posedge clk) begin stall <= 6'b000001; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h100; end
        @(posedge clk) begin stall <= 6'b000000; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h200; end
        @(posedge clk) begin branch_flag_i <= 1'b0; end
        @(posedge clk) begin flush <= 1'b1; new_pc <= 32'h1000; stall <= 6'b111111; end
        @(posedge clk) begin flush <= 1'b1; new_pc <= 32'h2000; stall <= 6'b0; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h300; end
        @(posedge clk) begin flush <= 1'b0; branch_flag_i <= 1'b0; stall <= 6'b111110; end
        @(posedge clk) begin stall <= 6'b000011; end
        @(posedge clk) begin stall <= 6'b0; end
        repeat (2500) @(posedge clk) begin
            stall <= {5'($urandom), ($urandom % 10) < 3};
            flush <= ($urandom % 10 == 0);
            new_pc <= $urandom;
            branch_flag_i <= ($urandom % 4 == 0);
            branch_target_address_i <= $urandom;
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

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
