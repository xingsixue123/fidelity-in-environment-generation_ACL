`timescale 1ns/1ps
module tb;
logic clk_in = 0;
logic rst = 0;
wire clk_out7_ref, clk_out7_dut;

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
    if ((1) && !outputs_match(clk_out7_ref, clk_out7_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk_in = ~clk_in;
RefModule reference_model(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
TopModule candidate(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

always @(posedge clk_in or negedge clk_in) begin #1; check; end
always @(negedge rst) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst) begin #0.2; check; end
initial begin

rst = 1; #2; rst = 0;
repeat (3) @(negedge clk_in); #2; rst = 1;

repeat(180) @(negedge clk_in);
#2;rst=0;#2;check;repeat(3) @(negedge clk_in);#2;rst=1;
repeat(80) @(negedge clk_in);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
