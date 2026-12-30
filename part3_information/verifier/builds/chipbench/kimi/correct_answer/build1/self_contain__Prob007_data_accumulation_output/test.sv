`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg [7:0] data_in;
    reg valid_a;
    reg ready_b;
    wire ready_a;
    wire valid_b;
    wire [9:0] data_out;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [9:0] data_out_ref;
    wire [9:0] data_out_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({ready_a_ref, valid_b_ref, data_out_ref} !== {ready_a_dut, valid_b_dut, data_out_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;data_in=0;valid_a=0;ready_b=0;check;tick;rst_n=1;
valid_a=1;ready_b=1;for(i=0;i<4;i=i+1)begin data_in=255;tick;end
ready_b=0;repeat(4)begin data_in=$urandom;tick;end valid_a=0;repeat(3)tick;ready_b=1;tick;
repeat(800)begin @(negedge clk);data_in=$urandom;valid_a=$urandom;ready_b=$urandom;if($urandom%200==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
