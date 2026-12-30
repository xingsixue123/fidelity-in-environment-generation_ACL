`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg A;
    reg B;
    reg Ci;
    wire D;
    wire Co;
    wire D_ref;
    wire D_dut;
    wire Co_ref;
    wire Co_dut;

    RefModule ref_i (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_ref),
        .Co(Co_ref));
    TopModule dut_i (
        .A(A),
        .B(B),
        .Ci(Ci),
        .D(D_dut),
        .Co(Co_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({D_ref, Co_ref} !== {D_dut, Co_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
A=0;B=0;Ci=0;check;for(i=0;i<8;i=i+1)begin {A,B,Ci}=i;check;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
