`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic data
);
    integer i;
    reg [5:0] pat;
    initial begin
        rst_n = 0; data = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        pat = 6'b011100;
        for (i = 5; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
        pat = 6'b011101;
        for (i = 5; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
        pat = 6'b111100;
        for (i = 5; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
        repeat (1200) @(posedge clk) data <= $urandom;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, data, ref_m, ref_nm, dut_m, dut_nm;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .data(data));
    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .match(ref_m), .not_match(ref_nm));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .match(dut_m), .not_match(dut_nm));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({ref_m, ref_nm} !== {dut_m, dut_nm}) errors = errors + 1;
        if (rst_n === 1'b0 && (dut_m !== 1'b0 || dut_nm !== 1'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
