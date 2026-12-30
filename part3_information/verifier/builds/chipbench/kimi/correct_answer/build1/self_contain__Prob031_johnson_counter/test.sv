`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    wire [3:0] Q;
    wire [3:0] Q_ref;
    wire [3:0] Q_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .Q(Q_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({Q_ref} !== {Q_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;check;tick;rst_n=1;repeat(40)tick;rst_n=0;check;tick;rst_n=1;repeat(20)tick;
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
