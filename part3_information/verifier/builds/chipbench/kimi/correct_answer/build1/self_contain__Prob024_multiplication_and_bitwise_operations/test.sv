`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [7:0] A;
    wire [15:0] B;
    wire [15:0] B_ref;
    wire [15:0] B_dut;

    RefModule ref_i (
        .A(A),
        .B(B_ref));
    TopModule dut_i (
        .A(A),
        .B(B_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({B_ref} !== {B_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
A=0;check;for(i=0;i<256;i=i+1)begin A=i;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
