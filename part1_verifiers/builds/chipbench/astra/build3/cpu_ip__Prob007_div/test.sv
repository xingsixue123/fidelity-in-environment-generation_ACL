`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg signed_div_i = '0;
reg [31:0] opdata1_i = '0;
reg [31:0] opdata2_i = '0;
reg start_i = '0;
reg annul_i = '0;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule  dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if (result_o_dut !== result_o_ref) bad=1;
if (ready_o_dut !== ready_o_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 checking=0; rst=1; tick; tick; checking=1; check; rst=0;
 end
endtask

function [31:0] val(input integer n);
case(n)
0:val=0;1:val=1;2:val=2;3:val=32'hffffffff;4:val=32'h80000000;
5:val=32'h7fffffff;6:val=32'h80000001;7:val=7;8:val=32'hfffffffd;default:val=32'h12345678;
endcase
endfunction
initial begin
 
 reset_dut;
 for(i=0;i<2;i=i+1) for(j=0;j<10;j=j+1) for(k=0;k<10;k=k+1) begin
signed_div_i=i;opdata1_i=val(j);opdata2_i=val(k);start_i=1;tick;
repeat(36) tick;repeat(2) tick;start_i=0;tick;
end
// Operands are captured initially, but correction signs are sampled at edge 33.
repeat(30) begin
signed_div_i=1;opdata1_i=rnd();opdata2_i=rnd()|1;start_i=1;tick;repeat(31) tick;
signed_div_i=rnd();opdata1_i=rnd();opdata2_i=rnd();repeat(5) tick;start_i=0;tick;
end
for(i=0;i<34;i=i+1) begin
signed_div_i=0;opdata1_i=1234567;opdata2_i=13;start_i=1;tick;repeat(i) tick;
annul_i=1;tick;annul_i=0;start_i=0;repeat(36) tick;
end
// An annulled unit must accept a replacement operation immediately.
for(i=0;i<34;i=i+1) begin
opdata1_i=1234567;opdata2_i=13;start_i=1;tick;repeat(i) tick;
annul_i=1;tick;annul_i=0;opdata1_i=91;opdata2_i=7;tick;
repeat(36) tick;start_i=0;tick;
end
// Dropped start does not cancel calculation early, but suppresses completion.
for(i=0;i<2;i=i+1) begin
opdata1_i=77;opdata2_i=i?0:3;start_i=1;tick;start_i=0;repeat(36) tick;
end
opdata1_i=999;opdata2_i=7;start_i=1;tick;repeat(12) tick;reset_dut;start_i=0;repeat(36) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
