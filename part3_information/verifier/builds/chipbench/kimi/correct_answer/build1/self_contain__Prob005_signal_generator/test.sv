`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [1:0] wave_choice;
    wire [4:0] wave;
    wire [4:0] wave_ref;
    wire [4:0] wave_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({wave_ref} !== {wave_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;wave_choice=0;check;tick;rst_n=1;repeat(25)tick;wave_choice=1;repeat(25)tick;wave_choice=2;repeat(50)tick;
repeat(700)begin @(negedge clk);wave_choice=$urandom_range(0,3);if($urandom%200==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
