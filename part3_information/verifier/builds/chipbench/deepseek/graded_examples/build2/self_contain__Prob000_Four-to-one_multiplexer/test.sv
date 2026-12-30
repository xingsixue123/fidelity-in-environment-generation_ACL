`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic [1:0] d0, d1, d2, d3, sel
);
    initial begin
        d0 = 2'b11; d1 = 2'b10; d2 = 2'b01; d3 = 2'b00; sel = 2'b00;
        @(posedge clk);
        repeat (200) @(posedge clk) begin
            d0 <= $urandom; d1 <= $urandom; d2 <= $urandom; d3 <= $urandom;
            sel <= $urandom;
        end
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic [1:0] d0, d1, d2, d3, sel;
    logic [1:0] ref_out, dut_out;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel));
    RefModule r(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(ref_out));
    TopModule d(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(dut_out));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if (ref_out !== dut_out) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
