`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst_n;
    reg valid_a;
    reg data_a;
    wire ready_a;
    wire valid_b;
    wire [5:0] data_b;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [5:0] data_b_ref;
    wire [5:0] data_b_dut;

    RefModule ref_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref));
    TopModule dut_i (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({ready_a_ref, valid_b_ref, data_b_ref} !== {ready_a_dut, valid_b_dut, data_b_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst_n=0;valid_a=1;data_a=1;check;tick;rst_n=1;tick;
for(i=0;i<18;i=i+1)begin valid_a=1;data_a=i[0];tick;end
repeat(600)begin @(negedge clk);valid_a=$urandom;data_a=$urandom;if($urandom%150==0)rst_n=0;else rst_n=1;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
