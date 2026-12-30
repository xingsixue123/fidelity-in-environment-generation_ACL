`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg data;
    wire flag;
    wire flag_ref;
    wire flag_dut;

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref));
    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({flag_ref} !== {flag_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=0;data=0;check;tick;rst=1;
data=1;tick;data=0;tick;data=1;tick;data=1;tick;data=0;tick;data=1;tick;data=1;tick;data=1;tick;
repeat(8)tick;
repeat(700)begin @(negedge clk);data=$urandom;if($urandom%150==0)rst=0;else rst=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
