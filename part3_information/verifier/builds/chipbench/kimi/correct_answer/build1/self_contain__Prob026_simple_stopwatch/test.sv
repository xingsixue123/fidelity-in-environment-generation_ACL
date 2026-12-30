`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    wire [5:0] second;
    wire [5:0] minute;
    wire [5:0] second_ref;
    wire [5:0] second_dut;
    wire [5:0] minute_ref;
    wire [5:0] minute_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_ref),
        .minute(minute_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .second(second_dut),
        .minute(minute_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({second_ref, minute_ref} !== {second_dut, minute_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;check;tick;rst_n=1;repeat(125)tick;rst_n=0;check;tick;rst_n=1;repeat(3700)tick;
        $finish;
    end

    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
