`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg pass_request;
    wire [7:0] clock;
    wire red;
    wire yellow;
    wire green;
    wire [7:0] clock_ref;
    wire [7:0] clock_dut;
    wire red_ref;
    wire red_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire green_ref;
    wire green_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_ref),
        .red(red_ref),
        .yellow(yellow_ref),
        .green(green_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .pass_request(pass_request),
        .clock(clock_dut),
        .red(red_dut),
        .yellow(yellow_dut),
        .green(green_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;pass_request=0;check;tick;rst_n=1;repeat(90)tick;pass_request=1;tick;pass_request=0;repeat(100)tick;
repeat(1000)begin @(negedge clk);pass_request=($urandom%8==0);if($urandom%400==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
