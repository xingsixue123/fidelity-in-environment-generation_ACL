`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst, d1, d2, sel
);
    integer k;
    initial begin
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        repeat (2) @(posedge clk);
        rst <= 1;
        // Directed coin insertions for both beverages.
        @(posedge clk); d1 <= 1; d2 <= 0; sel <= 0;
        @(posedge clk); d1 <= 1; d2 <= 0; sel <= 0;
        @(posedge clk); d1 <= 1; d2 <= 0; sel <= 0;
        @(posedge clk); d1 <= 0; d2 <= 0; sel <= 0;
        @(posedge clk); d1 <= 0; d2 <= 1; sel <= 1;
        @(posedge clk); d1 <= 0; d2 <= 0; sel <= 1;
        repeat (2000) @(posedge clk) begin
            d1  <= $urandom;
            d2  <= $urandom;
            sel <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst, d1, d2, sel;
    logic [2:0] ref_o, dut_o;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel));
    RefModule r(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                .out1(ref_o[2]), .out2(ref_o[1]), .out3(ref_o[0]));
    TopModule d(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                .out1(dut_o[2]), .out2(dut_o[1]), .out3(dut_o[0]));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_o !== dut_o) errors = errors + 1;
        if (rst === 1'b0 && dut_o !== 3'b0) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
