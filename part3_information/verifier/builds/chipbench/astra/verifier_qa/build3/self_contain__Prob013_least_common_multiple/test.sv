`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic [7:0] A = 0;
logic [7:0] B = 0;
logic vld_in = 0;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;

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
    if ((1) && !outputs_match(vld_out_ref, vld_out_dut, 1)) bad = 1;
    if ((vld_out_ref) && !outputs_match(lcm_out_ref, lcm_out_dut, 16)) bad = 1;
    if ((vld_out_ref) && !outputs_match(mcd_out_ref, mcd_out_dut, 8)) bad = 1;
        samples = samples + 1;
        if (bad) begin
            errors = errors + 1;
            if (errors <= 5) $display("Output mismatch at time %0t", $time);
        end
    end
endtask
always #5 clk = ~clk;
RefModule reference_model(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule candidate(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
task send_pair(input [7:0] aa,bb);
begin @(negedge clk);#2;A=aa;B=bb;vld_in=1;@(negedge clk);#2;vld_in=0;end endtask
task send_and_wait(input [7:0] aa,bb);
integer xx,yy,steps;
begin
 xx=aa;yy=bb;steps=0;
 while(xx!=yy) begin if(xx>yy) xx=xx-yy;else yy=yy-xx;steps=steps+1;end
 send_pair(aa,bb);repeat(steps+5) @(negedge clk);
end endtask
always @(posedge clk or negedge clk) begin #1; check; end
always @(negedge rst_n) begin #1; check; end
// Also observe settled combinational responses between clock edges.
always @(rst_n or A or B or vld_in) begin #0.2; check; end
initial begin

rst_n = 1; #2; rst_n = 0;
repeat (3) @(negedge clk); #2; rst_n = 1;

send_pair(12,18);repeat(10) @(negedge clk);
send_pair(7,7);repeat(7) @(negedge clk);
send_pair(15,25);repeat(12) @(negedge clk);
send_pair(1,1);repeat(6) @(negedge clk);
send_pair(21,14);repeat(10) @(negedge clk);
send_pair(9,10);repeat(18) @(negedge clk);
send_and_wait(255,254);send_and_wait(128,192);send_and_wait(255,255);
for(i=0;i<40;i=i+1) send_and_wait(1+rnd()%255,1+rnd()%255);
send_pair(255,1);
repeat(5) @(negedge clk);send_pair(0,8);
repeat(5) @(negedge clk);send_pair(8,0);
repeat(5) @(negedge clk);send_pair(30,40);
repeat(5) @(negedge clk);send_pair(255,255);
repeat(80) begin @(negedge clk);#2;A=rnd();B=rnd();vld_in=rnd();end
@(negedge clk);#2;vld_in=0;repeat(10) @(negedge clk);

    #3; check; $finish;
end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
