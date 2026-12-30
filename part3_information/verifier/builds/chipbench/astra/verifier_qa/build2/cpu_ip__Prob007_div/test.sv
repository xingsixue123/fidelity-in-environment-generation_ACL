`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic signed_div_i = 0;
logic [31:0] opdata1_i = 0;
logic [31:0] opdata2_i = 0;
logic start_i = 0;
logic annul_i = 0;
wire [63:0] result_o_ref;
wire [63:0] result_o_dut;
wire ready_o_ref;
wire ready_o_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule dut(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(64, result_o_ref, result_o_dut)) || (!same(1, ready_o_ref, ready_o_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask
task divide(input [31:0] a,b,input signed_mode); begin step; opdata1_i=a; opdata2_i=b; signed_div_i=signed_mode; start_i=1; annul_i=0; repeat(40) step; start_i=0; repeat(3) step; end endtask
initial begin
    
    rst=0; #1; rst=1; #1; check; repeat(3) @(negedge clk); #2; rst=0;
    
divide(100,7,0); divide(32'hffffffff,1,0); divide(32'h80000000,32'hffffffff,1);
divide(-100,7,1); divide(100,-7,1); divide(-100,-7,1);
divide(0,13,0); divide(99,0,0); divide(32'h80000000,0,1);
for(i=0;i<80;i=i+1) begin
 step; start_i=1; annul_i=0; signed_div_i=i%2;
 opdata1_i=random_word(); opdata2_i=random_word()|1;
 for(j=0;j<36;j=j+1) begin
  step; opdata1_i=random_word(); opdata2_i=random_word(); signed_div_i=random_word();
  // Early low start is ignored; a low at the result edge discards it.
  start_i=(j<30)?(j%3!=1):(i%3!=0);
 end
 step; start_i=0; repeat(3) step;
end
for(i=1;i<=31;i=i+5) begin
 step; start_i=1; signed_div_i=0; opdata1_i=32'hfedcba98; opdata2_i=7;
 repeat(i) step; annul_i=1; step; annul_i=0; start_i=0;
 repeat(3) step; divide(12345,43,1);
end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

