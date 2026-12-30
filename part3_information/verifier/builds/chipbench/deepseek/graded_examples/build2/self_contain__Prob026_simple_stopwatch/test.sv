`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n
);
    initial begin
        rst_n = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (3000) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n;
    logic [5:0] sec_r, min_r, sec_d, min_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n));
    RefModule r(.clk(clk), .rst_n(rst_n), .second(sec_r), .minute(min_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .second(sec_d), .minute(min_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({sec_r, min_r} !== {sec_d, min_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({sec_d, min_d} !== 12'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
