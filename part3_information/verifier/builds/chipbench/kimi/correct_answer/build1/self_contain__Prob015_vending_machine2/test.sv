`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg d1;
    reg d2;
    reg sel;
    wire out1;
    wire out2;
    wire out3;
    wire out1_ref;
    wire out1_dut;
    wire out2_ref;
    wire out2_dut;
    wire out3_ref;
    wire out3_dut;

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_ref),
        .out2(out2_ref),
        .out3(out3_ref));
    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .d1(d1),
        .d2(d2),
        .sel(sel),
        .out1(out1_dut),
        .out2(out2_dut),
        .out3(out3_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({out1_ref, out2_ref, out3_ref} !== {out1_dut, out2_dut, out3_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=0;d1=0;d2=0;sel=0;check;tick;rst=1;
d1=1;repeat(3)tick;sel=0;check;tick;sel=1;check;tick;
d2=1;d1=0;repeat(3)tick;sel=1;check;tick;
repeat(800)begin @(negedge clk);d1=$urandom;d2=$urandom;sel=$urandom;check;if($urandom%150==0)rst=0;else rst=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
