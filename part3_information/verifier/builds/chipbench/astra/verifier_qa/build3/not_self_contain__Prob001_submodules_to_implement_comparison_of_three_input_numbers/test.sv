`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [7:0] a = 0;
logic [7:0] b = 0;
logic [7:0] c = 0;
wire [7:0] d_ref, d_dut;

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
    if ((1) && !outputs_match(d_ref, d_dut, 8)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or a or b or c) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

for(i=0;i<256;i=i+1) begin
 @(negedge clk);#2;a=i;b=255-i;c=i^8'h80;
end
repeat(1000) begin @(negedge clk);#2;a=rnd();b=rnd();c=rnd();if(i%8==0) b=a; i=i+1;end
@(negedge clk); #2;  rst_n=0; #2; check; repeat(3) @(negedge clk); #2; rst_n=1;
repeat(20) @(negedge clk);
    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
