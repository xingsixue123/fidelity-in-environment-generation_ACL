`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [7:0] in_A;
    reg [7:0] in_B;
    reg [1:0] in_operation;
    wire [7:0] out_c;
    wire [7:0] out_c_ref;
    wire [7:0] out_c_dut;

    RefModule ref_i (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_ref));
    TopModule dut_i (
        .in_A(in_A),
        .in_B(in_B),
        .in_operation(in_operation),
        .out_c(out_c_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({out_c_ref} !== {out_c_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
in_A=0;in_B=0;in_operation=0;check;for(i=0;i<1024;i=i+1)begin {in_A,in_B,in_operation}=i;check;end
repeat(1000)begin in_A=$urandom;in_B=$urandom;in_operation=$urandom;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
