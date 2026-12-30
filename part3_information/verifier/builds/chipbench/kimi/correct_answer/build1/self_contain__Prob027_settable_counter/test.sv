`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg set;
    reg [3:0] set_num;
    wire zero;
    wire [3:0] number;
    wire zero_ref;
    wire zero_dut;
    wire [3:0] number_ref;
    wire [3:0] number_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_ref),
        .number(number_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .set(set),
        .set_num(set_num),
        .zero(zero_dut),
        .number(number_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({zero_ref, number_ref} !== {zero_dut, number_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;set=0;set_num=0;check;tick;rst_n=1;repeat(20)tick;set=1;set_num=0;tick;set=0;tick;tick;
repeat(600)begin @(negedge clk);set=$urandom;set_num=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
