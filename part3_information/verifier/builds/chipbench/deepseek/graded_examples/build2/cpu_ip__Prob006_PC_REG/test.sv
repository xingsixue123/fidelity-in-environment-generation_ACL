`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst,
    output logic [5:0] stall,
    output logic flush,
    output logic [31:0] new_pc,
    output logic branch_flag_i,
    output logic [31:0] branch_target_address_i
);
    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        repeat (3) @(posedge clk);
        rst <= 0;
        repeat (800) @(posedge clk) begin
            stall <= $urandom;
            flush <= (($urandom % 10) == 0);
            new_pc <= $urandom;
            branch_flag_i <= (($urandom % 4) == 0);
            branch_target_address_i <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc, branch_target_address_i;
    logic branch_flag_i;
    logic [31:0] pc_r, pc_d;
    logic ce_r, ce_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                      .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i));
    RefModule r(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                .pc(pc_r), .ce(ce_r));
    TopModule d(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                .pc(pc_d), .ce(ce_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({pc_r, ce_r} !== {pc_d, ce_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
