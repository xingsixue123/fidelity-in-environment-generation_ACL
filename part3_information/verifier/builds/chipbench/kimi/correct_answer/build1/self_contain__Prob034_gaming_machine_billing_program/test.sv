`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [9:0] money;
    reg set;
    reg boost;
    wire [9:0] remain;
    wire yellow;
    wire red;
    wire [9:0] remain_ref;
    wire [9:0] remain_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire red_ref;
    wire red_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_ref),
        .yellow(yellow_ref),
        .red(red_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .money(money),
        .set(set),
        .boost(boost),
        .remain(remain_dut),
        .yellow(yellow_dut),
        .red(red_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({remain_ref, yellow_ref, red_ref} !== {remain_dut, yellow_dut, red_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;money=0;set=0;boost=0;check;tick;rst_n=1;
money=20;set=1;tick;set=0;repeat(25)tick;boost=1;money=5;set=1;tick;set=0;repeat(10)tick;
repeat(800)begin @(negedge clk);money=$urandom;set=($urandom%4==0);boost=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
