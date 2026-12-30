`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic a
);
    integer i;
    reg [8:0] pat;
    initial begin
        rst_n = 0; a = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Directed patterns: 011XXX110 with several middles.
        pat = 9'b011000110;
        for (i = 8; i >= 0; i = i - 1) begin @(posedge clk); a <= pat[i]; end
        pat = 9'b011111110;
        for (i = 8; i >= 0; i = i - 1) begin @(posedge clk); a <= pat[i]; end
        pat = 9'b011101110;
        for (i = 8; i >= 0; i = i - 1) begin @(posedge clk); a <= pat[i]; end
        repeat (1500) @(posedge clk) a <= $urandom;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, a, ref_match, dut_match;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .a(a));
    RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .match(ref_match));
    TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .match(dut_match));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_match !== dut_match) errors = errors + 1;
        if (rst_n === 1'b0 && (dut_match !== 1'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
