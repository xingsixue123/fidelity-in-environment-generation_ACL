`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n
);
    initial begin
        rst_n = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        repeat (120) @(posedge clk);
        rst_n <= 0; repeat (2) @(posedge clk); rst_n <= 1;
        repeat (120) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n;
    logic [3:0] ref_g, dut_g;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n));
    RefModule r(.clk(clk), .rst_n(rst_n), .gray_out(ref_g));
    TopModule d(.clk(clk), .rst_n(rst_n), .gray_out(dut_g));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_g !== dut_g) errors = errors + 1;
        if (rst_n === 1'b0 && dut_g !== 4'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
