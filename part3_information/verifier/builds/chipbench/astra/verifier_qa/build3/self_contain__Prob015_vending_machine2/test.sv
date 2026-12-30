`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic d1 = 0;
logic d2 = 0;
logic sel = 0;
wire out1_ref, out1_dut;
wire out2_ref, out2_dut;
wire out3_ref, out3_dut;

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
    if ((1) && !outputs_match(out1_ref, out1_dut, 1)) bad = 1;
    if ((1) && !outputs_match(out2_ref, out2_dut, 1)) bad = 1;
    if ((1) && !outputs_match(out3_ref, out3_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule candidate(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst or d1 or d2 or sel) begin #0.2; check; end
initial begin

rst = 1; #2; rst = 0;
repeat (3) @(negedge clk); #2; rst = 1;

for(i=0;i<2;i=i+1) begin
 @(negedge clk);#2;sel=i;d1=1;d2=0;repeat(24) @(negedge clk);
 #2;d1=0;d2=1;repeat(24) @(negedge clk);
 #2;d1=1;d2=1;repeat(24) @(negedge clk);
end
repeat(1000) begin @(negedge clk);#2;d1=rnd();d2=rnd();sel=rnd();end
@(negedge clk); #2;  rst=0; #2; check; repeat(3) @(negedge clk); #2; rst=1;
repeat(30) @(negedge clk);
@(negedge clk);#1;rst=0;d1=0;d2=0;sel=0;#2;rst=1;
@(negedge clk);#2;d2=1;
@(negedge clk);#1;rst=0;d2=0;#2;rst=1;d1=1;
repeat(6) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
