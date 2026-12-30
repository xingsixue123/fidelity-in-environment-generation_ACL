`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, data, data_valid
);
    integer i;
    reg [6:0] pat;
    initial begin
        rst_n = 0; data = 0; data_valid = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Directed: 0110110 (overlap) and 0110 invalid gaps.
        pat = 7'b0110110;
        for (i = 6; i >= 0; i = i - 1) begin
            @(posedge clk); data <= pat[i]; data_valid <= 1'b1;
        end
        repeat (1200) @(posedge clk) begin
            data <= $urandom;
            data_valid <= ($urandom & 3) != 0;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, data, data_valid, ref_match, dut_match;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid));
    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(ref_match));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(dut_match));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_match !== dut_match) errors = errors + 1;
        if (rst_n === 1'b0 && dut_match !== 1'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
