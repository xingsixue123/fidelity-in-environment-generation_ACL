`timescale 1ns/1ps
module tb;
logic A = 0;
logic B = 0;
logic Ci = 0;
wire D_ref, D_dut;
wire Co_ref, Co_dut;

logic clk = 0;
integer errors = 0, samples = 0;
integer i, j, k;
reg [31:0] random_state = 32'h19ac70e5;
function automatic [31:0] rnd;
    begin
        random_state = random_state ^ (random_state << 13);
        random_state = random_state ^ (random_state >> 17);
        random_state = random_state ^ (random_state << 5);
        rnd = random_state;
    end
endfunction
// Only X bits in the reference are don't-care; Z is compared exactly.
function automatic outputs_match(input [255:0] expected, actual, input integer bits);
    integer b;
    begin
        outputs_match = 1;
        for (b=0; b<bits; b=b+1)
            if (expected[b] !== 1'bx && expected[b] !== actual[b]) outputs_match = 0;
    end
endfunction
task check;
    reg bad;
    begin
        bad = 0;
    if ((1) && !outputs_match(D_ref, D_dut, 1)) bad = 1;
    if ((1) && !outputs_match(Co_ref, Co_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
TopModule candidate(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));


initial begin


for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; #2; check; end
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
