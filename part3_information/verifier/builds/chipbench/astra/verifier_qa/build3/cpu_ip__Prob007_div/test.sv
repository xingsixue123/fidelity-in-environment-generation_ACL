`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic signed_div_i = 0;
logic [31:0] opdata1_i = 0;
logic [31:0] opdata2_i = 0;
logic start_i = 0;
logic annul_i = 0;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;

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
    if ((1) && !outputs_match(result_o_ref, result_o_dut, 64)) bad = 1;
    if ((1) && !outputs_match(ready_o_ref, ready_o_dut, 1)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule candidate(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
task run_div(input [31:0] aa,bb,input sg);
begin
 @(negedge clk);#2;start_i=1;opdata1_i=aa;opdata2_i=bb;signed_div_i=sg;annul_i=0;
 repeat(bb==0?6:39) @(negedge clk);
 #2;start_i=0;repeat(3) @(negedge clk);
end endtask
always @(posedge clk or negedge clk) begin #1;check;end
// Also observe settled combinational responses between clock edges.
always @(rst or signed_div_i or opdata1_i or opdata2_i or start_i or annul_i) begin #0.2; check; end
initial begin

rst = 0; #2; rst = 1;
repeat (3) @(negedge clk); #2; rst = 0;

run_div(100,7,0);run_div(-100,7,1);run_div(100,-7,1);run_div(-100,-7,1);
run_div(32'h80000000,32'hffffffff,1);run_div(32'hffffffff,2,0);
run_div(0,19,0);run_div(17,0,0);run_div(17,0,1);run_div(123,123,0);
for(i=0;i<30;i=i+1) begin
 @(negedge clk);#2;start_i=1;signed_div_i=rnd();opdata1_i=rnd();opdata2_i=rnd()|1;
 repeat(1) @(negedge clk);
 for(j=0;j<36;j=j+1) begin
  #2;opdata1_i=rnd();opdata2_i=rnd();signed_div_i=rnd();start_i=(j>=32)?1:rnd();
  @(negedge clk);
 end
 #2;start_i=0;repeat(2) @(negedge clk);
end
for(i=1;i<32;i=i+5) begin
 @(negedge clk);#2;start_i=1;opdata1_i=rnd();opdata2_i=7;
 repeat(i) @(negedge clk);#2;annul_i=1;
 @(negedge clk);#2;annul_i=0;start_i=0;
 repeat(3) @(negedge clk);run_div(47,3,0);
end
// Drop start only at the result edge: no pulse is permitted.
@(negedge clk);#2;start_i=1;opdata1_i=99;opdata2_i=5;signed_div_i=0;
repeat(34) @(negedge clk);#2;start_i=0;repeat(8) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
