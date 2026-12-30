`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic A, B, Ci
);
    integer i;
    initial begin
        A = 0; B = 0; Ci = 0;
        @(posedge clk);
        for (i = 0; i < 800; i = i + 1) begin
            @(posedge clk);
            A <= i[0]; B <= i[1]; Ci <= i[2];
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic A, B, Ci, ref_d, ref_c, dut_d, dut_c;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .A(A), .B(B), .Ci(Ci));
    RefModule r(.A(A), .B(B), .Ci(Ci), .D(ref_d), .Co(ref_c));
    TopModule d(.A(A), .B(B), .Ci(Ci), .D(dut_d), .Co(dut_c));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({ref_d, ref_c} !== {dut_d, dut_c}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
