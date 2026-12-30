`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, set,
    output logic [3:0] set_num
);
    initial begin
        rst_n = 0; set = 0; set_num = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (2000) @(posedge clk) begin
            set <= ($urandom % 5) == 0;
            set_num <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, set;
    logic [3:0] set_num;
    logic zero_r, zero_d;
    logic [3:0] num_r, num_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num));
    RefModule r(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_r), .number(num_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_d), .number(num_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({zero_r, num_r} !== {zero_d, num_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({zero_d, num_d} !== 5'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
