`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg [5:0] stall;
    reg flush;
    reg [31:0] new_pc;
    reg branch_flag_i;
    reg [31:0] branch_target_address_i;
    wire [31:0] pc;
    wire ce;
    wire [31:0] pc_ref;
    wire [31:0] pc_dut;
    wire ce_ref;
    wire ce_dut;

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref),
        .ce(ce_ref));
    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut),
        .ce(ce_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({pc_ref, ce_ref} !== {pc_dut, ce_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=1;stall=0;flush=0;new_pc=0;branch_flag_i=0;branch_target_address_i=0;tick;tick;rst=0;tick;
new_pc=32'h12345678;flush=1;stall=6'b111111;tick;flush=0;branch_flag_i=1;branch_target_address_i=32'h80;tick;stall=0;tick;
repeat(600)begin @(negedge clk);rst=($urandom%40==0);stall=$urandom;flush=$urandom;new_pc=$urandom;branch_flag_i=$urandom;branch_target_address_i=$urandom;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
