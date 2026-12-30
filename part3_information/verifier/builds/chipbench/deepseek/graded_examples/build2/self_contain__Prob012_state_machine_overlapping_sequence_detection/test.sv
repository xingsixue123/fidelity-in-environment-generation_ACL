`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst,
    output logic data
);
    integer i;
    reg [7:0] pat;
    initial begin
        rst = 0; data = 0;
        repeat (2) @(posedge clk);
        rst <= 1;
        pat = 8'b10110111;   // overlapping detections
        for (i = 7; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
        repeat (1500) @(posedge clk) data <= $urandom;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst, data, ref_flag, dut_flag;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .data(data));
    RefModule r(.clk(clk), .rst(rst), .data(data), .flag(ref_flag));
    TopModule d(.clk(clk), .rst(rst), .data(data), .flag(dut_flag));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_flag !== dut_flag) errors = errors + 1;
        if (rst === 1'b0 && dut_flag !== 1'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
