`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst;
reg signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg start_i;
reg annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
RefModule oracle(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule dut(.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
wire [64:0] expected = {result_o_ref, ready_o_ref};
wire [64:0] actual = {result_o_dut, ready_o_dut};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;
bad=bad && ({legacy_result,legacy_ready} !== actual) && ({captured_result,captured_ready} !== actual);
        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step;
    begin
      #2; check(); clk=1; #2; check(); clk=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst=1; #1; 
      
      step(); step(); checking=1; check();
      rst=0; #1; check();
    end
endtask
wire [63:0] legacy_result,captured_result;wire legacy_ready,captured_ready;
RefModule #(.REF_LEGACY_MAG(1)) legacy(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(legacy_result),.ready_o(legacy_ready));
RefModule #(.REF_CAPTURE_SIGNS(1)) captured(.clk(clk),.rst(rst),.signed_div_i(signed_div_i),.opdata1_i(opdata1_i),.opdata2_i(opdata2_i),.start_i(start_i),.annul_i(annul_i),.result_o(captured_result),.ready_o(captured_ready));
task divide(input sg,input [31:0] aa,bb);
 begin
 signed_div_i=sg;opdata1_i=aa;opdata2_i=bb;start_i=1;annul_i=0;step();
 repeat(38)step();start_i=0;step();step();
 end
endtask
initial begin
clk='0; rst='0; signed_div_i='0; opdata1_i='0; opdata2_i='0; start_i='0; annul_i='0;
rst=0; #1; reset_dut();

divide(0,100,7);divide(1,-100,7);divide(1,100,-7);divide(1,-100,-7);
divide(0,32'hffffffff,1);divide(1,32'h80000000,-1);divide(1,32'h80000000,1);divide(0,0,7);divide(0,7,0);divide(1,-77,0);
for(i=0;i<100;i=i+1)divide(rnd(),rnd(),rnd());
// Cancellation at several calculation positions, followed by fresh work.
for(i=1;i<33;i=i+7)begin start_i=1;annul_i=0;opdata1_i=1000;opdata2_i=7;step();repeat(i)step();annul_i=1;start_i=0;step();annul_i=0;repeat(3)step();divide(0,77,6);end
// Live sign inputs are sampled at the sign-correction edge.
signed_div_i=1;opdata1_i=100;opdata2_i=7;start_i=1;step();repeat(32)step();opdata1_i=-100;step();opdata1_i=100;repeat(3)step();start_i=0;step();
// Dropping start before completion discards the result.
start_i=1;step();repeat(30)step();start_i=0;repeat(8)step();
start_i=1;opdata1_i=123;opdata2_i=11;step();repeat(9)step();reset_dut();start_i=0;step();divide(0,555,13);
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
