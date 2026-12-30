`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst;
    reg [5:0] stall;
    reg flush;
    reg [31:0] new_pc;
    reg branch_flag_i;
    reg [31:0] branch_target_address_i;
    wire [31:0] pc_ref, pc_dut;
    wire ce_ref, ce_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref), .ce(ce_ref));
    TopModule d(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut), .ce(ce_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (pc_ref !== pc_dut) errors = errors + 1;
            if (ce_ref !== ce_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        #1 check;
        @(negedge clk) rst = 0;
        @(posedge clk); #1 check;
        @(posedge clk); #1 check;
        for (i = 0; i < 400; i = i + 1) begin
            @(negedge clk);
            stall = $urandom;
            flush = ($urandom % 20) == 0;
            new_pc = $urandom;
            branch_flag_i = ($urandom % 3) == 0;
            branch_target_address_i = $urandom;
        end
        @(negedge clk) rst = 1;
        #1 check;
        @(posedge clk); #1 check;
        @(negedge clk) rst = 0;
        @(posedge clk); #1 check;
        @(posedge clk); #1 check;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
