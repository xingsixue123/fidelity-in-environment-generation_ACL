`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [3:0] A_in;
    reg [3:0] B_in;
    reg C_1;
    wire [3:0] S;
    wire CO;
    wire [3:0] S_ref;
    wire [3:0] S_dut;
    wire CO_ref;
    wire CO_dut;

    RefModule ref_i (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_ref),
        .CO(CO_ref));
    TopModule dut_i (
        .A_in(A_in),
        .B_in(B_in),
        .C_1(C_1),
        .S(S_dut),
        .CO(CO_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({S_ref, CO_ref} !== {S_dut, CO_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
A_in=0;B_in=0;C_1=0;check;for(i=0;i<512;i=i+1)begin {A_in,B_in,C_1}=i;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
