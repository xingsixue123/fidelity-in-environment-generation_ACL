`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, mode
);
    initial begin
        rst_n = 0; mode = 1;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (2000) @(posedge clk) mode <= $urandom;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, mode;
    logic [3:0] num_r, num_d;
    logic zero_r, zero_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .mode(mode));
    RefModule r(.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_r), .zero(zero_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_d), .zero(zero_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({num_r, zero_r} !== {num_d, zero_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({num_d, zero_d} !== 5'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
